"""The TickTick task source (C-7), option A (D-45): a read-only `tasks:read`
OAuth token in /data/secrets.json (C-3), made on the Mac by
tools/ticktick_login.py, put on the badge over USB or pasted on the setup
page (http://192.168.4.1/ticktick, cal/portal/tt.py).

    from cal import ticktick
    ticktick.connected() -> bool             a token is saved
    ticktick.fetch(now) -> [C-1 task dicts]  now = clock.local_now() tuple
    ticktick.connect_urls() -> (url, alt)    for the Connect-TickTick screen
    ticktick.save_token(token, obtained_at)  C-3, used by the portal and tools

The calls (T0's handoff, docs/spikes/ticktick-spike-findings.md):
  1. GET  /open/v1/project                    list id -> name, and the list order
  2. POST /open/v1/task/filter {"status":[0]} every open task, Inbox included
  3. only if 2 returns 200 tasks (its cap): GET /open/v1/project/{id}/data for
     each open TASK list and for "inbox" instead
Then cal/tasks.py applies plan 4.3. main.py writes tasks.json.

TLS is verified against a pinned root (cal/certs/usertrust_rsa.der, Sectigo R46
as the fallback). The clock must be set (NTP) first, as main.py does.

Errors (C-7):
  AuthError   no token, expires within EXPIRY_WARN_S (D-45: the badge asks
              for a new sign-in a week early), or HTTP 401/403 (refused,
              revoked, expired, or a token without tasks:read)
  FetchError  anything else: DNS, connect, TLS, timeouts, HTTP 4xx/5xx, bad JSON
A FetchError (except a certificate that doesn't verify) is retried with a short backoff (TRIES, BACKOFF_S) inside the
wake, within FETCH_BUDGET_S. An AuthError isn't retried.

Never logs the token or a response body: a 401 body repeats the token (T0).
"""

import json
import time

from cal import contracts as C
from cal import log

HOST = "api.ticktick.com"
PORT = 443
CA_FILES = ("usertrust_rsa.der", "sectigo_r46.der")  # USERTrust RSA (to 2038), Sectigo R46 (to 2046)
CONNECT_URL = "http://192.168.4.1/ticktick"  # the setup page's TickTick step (portal AP address)
USER_AGENT = "badge-calendar/1"

TOKEN_LIFETIME_S = 15551999  # T0: expires_in for a tasks:read token (180 days)
EXPIRY_WARN_S = 7 * 86400  # D-45: show Connect-TickTick a week before it expires
FILTER_CAP = 200  # /task/filter returns at most this many (docs, T0)
TIMEOUT_S = 15  # per socket operation
TRIES = 3
BACKOFF_S = (2, 5)
FETCH_BUDGET_S = 90  # no new try after this (the watchdog allows 180 s a step)
MAX_BODY = 512 * 1024

last = {}  # what the last fetch did (calls, bytes, ms, counts): logged, and read by board checks


# ---------------------------------------------------------------- the token (C-3)


def _ticks():
    try:
        return time.ticks_ms()
    except AttributeError:  # CPython
        return int(time.monotonic() * 1000)


def _secrets():
    from cal import config

    return config.load_secrets()


def token_info(sec=None):
    """C-3's ticktick object ({} when not connected)."""
    tt = (sec or _secrets()).get("ticktick")
    return tt if isinstance(tt, dict) else {}


def connected(sec=None):
    return C.ticktick_connected(token_info(sec))


def connect_urls():
    """(url, alt_url) for screens.connect_ticktick (C-4): the setup page's
    TickTick step, reached by holding User A and pressing RESET."""
    return (CONNECT_URL, None)


def clean_token(s):
    """What was pasted -> the token, or None. Accepts surrounding spaces, quotes
    and a "Bearer " prefix. A TickTick token is an opaque string (a UUID today):
    printable ASCII with no spaces, 16 to 256 characters."""
    if not isinstance(s, str):
        return None
    s = s.strip().strip("\"'").strip()
    if s[:7].lower() == "bearer ":
        s = s[7:].strip()
    if not 16 <= len(s) <= 256:
        return None
    for ch in s:
        if not 33 <= ord(ch) <= 126:
            return None
    return s


def expires_soon(tt, now, warn_s=EXPIRY_WARN_S):
    """True when C-3's expires_at is less than warn_s away (or past)."""
    exp = tt.get("expires_at")
    return isinstance(exp, int) and not isinstance(exp, bool) and exp - now < warn_s


def save_token(token, obtained_at=None, expires_at=None, path=C.SECRETS_PATH):
    """Put a token into secrets.json (C-3). obtained_at: UTC epoch if known
    (else None); expires_at defaults to obtained_at + 180 days. Raises
    ValueError for something that isn't a token. Returns the C-3 object
    without the token (safe to log)."""
    from cal import config

    tok = clean_token(token)
    if not tok:
        raise ValueError("not a TickTick token")
    log.add_secret(tok)
    if obtained_at is not None:
        obtained_at = int(obtained_at)
    if expires_at is None and obtained_at is not None:
        expires_at = obtained_at + TOKEN_LIFETIME_S
    if expires_at is not None:
        expires_at = int(expires_at)
    sec = config.load_secrets(path)
    sec["ticktick"] = {"access_token": tok, "scope": C.TICKTICK_SCOPE, "obtained_at": obtained_at,
                       "expires_at": expires_at}
    config.save_secrets(sec, path)
    log.info("ticktick", "token saved", obtained_at=obtained_at, expires_at=expires_at)
    return {"scope": C.TICKTICK_SCOPE, "obtained_at": obtained_at, "expires_at": expires_at}


# ---------------------------------------------------------------- HTTP over verified TLS

_cas = None


def _ca_paths():
    try:
        here = __file__
    except NameError:
        here = "/cal/ticktick.py"
    i = max(here.rfind("/"), here.rfind("\\"))
    d = (here[:i] if i >= 0 else ".") + "/certs/"
    return [d + n for n in CA_FILES]


def _load_cas():
    global _cas
    if _cas is None:
        out = []
        for p in _ca_paths():
            try:
                with open(p, "rb") as f:
                    out.append(f.read())
            except OSError:
                pass
        if not out:
            raise C.FetchError("no root certificate in cal/certs")
        _cas = out
    return _cas


class TlsError(C.FetchError):
    """The certificate chain didn't verify with any pinned root: not retried."""


def _is_cert_error(e):
    """The handshake failed because the chain didn't verify (try the other root)."""
    s = repr(e).lower()
    return "certificate" in s or "verify" in s or "x509" in s


def parse_response(raw):
    """Raw HTTP/1.x reply bytes -> (status, headers dict, body bytes)."""
    head, sep, body = raw.partition(b"\r\n\r\n")
    if not sep:
        raise C.FetchError("no HTTP header")
    lines = head.split(b"\r\n")
    parts = lines[0].split(b" ", 2)
    if len(parts) < 2 or not parts[0].startswith(b"HTTP/"):
        raise C.FetchError("not an HTTP reply")
    try:
        status = int(parts[1])
    except ValueError:
        raise C.FetchError("bad HTTP status")
    headers = {}
    for ln in lines[1:]:
        k, _, v = ln.partition(b":")
        headers[k.strip().lower().decode()] = v.strip().decode()
    if headers.get("transfer-encoding", "").lower() == "chunked":
        body = dechunk(body)
    elif "content-length" in headers:
        try:
            n = int(headers["content-length"])
        except ValueError:
            n = -1
        if n >= 0 and len(body) < n:
            raise C.FetchError("reply cut short")
        if n >= 0:
            body = body[:n]
    return status, headers, body


def dechunk(body):
    out = []
    i = 0
    while True:
        j = body.find(b"\r\n", i)
        if j < 0:
            raise C.FetchError("bad chunked reply")
        try:
            n = int(body[i:j].split(b";")[0], 16)
        except ValueError:
            raise C.FetchError("bad chunked reply")
        if n == 0:
            return b"".join(out)
        out.append(body[j + 2:j + 2 + n])
        i = j + 2 + n + 2


def _exchange(method, path, token, body, ca):
    """One request on a fresh verified TLS connection -> raw reply bytes."""
    import socket
    import ssl

    ai = socket.getaddrinfo(HOST, PORT, 0, socket.SOCK_STREAM)[0]
    s = socket.socket(ai[0], ai[1], ai[2])
    try:
        s.settimeout(TIMEOUT_S)
        s.connect(ai[-1])
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.verify_mode = ssl.CERT_REQUIRED
        ctx.load_verify_locations(cadata=ca)
        ss = ctx.wrap_socket(s, server_hostname=HOST)
        s = ss
        req = ("%s %s HTTP/1.0\r\nHost: %s\r\nAuthorization: Bearer %s\r\nUser-Agent: %s\r\n"
               "Accept: application/json\r\nConnection: close\r\n" % (method, path, HOST, token, USER_AGENT))
        if body is not None:
            req += "Content-Type: application/json\r\nContent-Length: %d\r\n" % len(body)
        ss.write(req.encode() + b"\r\n" + (body or b""))
        req = None
        buf = bytearray()
        want = None
        while True:
            try:
                b = ss.read(4096)
            except Exception:
                if want is not None and len(buf) >= want:
                    break  # CPython: the server closed without close_notify after a full reply
                raise
            if not b:
                break
            buf.extend(b)
            if len(buf) > MAX_BODY:
                raise C.FetchError("reply too big")
            if want is None:
                k = buf.find(b"\r\n\r\n")
                if k >= 0:
                    h = bytes(buf[:k]).lower()
                    p = h.find(b"content-length:")
                    if p >= 0:
                        e = h.find(b"\r\n", p)
                        try:
                            want = k + 4 + int(h[p + 15:e if e >= 0 else len(h)].strip())
                        except ValueError:
                            want = None
            if want is not None and len(buf) >= want:
                break
        return bytes(buf)
    finally:
        try:
            s.close()
        except Exception:
            pass


def https(method, path, token, body=None):
    """A request to api.ticktick.com -> (status, body bytes). Tries the pinned
    roots in order; a chain that doesn't verify with any -> FetchError."""
    err = None
    cas = _load_cas()
    for i, ca in enumerate(cas):
        try:
            st, _, payload = parse_response(_exchange(method, path, token, body, ca))
            return st, payload
        except C.FetchError:
            raise
        except Exception as e:
            if not _is_cert_error(e):
                raise
            err = e
            if i + 1 < len(cas):
                log.warn("ticktick", "root refused, trying the next", err=repr(e)[:80])
    raise TlsError("TLS: the certificate didn't verify (%s)" % (repr(err)[:80],))


# ---------------------------------------------------------------- calls


class Client:
    """The calls of one fetch, with retries. `http(method, path, token, body)`
    -> (status, body bytes); the default is https() (tests pass a fake)."""

    def __init__(self, token, http=None, sleep=None, budget_s=FETCH_BUDGET_S):
        self.token = token
        self.http = http or https
        self.sleep = sleep or time.sleep
        self.t0 = _ticks()
        self.budget_ms = budget_s * 1000
        self.calls = 0
        self.bytes = 0
        self.retries = 0

    def call(self, method, path, doc=None):
        body = json.dumps(doc).encode() if doc is not None else None
        tries = 0
        while True:
            tries += 1
            t = _ticks()
            try:
                status, payload = self.http(method, path, self.token, body)
            except (C.AuthError, C.FetchError) as e:
                err = e
            except Exception as e:  # OSError (DNS, connect, timeout), TLS
                err = C.FetchError("%s %s: %s" % (method, path, repr(e)[:100]))
            else:
                self.calls += 1
                self.bytes += len(payload)
                log.info("ticktick", "call", path=path, status=status, bytes=len(payload), ms=_ticks() - t)
                if status in (401, 403):
                    # The body of a 401 repeats the token: never log or keep it
                    raise C.AuthError("HTTP %d from %s" % (status, path))
                if status == 200:
                    try:
                        return json.loads(payload)
                    except ValueError:
                        raise C.FetchError("%s: not JSON" % path)
                payload = None
                err = C.FetchError("HTTP %d from %s" % (status, path))
                if not (status >= 500 or status == 429):
                    raise err  # 400, 404: asking again won't help
            if isinstance(err, (C.AuthError, TlsError)):
                raise err
            left = self.budget_ms - (_ticks() - self.t0)
            if tries >= TRIES or left < 1000 * (BACKOFF_S[min(tries - 1, len(BACKOFF_S) - 1)] + TIMEOUT_S):
                raise err
            self.retries += 1
            wait = BACKOFF_S[min(tries - 1, len(BACKOFF_S) - 1)]
            log.warn("ticktick", "retrying", path=path, err=repr(err)[:100], wait_s=wait)
            self.sleep(wait)


def raw_tasks(client):
    """(projects, raw open tasks) with T0's call sequence."""
    projects = client.call("GET", "/open/v1/project")
    if not isinstance(projects, list):
        raise C.FetchError("/open/v1/project: not a list")
    raw = client.call("POST", "/open/v1/task/filter", {"status": [0]})
    if not isinstance(raw, list):
        raise C.FetchError("/open/v1/task/filter: not a list")
    if len(raw) < FILTER_CAP:
        return projects, raw, "filter"
    # at the cap: some may be missing, so read each open list (and the Inbox) instead
    raw = []
    ids = [p["id"] for p in projects if isinstance(p, dict) and isinstance(p.get("id"), str)
           and not p.get("closed") and p.get("kind", "TASK") == "TASK"]
    for pid in ids + ["inbox"]:
        d = client.call("GET", "/open/v1/project/%s/data" % pid)
        if not isinstance(d, dict) or not isinstance(d.get("tasks"), list):
            # an unknown list answers 200 {} (T0): don't show a list with tasks missing
            raise C.FetchError("/project/%s/data: no tasks" % pid)
        raw += d["tasks"]
    return projects, raw, "lists"


def fetch(now, http=None, sleep=None, sec=None, epoch=None, badge_rule=None, zone_lookup=None):
    """The tasks the calendar shows, as C-1 task dicts in contract order.

    now: clock.local_now() tuple (y, m, d, hh, mm, wd) in the badge's zone.
    The keyword arguments are for tests (the board uses the defaults)."""
    from cal import tasks

    global last
    t0 = _ticks()
    tt = token_info(sec)
    if not C.ticktick_connected(tt):
        raise C.AuthError("no TickTick token saved")
    token = tt["access_token"]
    log.add_secret(token)
    if epoch is None or badge_rule is None:
        from cal import clock

        if epoch is None:
            epoch = clock.now()
        if badge_rule is None:
            badge_rule = clock.rule()
    if expires_soon(tt, epoch):
        raise C.AuthError("the TickTick token expires within %d days (expires_at %s)"
                          % (EXPIRY_WARN_S // 86400, tt.get("expires_at")))
    if zone_lookup is None:
        from cal import tz

        zone_lookup = tz.posix_for
    client = Client(token, http=http, sleep=sleep)
    projects, raw, how = raw_tasks(client)
    names, ranks = tasks.lists(projects)
    out, counts = tasks.convert_counts(raw, names, ranks, now, badge_rule,
                                       tasks.zone_rules(zone_lookup, badge_rule))
    raw = None
    last = {"how": how, "calls": client.calls, "bytes": client.bytes, "retries": client.retries,
            "ms": _ticks() - t0, "lists": len(projects)}
    last.update(counts)
    log.info("ticktick", "fetched", **last)
    return out
