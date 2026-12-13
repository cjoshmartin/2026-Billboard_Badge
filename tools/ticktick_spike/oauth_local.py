#!/usr/bin/env python3
"""TickTick OAuth from the Mac: option A's path (spike phases 1 and 2).

Subcommands (run from the repo root with the project venv):

  creds      Phase 1. Serve a one-page form on the home network so Josh can paste
             the client ID and secret from his phone. Writes ticktick_spike.env
             (chmod 600, main checkout), then exits. ``--terminal`` asks on this
             Mac instead (hidden input).
  authorize  Phase 2. Print the TickTick authorize link, catch the redirect on
             port 8765 (all interfaces, so a phone on the same Wi-Fi works),
             swap the code for a token, save the token response (masked) and
             prove the token with GET /open/v1/project. ``--no-exchange`` only
             records whether a redirect URI works (Q-2 probes).
  check      GET /open/v1/project with the saved token; logs status and date (Q-1).
  refresh    Try grant_type=refresh_token if TickTick gave a refresh token (Q-1).
  revoke     POST /oauth/revoke for the saved token (end of spike, Josh decides).
  status     Show what the env file holds, masked.

Never prints a secret: tokens and the client secret are shown as 4 chars + "...".
"""

import argparse
import html
import json
import secrets
import subprocess
import sys
import time
import urllib.parse
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import common as c  # noqa: E402

NOW = lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")  # noqa: E731


def default_redirects(port):
    ip = c.lan_ip()
    return {
        "lan": "http://%s:%d/cb" % (ip, port),
        "localhost": "http://localhost:%d/cb" % port,
    }


# ---------------------------------------------------------------- creds (phase 1)

FORM = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>TickTick spike setup</title>
<style>
body{{font:17px -apple-system,system-ui,sans-serif;margin:0;padding:16px;max-width:560px;background:#fff;color:#111}}
label{{display:block;margin:18px 0 6px;font-weight:600}}
input[type=text],input[type=password],textarea{{width:100%;box-sizing:border-box;font:16px ui-monospace,monospace;padding:10px;border:1px solid #999;border-radius:8px}}
.opt{{font-weight:400;margin:8px 0}} .hint{{color:#555;font-size:14px;font-weight:400}}
button{{margin-top:22px;width:100%;padding:14px;font-size:18px;border:0;border-radius:10px;background:#4772FA;color:#fff}}
</style></head><body>
<h2>TickTick spike: paste the app's keys</h2>
<p class="hint">This page runs on Josh's Mac ({host}). It saves to a private file on the Mac.
Nothing goes to git or the chat.</p>
<form method="post" autocomplete="off">
<label>Client ID</label><input type="text" name="client_id" required autocapitalize="off" spellcheck="false">
<label>Client Secret</label><input type="password" name="client_secret" required autocapitalize="off" spellcheck="false">
<label>Which OAuth redirect URL did the console save?</label>
<div class="opt"><input type="radio" name="redirect" value="lan" checked> {lan}</div>
<div class="opt"><input type="radio" name="redirect" value="localhost"> {localhost}</div>
<div class="opt"><input type="radio" name="redirect" value="other"> Other:
<input type="text" name="redirect_other" autocapitalize="off" spellcheck="false"></div>
<label>Did the console refuse any URL? <span class="hint">(paste the error text; leave empty if not)</span></label>
<textarea name="console_notes" rows="3"></textarea>
<label>Optional: personal API token <span class="hint">(TickTick web app &rarr; Settings &rarr; Account &rarr; API Token; leave empty to skip)</span></label>
<input type="password" name="personal_token" autocapitalize="off" spellcheck="false">
<label>Optional: what the API Token page says about expiry or access <span class="hint">(leave empty to skip)</span></label>
<input type="text" name="personal_token_notes">
<div class="opt"><input type="checkbox" name="inbox_ok" value="yes"> OK to add <b>one</b> test task to my Inbox and delete it at the end (else the Inbox is only read)</div>
<button type="submit">Save</button>
</form></body></html>"""

DONE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Saved</title></head>
<body style="font:18px -apple-system,system-ui,sans-serif;padding:16px">
<h2>{title}</h2><p>{body}</p></body></html>"""


def serve_once(port, handler_factory, minutes):
    """Run an HTTP server on all interfaces until the handler sets ``done``."""
    state = {"done": False, "result": None}
    srv = ThreadingHTTPServer(("0.0.0.0", port), handler_factory(state))
    srv.timeout = 1
    srv.daemon_threads = False  # finish replies before exit (avoids a stderr lock crash at shutdown)
    deadline = time.monotonic() + minutes * 60
    try:
        while not state["done"] and time.monotonic() < deadline:
            srv.handle_request()
    finally:
        srv.server_close()
    return state["result"]


def quiet_log(self, fmt, *args):
    # Log method, masked path and status only: never query strings or bodies.
    path = urllib.parse.urlsplit(self.path).path
    parts = path.split("/")
    if len(parts) > 2 and parts[1] == "k":
        parts[2] = c.mask(parts[2])
    sys.stderr.write("%s %s %s\n" % (self.command, "/".join(parts), args[1] if len(args) > 1 else ""))


def cmd_creds(args):
    if args.terminal:
        import getpass
        cid = input("Client ID: ").strip()
        sec = getpass.getpass("Client Secret (hidden): ").strip()
        red = input("Redirect URL the console saved [%s]: " % default_redirects(args.port)["lan"]).strip()
        path = c.save_env({"TICKTICK_CLIENT_ID": cid, "TICKTICK_CLIENT_SECRET": sec,
                           "TICKTICK_REDIRECT_URI": red or default_redirects(args.port)["lan"]})
        print("saved %s (chmod 600): client id %s, secret %s" % (path, c.mask(cid), c.mask(sec)))
        return

    key = secrets.token_urlsafe(9)
    reds = default_redirects(args.port)
    host = "%s:%d" % (c.lan_ip(), args.port)
    url = "http://%s/k/%s" % (host, key)

    def factory(state):
        class H(BaseHTTPRequestHandler):
            log_message = quiet_log

            def _send(self, code, body):
                b = body.encode()
                self.send_response(code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def _ok_path(self):
                return urllib.parse.urlsplit(self.path).path.rstrip("/") == "/k/" + key

            def do_GET(self):
                if not self._ok_path():
                    return self._send(404, "not found")
                self._send(200, FORM.format(host=html.escape(host), lan=html.escape(reds["lan"]),
                                            localhost=html.escape(reds["localhost"])))

            def do_POST(self):
                if not self._ok_path():
                    return self._send(404, "not found")
                n = int(self.headers.get("Content-Length") or 0)
                form = urllib.parse.parse_qs(self.rfile.read(min(n, 20000)).decode("utf-8", "replace"))
                get = lambda k: (form.get(k) or [""])[0].strip()  # noqa: E731
                cid, sec = get("client_id"), get("client_secret")
                if not cid or not sec:
                    return self._send(400, DONE.format(title="Missing a value",
                                                       body="Both Client ID and Client Secret are needed. Go back and try again."))
                choice = get("redirect")
                red = get("redirect_other") if choice == "other" else reds.get(choice, reds["lan"])
                updates = {"TICKTICK_CLIENT_ID": cid, "TICKTICK_CLIENT_SECRET": sec,
                           "TICKTICK_REDIRECT_URI": red}
                if get("personal_token"):
                    updates["TICKTICK_PERSONAL_TOKEN"] = get("personal_token")
                path = c.save_env(updates)
                answers = {"saved_at": NOW(), "redirect_uri_saved_in_console": red,
                           "redirect_choice": choice, "console_notes": get("console_notes"),
                           "personal_token_given": bool(get("personal_token")),
                           "personal_token_notes": get("personal_token_notes"),
                           "inbox_ok": get("inbox_ok") == "yes"}
                c.write_json(c.RAW / "phase1-answers.json", answers)
                self._send(200, DONE.format(title="Saved. Thank you!",
                                            body="You can close this page. Claude takes it from here."))
                print("saved %s (chmod 600): client id %s, secret %s, redirect %s, personal token %s, inbox_ok %s"
                      % (path, c.mask(cid), c.mask(sec), red,
                         "given" if answers["personal_token_given"] else "no", answers["inbox_ok"]))
                state["done"] = True
                state["result"] = answers
        return H

    print("Open this on a phone on the same Wi-Fi (or on this Mac):\n  %s" % url)
    print("Waiting up to %d min for one Save; then this exits." % args.minutes, flush=True)
    res = serve_once(args.port, factory, args.minutes)
    if res is None:
        sys.exit("timed out: nothing saved")


# ---------------------------------------------------------------- authorize (phase 2)

def authorize_url(client_id, redirect_uri, scope, state):
    q = {"client_id": client_id, "scope": scope, "state": state,
         "redirect_uri": redirect_uri, "response_type": "code"}
    return c.AUTHORIZE_URL + "?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote)


def masked_token_response(resp_json):
    out = {}
    for k, v in (resp_json or {}).items():
        out[k] = c.mask(v) if "token" in k.lower() and isinstance(v, str) else v
    return out


def exchange(env, code, redirect_uri, scope):
    body = urllib.parse.urlencode({"code": code, "grant_type": "authorization_code",
                                   "scope": scope, "redirect_uri": redirect_uri}).encode()
    hdrs = {"Authorization": c.basic_auth(env["TICKTICK_CLIENT_ID"], env["TICKTICK_CLIENT_SECRET"]),
            "Content-Type": "application/x-www-form-urlencoded"}
    return c.http("POST", c.TOKEN_URL, hdrs, body)


def record_token_response(r, grant):
    try:
        j = r.json()
    except ValueError:
        j = None
    record = {"grant": grant, "at": NOW(), "status": r.status,
              "keys": sorted(j.keys()) if isinstance(j, dict) else None,
              "response_masked": masked_token_response(j) if isinstance(j, dict) else None,
              "content_type": r.headers.get("Content-Type"), "bytes": r.nbytes}
    if isinstance(j, dict) and isinstance(j.get("expires_in"), (int, float)):
        record["expires_in_days"] = round(j["expires_in"] / 86400, 2)
    hist = c.read_json(c.FINDINGS / "token-response.json", []) or []
    hist.append(record)
    c.write_json(c.FINDINGS / "token-response.json", hist)
    return j, record


def prove_token(bearer, label):
    r = c.api("GET", "/open/v1/project", bearer)
    n = None
    if r.status == 200:
        try:
            n = len(r.json())
        except ValueError:
            pass
    c.append_jsonl(c.RAW / "token-checks.jsonl",
                   {"at": NOW(), "token": label, "status": r.status, "bytes": r.nbytes,
                    "ms": round(r.ms), "projects": n})
    print("GET /open/v1/project with the %s token: HTTP %s, %d bytes, %d ms, %s projects"
          % (label, r.status, r.nbytes, r.ms, n))
    return r.status == 200


def cmd_authorize(args):
    env = c.load_env()
    c.require(env, "TICKTICK_CLIENT_ID", "TICKTICK_CLIENT_SECRET")
    redirect = args.redirect or env.get("TICKTICK_REDIRECT_URI") or default_redirects(args.port)["lan"]
    parts = urllib.parse.urlsplit(redirect)
    listen_port = parts.port or args.port
    state_val = uuid.uuid4().hex
    url = authorize_url(env["TICKTICK_CLIENT_ID"], redirect, args.scope, state_val)
    attempt = {"at": NOW(), "redirect_uri": redirect, "scope": args.scope,
               "registered": env.get("TICKTICK_REDIRECT_URI"), "exchange": not args.no_exchange}
    got = {}  # the code stays in memory only

    def factory(state):
        class H(BaseHTTPRequestHandler):
            log_message = quiet_log

            def _send(self, title, body):
                b = DONE.format(title=html.escape(title), body=html.escape(body)).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                u = urllib.parse.urlsplit(self.path)
                q = urllib.parse.parse_qs(u.query)
                if "code" not in q and "error" not in q:
                    self.send_response(404)
                    self.end_headers()
                    return
                attempt["arrived_path"] = u.path
                attempt["arrived_host"] = self.headers.get("Host")
                attempt["query_keys"] = sorted(q)
                if q.get("state", [""])[0] != state_val:
                    attempt["result"] = "state_mismatch"
                    self._send("Something is off", "The state did not match. Nothing was saved.")
                elif "error" in q:
                    attempt["result"] = "error"
                    attempt["error"] = q.get("error", [""])[0]
                    attempt["error_description"] = q.get("error_description", [""])[0]
                    self._send("TickTick said no", attempt["error"] + " " + attempt["error_description"])
                else:
                    attempt["result"] = "code_received"
                    got["code"] = q["code"][0]
                    self._send("Done. Thank you!", "You can close this page. Claude takes it from here.")
                state["done"] = True
                state["result"] = attempt
        return H

    print("Authorize link (open it where you're signed in to TickTick; on a phone it must be on the same Wi-Fi):")
    print("  " + url, flush=True)
    if args.open:
        subprocess.run(["open", url], check=False)
    res = serve_once(listen_port, factory, args.minutes)
    if res is None:
        attempt["result"] = "no_redirect_seen (timed out)"
    c.append_jsonl(c.RAW / "authorize-attempts.jsonl", attempt)
    c.append_jsonl(c.FINDINGS / "redirect-results.jsonl",
                   {k: attempt.get(k) for k in ("at", "redirect_uri", "registered", "result", "error",
                                                "error_description", "arrived_host")})
    print("redirect result: %s" % attempt.get("result"))
    code = got.get("code")
    if not code or args.no_exchange:
        return
    r = exchange(env, code, redirect, args.scope)
    j, record = record_token_response(r, "authorization_code")
    print("token endpoint: HTTP %s, keys %s, expires_in %s (%s days)"
          % (r.status, record["keys"], (j or {}).get("expires_in"), record.get("expires_in_days")))
    if r.status != 200 or not isinstance(j, dict) or not j.get("access_token"):
        sys.exit("no access token; see findings/token-response.json")
    if args.badge:  # option A: the badge's own read-only token, kept apart from the spike's
        exp = int(time.time()) + int(j.get("expires_in") or 0) if j.get("expires_in") else None
        c.save_env({"TICKTICK_BADGE_ACCESS_TOKEN": j["access_token"],
                    "TICKTICK_BADGE_TOKEN_SAVED_AT": NOW(), "TICKTICK_BADGE_EXPIRES_AT": exp})
        label = "badge"
    else:
        c.save_env({"TICKTICK_ACCESS_TOKEN": j["access_token"],
                    "TICKTICK_REFRESH_TOKEN": j.get("refresh_token"),
                    "TICKTICK_TOKEN_SAVED_AT": NOW()})
        label = "oauth"
    print("saved %s token %s (refresh token: %s)" % (label, c.mask(j["access_token"]), c.mask(j.get("refresh_token"))))
    prove_token(j["access_token"], label)


# ---------------------------------------------------------------- check / refresh / revoke / status

def cmd_check(args):
    env = c.load_env()
    which = "personal" if args.personal else "badge" if args.badge else "oauth"
    ok = prove_token(c.token(env, which), which)
    sys.exit(0 if ok else 1)


def cmd_refresh(args):
    env = c.load_env()
    c.require(env, "TICKTICK_CLIENT_ID", "TICKTICK_CLIENT_SECRET", "TICKTICK_REFRESH_TOKEN")
    body = urllib.parse.urlencode({"grant_type": "refresh_token",
                                   "refresh_token": env["TICKTICK_REFRESH_TOKEN"],
                                   "scope": args.scope}).encode()
    hdrs = {"Authorization": c.basic_auth(env["TICKTICK_CLIENT_ID"], env["TICKTICK_CLIENT_SECRET"]),
            "Content-Type": "application/x-www-form-urlencoded"}
    r = c.http("POST", c.TOKEN_URL, hdrs, body)
    j, record = record_token_response(r, "refresh_token")
    print("refresh: HTTP %s, keys %s, expires_in %s" % (r.status, record["keys"], (j or {}).get("expires_in")))
    if r.status == 200 and isinstance(j, dict) and j.get("access_token"):
        old = env["TICKTICK_ACCESS_TOKEN"]
        c.save_env({"TICKTICK_ACCESS_TOKEN": j["access_token"],
                    "TICKTICK_REFRESH_TOKEN": j.get("refresh_token") or env["TICKTICK_REFRESH_TOKEN"],
                    "TICKTICK_TOKEN_SAVED_AT": NOW()})
        prove_token(j["access_token"], "oauth")
        print("old token still works? ", end="")
        prove_token(old, "oauth-old")


def cmd_revoke(args):
    env = c.load_env()
    which = "personal" if args.personal else "oauth"
    tok = c.token(env, which)
    boundary = "----spike" + uuid.uuid4().hex
    body = ("--%s\r\nContent-Disposition: form-data; name=\"token\"\r\n\r\n%s\r\n--%s--\r\n"
            % (boundary, tok, boundary)).encode()
    hdrs = {"Content-Type": "multipart/form-data; boundary=" + boundary}
    if args.client_auth:
        hdrs["Authorization"] = c.basic_auth(env["TICKTICK_CLIENT_ID"], env["TICKTICK_CLIENT_SECRET"])
    r = c.http("POST", c.REVOKE_URL, hdrs, body)
    c.append_jsonl(c.RAW / "revoke.jsonl", {"at": NOW(), "token": which, "status": r.status,
                                            "client_auth": args.client_auth, "bytes": r.nbytes})
    print("revoke (%s token, client auth %s): HTTP %s" % (which, args.client_auth, r.status))
    prove_token(tok, which + "-after-revoke")


def cmd_status(args):
    path = c.env_path()
    env = c.load_env()
    print("env file: %s (%s)" % (path, "mode %o" % (path.stat().st_mode & 0o777) if path.exists() else "missing"))
    for k in c.ENV_KEYS:
        v = env.get(k)
        shown = c.mask(v) if k in c.SECRET_KEYS or k == "TICKTICK_CLIENT_ID" else (v or "(none)")
        print("  %-26s %s" % (k, shown))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("creds")
    p.add_argument("--port", type=int, default=c.DEFAULT_PORT)
    p.add_argument("--minutes", type=int, default=720)
    p.add_argument("--terminal", action="store_true", help="ask on this Mac instead of serving a form")
    p.set_defaults(fn=cmd_creds)
    p = sub.add_parser("authorize")
    p.add_argument("--redirect", help="redirect_uri to send (default: the registered one)")
    p.add_argument("--scope", default=c.SPIKE_SCOPE)
    p.add_argument("--port", type=int, default=c.DEFAULT_PORT)
    p.add_argument("--minutes", type=int, default=30)
    p.add_argument("--open", action="store_true", help="open the link in this Mac's browser")
    p.add_argument("--no-exchange", action="store_true", help="Q-2 probe: record the redirect only")
    p.add_argument("--badge", action="store_true",
                   help="save as TICKTICK_BADGE_ACCESS_TOKEN (use with --scope tasks:read)")
    p.set_defaults(fn=cmd_authorize)
    p = sub.add_parser("check")
    p.add_argument("--personal", action="store_true")
    p.add_argument("--badge", action="store_true")
    p.set_defaults(fn=cmd_check)
    p = sub.add_parser("refresh")
    p.add_argument("--scope", default=c.SPIKE_SCOPE)
    p.set_defaults(fn=cmd_refresh)
    p = sub.add_parser("revoke")
    p.add_argument("--personal", action="store_true")
    p.add_argument("--client-auth", action="store_true", help="also send the client's Basic auth")
    p.set_defaults(fn=cmd_revoke)
    p = sub.add_parser("status")
    p.set_defaults(fn=cmd_status)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
