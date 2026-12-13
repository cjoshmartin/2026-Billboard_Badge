"""Shared helpers for the TickTick spike (T0). Standard library only.

* Secrets live in ONE file, ``ticktick_spike.env`` at the root of the main
  checkout (next to ``dev_wifi.json``), chmod 600, git-ignored. Override the
  path with the ``TICKTICK_SPIKE_ENV`` environment variable.
* Nothing here prints a secret: use ``mask()`` for anything token-like.
* ``api()`` refuses writes outside the spike's own ``Calendar spike`` list
  (spike plan §2, D-39). Josh's real lists are read-only.
"""

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]  # the checkout this script runs from (a worktree or the main one)
FINDINGS = HERE / "findings"
RAW = FINDINGS / "raw"  # git-ignored
FIXTURES = REPO / "firmware" / "badge" / "tests" / "fixtures" / "ticktick"

AUTH_HOST = "https://ticktick.com"  # D-24: ticktick.com, not dida365.com
API_HOST = "https://api.ticktick.com"
AUTHORIZE_URL = AUTH_HOST + "/oauth/authorize"
TOKEN_URL = AUTH_HOST + "/oauth/token"
REVOKE_URL = API_HOST + "/oauth/revoke"

SPIKE_LIST_NAME = "Calendar spike"
SPIKE_SCOPE = "tasks:read tasks:write"  # the dev app only; the badge asks for tasks:read
DEFAULT_PORT = 8765
USER_AGENT = "badge-calendar-spike/0.1"

ENV_KEYS = (
    "TICKTICK_CLIENT_ID",
    "TICKTICK_CLIENT_SECRET",
    "TICKTICK_REDIRECT_URI",
    "TICKTICK_ACCESS_TOKEN",
    "TICKTICK_REFRESH_TOKEN",
    "TICKTICK_TOKEN_SAVED_AT",
    "TICKTICK_PERSONAL_TOKEN",
    "TICKTICK_BADGE_ACCESS_TOKEN",  # the badge's own tasks:read token (option A)
    "TICKTICK_BADGE_TOKEN_SAVED_AT",
    "TICKTICK_BADGE_EXPIRES_AT",
)
SECRET_KEYS = ("TICKTICK_CLIENT_SECRET", "TICKTICK_ACCESS_TOKEN", "TICKTICK_REFRESH_TOKEN",
               "TICKTICK_PERSONAL_TOKEN", "TICKTICK_BADGE_ACCESS_TOKEN")


# ---------------------------------------------------------------- env file

def main_checkout():
    """The calendar's main checkout: the folder holding ``.worktrees/``."""
    for p in HERE.parents:
        if p.name == ".worktrees":
            return p.parent
    return REPO


def env_path():
    override = os.environ.get("TICKTICK_SPIKE_ENV")
    return Path(override) if override else main_checkout() / "ticktick_spike.env"


def load_env():
    """Read KEY=VALUE lines. Missing file -> {}."""
    path = env_path()
    out = {}
    if not path.exists():
        return out
    mode = path.stat().st_mode & 0o777
    if mode & 0o077:
        os.chmod(path, 0o600)
        print("note: %s was mode %o, set to 600" % (path.name, mode), file=sys.stderr)
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def save_env(updates):
    """Merge ``updates`` into the env file, atomically, created 0600."""
    path = env_path()
    data = load_env()
    for k, v in updates.items():
        if v is None:
            data.pop(k, None)
        else:
            data[k] = str(v).replace("\n", "").strip()
    lines = ["# TickTick spike secrets (T0). Git-ignored, chmod 600. Never paste into chat or commit.",
             "# Written by tools/ticktick_spike/. Delete this file when the spike is over."]
    for k in ENV_KEYS:
        if data.get(k):
            lines.append("%s=%s" % (k, data[k]))
    for k in sorted(data):
        if k not in ENV_KEYS and data[k]:
            lines.append("%s=%s" % (k, data[k]))
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, path)
    os.chmod(path, 0o600)
    return path


def mask(value):
    """First 4 characters + an ellipsis. Never print a secret any other way."""
    if not value:
        return "(none)"
    value = str(value)
    return value[:4] + "…" if len(value) > 4 else "…"


def require(env, *keys):
    missing = [k for k in keys if not env.get(k)]
    if missing:
        sys.exit("missing in %s: %s (see tools/ticktick_spike/README.md, phase 1)"
                 % (env_path(), ", ".join(missing)))


def token(env, which="oauth"):
    if which == "badge":
        require(env, "TICKTICK_BADGE_ACCESS_TOKEN")
        return env["TICKTICK_BADGE_ACCESS_TOKEN"]
    if which == "personal":
        require(env, "TICKTICK_PERSONAL_TOKEN")
        return env["TICKTICK_PERSONAL_TOKEN"]
    require(env, "TICKTICK_ACCESS_TOKEN")
    return env["TICKTICK_ACCESS_TOKEN"]


def basic_auth(client_id, client_secret):
    raw = ("%s:%s" % (client_id, client_secret)).encode()
    return "Basic " + base64.b64encode(raw).decode()


# ---------------------------------------------------------------- HTTP

class Response:
    def __init__(self, status, headers, body, ms, method, url):
        self.status = status
        self.headers = headers
        self.body = body
        self.ms = ms
        self.method = method
        self.url = url

    @property
    def nbytes(self):
        return len(self.body)

    def json(self):
        if not self.body:
            return None
        return json.loads(self.body.decode("utf-8"))

    def interesting_headers(self):
        """Rate-limit and retry headers, if TickTick sends any (Q-9)."""
        return {k: v for k, v in self.headers.items()
                if k.lower().startswith(("x-ratelimit", "ratelimit", "retry-after", "x-rate"))}

    def summary(self):
        return {"method": self.method, "path": urllib.parse.urlsplit(self.url).path,
                "status": self.status, "bytes": self.nbytes, "ms": round(self.ms),
                "rate_headers": self.interesting_headers()}


def http(method, url, headers=None, body=None, timeout=30):
    """One request. Never raises on an HTTP status; returns ``Response``."""
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    hdrs.update(headers or {})
    req = urllib.request.Request(url, data=body, method=method, headers=hdrs)
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
            status, rh = r.status, dict(r.headers.items())
    except urllib.error.HTTPError as e:
        data = e.read() or b""
        status, rh = e.code, dict(e.headers.items())
    return Response(status, rh, data, (time.monotonic() - t0) * 1000, method, url)


# Read-only calls that happen to use POST (the docs define them as POST).
_READ_POSTS = ("/open/v1/task/filter", "/open/v1/task/undone", "/open/v1/task/search",
               "/open/v1/task/completed", "/open/v1/preference")


class WriteRefused(RuntimeError):
    pass


def _check_write(method, path, body, spike_project_id, allow=()):
    """Allow a write only when it targets the spike's own list (D-39).

    ``allow`` holds extra exact permissions, used only for the one optional
    Inbox test task when Josh said yes: ("create_inbox_task",) to create it,
    or ("DELETE", "/open/v1/project/<inbox id>/task/<that task id>") to delete it.
    """
    if method == "GET" or (method == "POST" and path in _READ_POSTS):
        return
    if (method, path) in allow:
        return
    if ("create_inbox_task" in allow and method == "POST" and path == "/open/v1/task"
            and isinstance(body, dict) and body.get("projectId") == "inbox"):
        return
    if method == "POST" and path == "/open/v1/project":
        if not body or body.get("name") != SPIKE_LIST_NAME:
            raise WriteRefused("only a project named %r may be created" % SPIKE_LIST_NAME)
        return
    if not spike_project_id:
        raise WriteRefused("no spike project id: refusing %s %s" % (method, path))
    if method == "POST" and path == "/open/v1/task":  # create task
        if not isinstance(body, dict) or body.get("projectId") != spike_project_id:
            raise WriteRefused("task create outside the spike list")
        return
    if method == "POST" and path.startswith("/open/v1/task/"):  # update task: /open/v1/task/{id}
        task_id = path[len("/open/v1/task/"):]
        if (not task_id.isalnum() or task_id in ("move", "batch", "completeTasks")
                or not isinstance(body, dict) or body.get("id") != task_id
                or body.get("projectId") != spike_project_id):
            raise WriteRefused("task update outside the spike list")
        return
    prefix = "/open/v1/project/%s" % spike_project_id
    if path == prefix or path.startswith(prefix + "/"):
        return
    raise WriteRefused("%s %s is not inside the spike list" % (method, path))


def api(method, path, bearer, body=None, query=None, spike_project_id=None, allow=(), timeout=30):
    """Call the Open API. ``body`` is JSON. Writes are fenced to the spike list."""
    _check_write(method, path, body, spike_project_id, allow)
    url = API_HOST + path
    if query:
        url += "?" + urllib.parse.urlencode(query)
    headers = {"Authorization": "Bearer " + bearer}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    return http(method, url, headers, data, timeout)


# ---------------------------------------------------------------- files

def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")
    return path


def read_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    return json.loads(path.read_text())


def append_jsonl(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def lan_ip():
    """The Mac's address on the home network (the default route's source)."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))  # TEST-NET, nothing is sent
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()
