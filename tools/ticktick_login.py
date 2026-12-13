#!/usr/bin/env python3
"""Sign the calendar in to TickTick (option A, D-45): a read-only token, renewed
about twice a year (it lasts 180 days and there's no refresh token).

    tools/ticktick_login.py            sign in: scan the QR with your phone, tap Allow,
                                       then the badge gets the token over USB (or paste it)
    tools/ticktick_login.py install    put the token saved on this Mac onto the badge (USB)
    tools/ticktick_login.py check      does TickTick still accept the saved token?
    tools/ticktick_login.py status     when it was made and when it expires (never the token)

Sign-in, step by step:
1. This Mac serves a page on the home Wi-Fi (port 8765) and shows a QR code.
   Scan it with your phone (on the same Wi-Fi). TickTick opens: tap Allow.
   (`--open` opens it in this Mac's browser instead.)
2. TickTick sends the phone back here. The Mac swaps the code for a `tasks:read`
   token, saves it in ticktick_spike.env (main checkout, chmod 600, git-ignored),
   and the phone shows "Signed in" with the token and a Copy button.
3. The badge gets it, one of two ways:
   * USB (the default): plug the badge into this Mac and press its update button
     (Menu -). The script writes /data/secrets.json and restarts the badge.
   * No cable: on the badge, hold User A and press RESET. Join the setup Wi-Fi
     (scan the code on the panel), tap "TickTick sign-in", paste, Save, Done.

Needs the dev app's client ID and secret in ticktick_spike.env (T0 put them
there) and the redirect URL registered in TickTick's developer console, which is
this Mac's address: http://<this Mac's IP>:8765/cb. If the Mac's IP changed, the
script says so; update the console's "OAuth redirect URL" (or give the Mac a
fixed address in the router).

Never prints the token or the client secret. The badge board lock is taken as
"ticktick-login" for the USB copy (tools/badge.py).
"""

import argparse
import html
import json
import os
import socket
import sys
import time
import urllib.parse
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ticktick_spike"))
sys.path.insert(0, os.path.join(REPO, "firmware", "badge"))

import common as c  # noqa: E402  (tools/ticktick_spike/common.py: env file, mask, http)

SCOPE = "tasks:read"
PORT = 8765
WHO = os.environ.get("BADGE_WHO") or "ticktick-login"  # an agent already holding the lock keeps it
LIFETIME_S = 15551999  # T0: expires_in of a tasks:read token (180 days)
SECRETS = "/data/secrets.json"
CONFIG = "/data/config.json"


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))  # no packet is sent
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


# ---------------------------------------------------------------- the token on this Mac


def saved_token(env=None):
    """(token, obtained_at, expires_at) from ticktick_spike.env, or (None, None, None)."""
    env = env or c.load_env()
    tok = env.get("TICKTICK_BADGE_ACCESS_TOKEN")
    if not tok:
        return None, None, None
    obtained = None
    if env.get("TICKTICK_BADGE_TOKEN_SAVED_AT"):
        try:
            obtained = int(datetime.fromisoformat(env["TICKTICK_BADGE_TOKEN_SAVED_AT"]).timestamp())
        except ValueError:
            pass
    exp = env.get("TICKTICK_BADGE_EXPIRES_AT")
    exp = int(float(exp)) if exp else (obtained + LIFETIME_S if obtained else None)
    return tok, obtained, exp


def ticktick_object(token, obtained_at, expires_at):
    """C-3's "ticktick" object."""
    from cal import contracts as C

    tt = {"access_token": token, "scope": C.TICKTICK_SCOPE, "obtained_at": obtained_at, "expires_at": expires_at}
    errs = C.ticktick_errors(tt)
    if errs or not C.ticktick_connected(tt):
        raise SystemExit("the saved token doesn't fit C-3: " + "; ".join(errs))
    return tt


def merge_secrets(raw, tt):
    """secrets.json bytes from the badge + the ticktick object -> new bytes."""
    from cal import contracts as C

    try:
        sec = json.loads(raw.decode()) if raw else {}
    except ValueError:
        sec = {}
    if not isinstance(sec, dict):
        sec = {}
    sec.setdefault("v", C.SECRETS_VERSION)
    sec.setdefault("wifi", [])
    sec["ticktick"] = tt
    C.validate_secrets(sec)  # raises without showing values
    return json.dumps(sec).encode()


# ---------------------------------------------------------------- the badge (USB)


def install_usb(tt, wait_min=10, switch=True):
    """Write tt into the badge's secrets.json over USB, make TickTick the task
    source, and restart it. Returns True when it's on the badge."""
    import badge

    lk = badge.read_lock()
    had = bool(lk and lk.get("who") == WHO and lk.get("until", 0) > time.time() + 300)
    ok, msg = (True, "") if had else badge.take_lock(WHO, 15, "ticktick_login install", wait_s=120)
    if not ok:
        print("The badge is in use by another tool (%s). Try again later." % msg)
        return False
    try:
        if not badge.glob.glob(badge.PORT_GLOB):
            print("Plug the badge into this Mac and press its update button (Menu -) to wake it.")
            print("Waiting up to %d min (Ctrl-C to stop; you can paste the code on the badge instead)." % wait_min,
                  flush=True)
        port = badge.wait_port(wait_min * 60)
        with badge.Board(port) as b:
            b.enter_raw()  # stops the wake that's running; the reset below starts a fresh one
            try:
                raw = b.fs_read(SECRETS)
            except badge.BadgeError:
                raw = b""
            b.fs_write(SECRETS, merge_secrets(raw, tt))
            check = json.loads(b.fs_read(SECRETS).decode())
            if check.get("ticktick", {}).get("access_token") != tt["access_token"]:
                print("The token didn't stick on the badge. Try again.")
                return False
            try:
                cfg = json.loads(b.fs_read(CONFIG).decode())
            except (badge.BadgeError, ValueError):
                cfg = None
            if switch and isinstance(cfg, dict) and cfg.get("task_source") != "ticktick":
                cfg["task_source"] = "ticktick"
                b.fs_write(CONFIG, json.dumps(cfg).encode())
                print("The badge's task source is now TickTick.")
            b.hard_reset(wait=False)
        print("Installed. The badge restarts and loads your tasks (about a minute).")
        return True
    except badge.BadgeError as e:
        print("USB copy failed: %s" % e)
        return False
    finally:
        if not had:
            try:
                badge.release_lock(WHO)
            except Exception:
                pass


# ---------------------------------------------------------------- sign in (OAuth)

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>body{{font:17px/1.45 -apple-system,system-ui,sans-serif;margin:0;padding:20px;max-width:520px;color:#111;background:#f6f5f2}}
h2{{margin:.2em 0 .6em}} .k{{color:#d62020;font-size:12px;font-weight:700;letter-spacing:.04em}}
input{{width:100%;box-sizing:border-box;font:15px ui-monospace,monospace;padding:12px;border:1px solid #999;border-radius:10px}}
button{{margin-top:12px;width:100%;padding:14px;font-size:17px;border:0;border-radius:12px;background:#111;color:#fff}}
ol{{padding-left:1.2em}} li{{margin:.4em 0}} .h{{color:#555;font-size:14px}}</style></head>
<body><p class="k">CALENDAR</p><h2>{title}</h2>{body}</body></html>"""

SIGNED_IN = """<p>The calendar can now read your tasks (read only). This code lasts 180 days.</p>
<input id="t" value="{token}" readonly onclick="this.select()">
<button id="b" type="button">Copy the code</button>
<p class="h" id="m"></p>
<p><b>Badge plugged into the Mac?</b> Press its update button (Menu &minus;). The Mac puts the code on it.</p>
<p><b>No cable?</b></p><ol>
<li>On the badge, hold <b>User A</b> and press <b>RESET</b>.</li>
<li>Scan the code on the badge to join its setup Wi-Fi. The setup page opens.</li>
<li>Tap <b>TickTick sign-in</b>, paste, <b>Save</b>, then <b>Done</b>.</li></ol>
<script>
document.getElementById('b').onclick=function(){{var t=document.getElementById('t'),m=document.getElementById('m');
t.focus();t.select();t.setSelectionRange(0,999);var ok=false;try{{ok=document.execCommand('copy')}}catch(e){{}}
if(!ok&&navigator.clipboard){{navigator.clipboard.writeText(t.value);ok=true}}
m.textContent=ok?'Copied.':'Press and hold the code, then Copy.'}};
</script>"""


def authorize_url(client_id, redirect_uri, state):
    q = {"client_id": client_id, "scope": SCOPE, "state": state, "redirect_uri": redirect_uri,
         "response_type": "code"}
    return c.AUTHORIZE_URL + "?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote)


def exchange(env, code, redirect_uri):
    body = urllib.parse.urlencode({"code": code, "grant_type": "authorization_code", "scope": SCOPE,
                                   "redirect_uri": redirect_uri}).encode()
    hdrs = {"Authorization": c.basic_auth(env["TICKTICK_CLIENT_ID"], env["TICKTICK_CLIENT_SECRET"]),
            "Content-Type": "application/x-www-form-urlencoded"}
    r = c.http("POST", c.TOKEN_URL, hdrs, body)
    try:
        j = r.json()
    except ValueError:
        j = None
    if r.status != 200 or not isinstance(j, dict) or not j.get("access_token"):
        return None, "TickTick's token step answered HTTP %s" % r.status
    if SCOPE not in str(j.get("scope", SCOPE)).split():
        return None, "TickTick granted %r, not %r" % (j.get("scope"), SCOPE)
    return j, None


def terminal_qr(text, light=False):
    """The QR code as text (two rows per line), with a quiet zone. Drawn for a
    dark terminal (light text); `light` flips it for a light one."""
    from cal.screens import qr

    m = qr.encode(text)
    n = len(m)
    pad = 2
    rows = [[0] * (n + 2 * pad) for _ in range(pad)] + [[0] * pad + r + [0] * pad for r in m] + \
           [[0] * (n + 2 * pad) for _ in range(pad + 1)]
    out = []
    for y in range(0, len(rows) - 1, 2):
        line = ""
        for x in range(n + 2 * pad):
            top, bot = rows[y][x] ^ light, rows[y + 1][x] ^ light
            line += " " if top and bot else "▄" if top else "▀" if bot else "█"
        out.append(line)
    return "\n".join(out)


def cmd_login(args):
    env = c.load_env()
    c.require(env, "TICKTICK_CLIENT_ID", "TICKTICK_CLIENT_SECRET")
    redirect = env.get("TICKTICK_REDIRECT_URI") or "http://%s:%d/cb" % (lan_ip(), PORT)
    reg = urllib.parse.urlsplit(redirect)
    port = reg.port or PORT
    ip = lan_ip()
    if reg.hostname not in (ip, "localhost", "127.0.0.1"):
        print("WARNING: TickTick sends the phone back to %s, but this Mac is %s now." % (redirect, ip))
        print("  Update the app's OAuth redirect URL at https://developer.ticktick.com/manage to")
        print("  http://%s:%d/cb and put the same in ticktick_spike.env (TICKTICK_REDIRECT_URI)." % (ip, port))
    state = uuid.uuid4().hex
    auth = authorize_url(env["TICKTICK_CLIENT_ID"], redirect, state)
    start = "http://%s:%d/" % (reg.hostname if reg.hostname not in ("localhost", "127.0.0.1") else ip, port)
    result = {}

    class H(BaseHTTPRequestHandler):
        def log_message(self, fmt, *a):  # never log query strings (the code)
            sys.stderr.write("  phone: %s %s\n" % (self.command, urllib.parse.urlsplit(self.path).path))

        def _send(self, code, title, body):
            b = PAGE.format(title=html.escape(title), body=body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            u = urllib.parse.urlsplit(self.path)
            q = urllib.parse.parse_qs(u.query)
            if u.path == "/":
                self.send_response(302)
                self.send_header("Location", auth)
                self.end_headers()
                return
            if u.path != reg.path or ("code" not in q and "error" not in q):
                self.send_response(404)
                self.end_headers()
                return
            if q.get("state", [""])[0] != state:
                return self._send(400, "Try again", "<p>That sign-in link is old. Scan the code on the Mac again.</p>")
            if "error" in q:
                result["error"] = "TickTick said: " + q["error"][0]
                return self._send(200, "Not signed in", "<p>%s</p>" % html.escape(result["error"]))
            j, err = exchange(env, q["code"][0], redirect)
            if err:
                result["error"] = err
                return self._send(200, "Not signed in", "<p>%s. Scan the code on the Mac again.</p>" % html.escape(err))
            result["token"] = j
            self._send(200, "Signed in", SIGNED_IN.format(token=html.escape(j["access_token"])))

    srv = ThreadingHTTPServer(("0.0.0.0", port), H)
    srv.timeout = 1
    print("\nScan this with your phone's camera (phone on the same Wi-Fi as this Mac), then tap Allow:\n")
    print(terminal_qr(start, args.light))
    print("\n  or open %s\n" % start)
    if args.open:
        os.system("open '%s'" % start)
    deadline = time.monotonic() + args.minutes * 60
    try:
        while "token" not in result and "error" not in result and time.monotonic() < deadline:
            srv.handle_request()
        time.sleep(1)  # let the page reach the phone
    finally:
        srv.server_close()
    if "token" not in result:
        sys.exit(result.get("error") or "No sign-in within %d min. Run it again." % args.minutes)
    j = result["token"]
    obtained = int(time.time())
    exp = obtained + int(j.get("expires_in") or LIFETIME_S)
    c.save_env({"TICKTICK_BADGE_ACCESS_TOKEN": j["access_token"], "TICKTICK_BADGE_TOKEN_SAVED_AT": now_iso(),
                "TICKTICK_BADGE_EXPIRES_AT": exp})
    print("Signed in: a read-only token (%s), saved on this Mac. It expires %s."
          % (j.get("scope", SCOPE), time.strftime("%d %b %Y", time.localtime(exp))))
    if args.no_usb:
        print("Now paste it on the badge (the steps are on your phone).")
        return
    if not install_usb(ticktick_object(j["access_token"], obtained, exp), args.wait):
        print("Paste it on the badge instead (the steps are on your phone), or run: tools/ticktick_login.py install")


def cmd_install(args):
    tok, obtained, exp = saved_token()
    if not tok:
        sys.exit("No badge token saved on this Mac: run tools/ticktick_login.py first.")
    if exp and exp < time.time():
        sys.exit("The saved token expired on %s: run tools/ticktick_login.py to sign in again." % time.ctime(exp))
    ok = install_usb(ticktick_object(tok, obtained, exp), args.wait, switch=not args.keep_source)
    sys.exit(0 if ok else 1)


def cmd_check(args):
    tok, _, exp = saved_token()
    if not tok:
        sys.exit("No badge token saved on this Mac.")
    r = c.api("GET", "/open/v1/project", tok)
    print("TickTick answered HTTP %s (%s)" % (r.status, "accepted" if r.status == 200 else "refused"))
    if exp:
        print("Expires %s (%d days left)." % (time.strftime("%d %b %Y", time.localtime(exp)),
                                               (exp - time.time()) // 86400))
    sys.exit(0 if r.status == 200 else 1)


def cmd_status(args):
    tok, obtained, exp = saved_token()
    if not tok:
        print("No badge token saved on this Mac.")
        return
    print("token %s, made %s, expires %s (%d days left)" % (
        c.mask(tok), time.strftime("%d %b %Y", time.localtime(obtained)) if obtained else "?",
        time.strftime("%d %b %Y", time.localtime(exp)) if exp else "?", (exp - time.time()) // 86400 if exp else -1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--open", action="store_true", help="open the sign-in in this Mac's browser")
    ap.add_argument("--light", action="store_true", help="QR for a terminal with a light background")
    ap.add_argument("--no-usb", action="store_true", help="don't copy it over USB (paste it on the badge)")
    ap.add_argument("--minutes", type=int, default=15, help="how long to wait for the Allow tap")
    ap.add_argument("--wait", type=int, default=10, help="minutes to wait for the badge on USB")
    sub = ap.add_subparsers(dest="cmd")
    for name, fn in (("install", cmd_install), ("check", cmd_check), ("status", cmd_status)):
        p = sub.add_parser(name)
        p.set_defaults(fn=fn)
        if name == "install":
            p.add_argument("--wait", type=int, default=10, help="minutes to wait for the badge on USB")
            p.add_argument("--keep-source", action="store_true", help="don't switch config task_source to ticktick")
    args = ap.parse_args()
    (getattr(args, "fn", None) or cmd_login)(args)


if __name__ == "__main__":
    main()
