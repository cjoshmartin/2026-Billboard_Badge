#!/usr/bin/env python3
"""The Google Calendar secret link (G1): get it from Josh's phone onto this Mac
and the badge, and measure the feed. The link is a credential: anyone with it
can read the whole calendar. This script never prints it.

    tools/gcal_link.py paste      serve a one-time page on the home Wi-Fi; paste the
                                  link(s) on the phone, Save. Saves gcal.env, then exits
    tools/gcal_link.py install    put the saved link(s) on the badge over USB
                                  (/data/secrets.json "gcal"), then restart it
    tools/gcal_link.py measure    download each feed here: size, time, headers, event
                                  counts (numbers only, never a title); --json FILE
    tools/gcal_link.py check      run the badge's own parser (cal/events.py) on the
                                  live feed for this month: how many bars, how long
    tools/gcal_link.py status     how many links are saved, and when (masked)
    tools/gcal_link.py forget     remove the links from this Mac

Where the link is kept:
* this Mac: gcal.env in the main checkout (next to ticktick_spike.env), chmod 600,
  git-ignored (override with GCAL_ENV);
* the badge: /data/secrets.json, key "gcal" (plan C-3 + D-55), masked in its log.

The paste page is on a random path, answers only addresses on the local network,
and stops after one Save (or --minutes). Nothing goes to git or the chat.

Getting the link (phone): Google Calendar on the web (calendar.google.com, "Desktop
site" in Safari) -> the gear -> Settings -> under "Settings for my calendars" tap
the calendar -> "Integrate calendar" -> "Secret address in iCal format" -> copy.
"""

import argparse
import html
import ipaddress
import json
import os
import re
import secrets as pysecrets
import socket
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "firmware" / "badge"))

PORT = 8766
MAX_LINKS = 3
WHO = os.environ.get("BADGE_WHO") or "gcal-link"  # an agent already holding the lock keeps it
SECRETS = "/data/secrets.json"
USER_AGENT = "badge-calendar/1"
ENV_KEYS = tuple("GCAL_ICS_URL_%d" % i for i in range(1, MAX_LINKS + 1)) + ("GCAL_SAVED_AT",)

# https://calendar.google.com/calendar/ical/<calendar id>/private-<key>/basic.ics (the shape is
# checked loosely: Google's own answer, fetched on Save, is the real test)
HOSTS = ("calendar.google.com", "www.google.com")


# ---------------------------------------------------------------- the env file (this Mac)


def main_checkout():
    """The calendar's main checkout: the folder holding .worktrees/."""
    for p in HERE.parents:
        if p.name == ".worktrees":
            return p.parent
    return REPO


def env_path():
    o = os.environ.get("GCAL_ENV")
    return Path(o) if o else main_checkout() / "gcal.env"


def load_env():
    path = env_path()
    out = {}
    if not path.exists():
        return out
    if path.stat().st_mode & 0o077:
        os.chmod(path, 0o600)
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def save_env(data):
    path = env_path()
    lines = ["# Google Calendar secret iCal link(s) for the badge (G1). Git-ignored, chmod 600.",
             "# A credential: anyone with a link reads the whole calendar. Never paste it into chat or git.",
             "# Written by tools/gcal_link.py paste."]
    for k in ENV_KEYS:
        if data.get(k):
            lines.append("%s=%s" % (k, data[k]))
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, path)
    os.chmod(path, 0o600)
    return path


def saved_links(env=None):
    env = load_env() if env is None else env
    return [env[k] for k in ENV_KEYS[:MAX_LINKS] if env.get(k)]


def mask(link):
    """Only what's safe to show: the host and that it's a private link."""
    if not link:
        return "(none)"
    return "calendar.google.com/…/private-…/basic.ics"


def clean_link(s):
    """What was pasted -> (the https link, None) or (None, why). Never echoes it."""
    s = (s or "").strip().strip("\"'<>").strip()
    if not s:
        return None, None
    for pre in ("webcal://", "http://"):
        if s.lower().startswith(pre):
            s = "https://" + s[len(pre):]
    u = urllib.parse.urlsplit(s)
    if u.hostname in HOSTS and "/calendar/ical/" not in u.path and ("cid=" in u.query or "/calendar/u/" in u.path
                                                                    or "/calendar/r" in u.path):
        return None, ("That's the calendar's share link (calendar.google.com/calendar/u/0?cid=…). On the same "
                      "settings page scroll down to Integrate calendar and copy the Secret address in iCal format: "
                      "it's a long link that ends in /basic.ics.")
    if u.scheme != "https" or u.hostname not in HOSTS or "/calendar/ical/" not in u.path:
        return None, "That isn't a Google Calendar iCal link (it starts with https://calendar.google.com/calendar/ical/)."
    if "/public/" in u.path:
        return None, "That's the public address. Copy the Secret address in iCal format instead."
    if "/private-" not in u.path or not u.path.endswith(".ics") or any(c.isspace() for c in s):
        return None, "That doesn't look like the whole Secret address in iCal format (it ends in /basic.ics)."
    return s, None


def shape(s):
    """A description of what was pasted that holds no secret (for the log)."""
    s = (s or "").strip()
    try:
        u = urllib.parse.urlsplit(s)
    except ValueError:
        return "unparseable, %d chars" % len(s)
    parts = u.path.split("/")
    last2 = [("private-<%d chars>" % (len(p) - 8)) if p.startswith("private-") else
             ("<%d chars>" % len(p) if len(p) > 12 else p) for p in parts[-2:]]
    return "scheme=%s host=%s segments=%d tail=%s len=%d query=%s" % (
        u.scheme or "-", u.hostname or "-", len(parts), "/".join(last2), len(s), bool(u.query))


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))  # no packet is sent
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def on_lan(addr):
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    return ip.is_private or ip.is_loopback or ip.is_link_local


# ---------------------------------------------------------------- reading a feed (numbers only)


def unfold(lines):
    """RFC 5545 3.1: a line starting with a space or tab continues the one before."""
    cur = None
    for ln in lines:
        if ln[:1] in (" ", "\t") and cur is not None:
            cur += ln[1:]
            continue
        if cur is not None:
            yield cur
        cur = ln
    if cur is not None:
        yield cur


def _ymd(s):
    from datetime import date

    try:
        return date(int(s[0:4]), int(s[4:6]), int(s[6:8]))
    except (ValueError, IndexError):
        return None


def stats_of(text):
    """Counts from an .ics body. Never keeps a title (SUMMARY) or a description."""
    st = {"vevents": 0, "all_day": 0, "multi_day_all_day": 0, "multi_day_recurring": 0, "timed": 0,
          "cancelled": 0, "with_rrule": 0, "with_exdate": 0, "with_recurrence_id": 0, "rrule_freq": {},
          "folded_lines": 0, "max_line": 0, "physical_lines": 0, "multi_day_by_year": {},
          "multi_day_len_days": {}, "tzid_dtstart": 0}
    raw = text.splitlines()
    st["physical_lines"] = len(raw)
    st["folded_lines"] = sum(1 for ln in raw if ln[:1] in (" ", "\t"))
    st["max_line"] = max((len(ln) for ln in raw), default=0)
    from cal import events as E

    ev = None
    sub = 0  # inside a VALARM (or another component) in the VEVENT
    for ln in unfold(raw):
        if ln == "BEGIN:VEVENT":
            ev = {}
            continue
        if ev is not None and ln.startswith("BEGIN:"):
            sub += 1
            continue
        if ev is not None and sub and ln.startswith("END:"):
            sub -= 1
            continue
        if sub:
            continue
        if ln == "END:VEVENT" and ev is not None:
            st["vevents"] += 1
            ds, de = ev.get("DTSTART", ""), ev.get("DTEND", "")
            allday = "VALUE=DATE" in ev.get("DTSTART;", "") and len(ds) == 8
            if ev.get("STATUS") == "CANCELLED":
                st["cancelled"] += 1
            if "RRULE" in ev:
                st["with_rrule"] += 1
                f = re.search(r"FREQ=([A-Z]+)", ev["RRULE"])
                k = f.group(1) if f else "?"
                st["rrule_freq"][k] = st["rrule_freq"].get(k, 0) + 1
            if ev.get("EXDATE"):
                st["with_exdate"] += 1
            if "RECURRENCE-ID" in ev:
                st["with_recurrence_id"] += 1
            if ev.get("TZID"):
                st["tzid_dtstart"] += 1
            if allday:
                st["all_day"] += 1
                d0 = _ymd(ds)
                d1 = _ymd(de[:8]) if de else None
                n = (d1 - d0).days if d0 and d1 else (E.dur_days(ev.get("DURATION", "")) or 1)
                if n >= 2:
                    st["multi_day_all_day"] += 1
                    if "RRULE" in ev:
                        st["multi_day_recurring"] += 1
                    y = ds[:4]
                    st["multi_day_by_year"][y] = st["multi_day_by_year"].get(y, 0) + 1
                    b = str(n) if n <= 7 else ("8-14" if n <= 14 else "15+")
                    st["multi_day_len_days"][b] = st["multi_day_len_days"].get(b, 0) + 1
            else:
                st["timed"] += 1
            ev = None
            continue
        if ev is None:
            continue
        name, _, value = ln.partition(":")
        key = name.split(";")[0]
        if key == "DTSTART":
            ev["DTSTART"] = value
            ev["DTSTART;"] = name
            if "TZID=" in name:
                ev["TZID"] = True
        elif key == "DTEND":
            ev["DTEND"] = value
        elif key in ("RRULE", "STATUS", "DURATION"):
            ev[key] = value
        elif key == "EXDATE":
            ev["EXDATE"] = True
        elif key == "RECURRENCE-ID":
            ev["RECURRENCE-ID"] = True
    return st


def fetch(link, headers=None, timeout=60):
    """(status, headers dict, body bytes, ms to first byte, ms total)."""
    req = urllib.request.Request(link, headers=dict({"User-Agent": USER_AGENT}, **(headers or {})))
    t0 = time.monotonic()
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers.items()), b"", int((time.monotonic() - t0) * 1000), 0
    t1 = time.monotonic()
    body = r.read()
    t2 = time.monotonic()
    return r.status, dict(r.headers.items()), body, int((t1 - t0) * 1000), int((t2 - t0) * 1000)


def quick_check(link):
    """For the paste page: ("ok" | "bad" | "unknown", message). Numbers only."""
    try:
        st, hd, body, _, ms = fetch(link, timeout=40)
    except Exception as e:
        return "unknown", "Couldn't reach Google from the Mac (%s). Saved; Claude checks it later." % type(e).__name__
    if st != 200:
        return "bad", "Google answered HTTP %d: that link doesn't work (reset, or not all copied). Copy it again." % st
    text = body.decode("utf-8", "replace")
    if "BEGIN:VCALENDAR" not in text[:200]:
        return "bad", "That link didn't give a calendar. Copy it again."
    s = stats_of(text)
    return "ok", "A calendar: %d KB, %d events, %d all-day events of 2+ days (%.1f s)." % (
        len(body) // 1024, s["vevents"], s["multi_day_all_day"], ms / 1000)


# ---------------------------------------------------------------- paste (the one-time page)

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>body{{font:17px/1.45 -apple-system,system-ui,sans-serif;margin:0;padding:20px;max-width:540px;color:#111;background:#f6f5f2}}
h2{{margin:.2em 0 .6em}} .k{{color:#d62020;font-size:12px;font-weight:700;letter-spacing:.04em}}
label{{display:block;margin:16px 0 6px;font-weight:600}} .o{{font-weight:400;color:#555}}
input{{width:100%;box-sizing:border-box;font:15px ui-monospace,monospace;padding:12px;border:1px solid #999;border-radius:10px}}
button{{margin-top:20px;width:100%;padding:14px;font-size:17px;border:0;border-radius:12px;background:#111;color:#fff}}
.h{{color:#555;font-size:14px}} .e{{background:#fde8e8;border-left:4px solid #d62020;padding:10px 12px;margin:12px 0}}
.ok{{background:#e8f5e9;border-left:4px solid #2e7d32;padding:10px 12px;margin:12px 0}}
ol{{padding-left:1.2em}} li{{margin:.35em 0}}</style></head>
<body><p class="k">CALENDAR</p><h2>{title}</h2>{body}</body></html>"""

FORM = """<p class="h">This page runs on your Mac ({host}). It saves the link to a private file there.
Nothing goes to git or the chat. The badge shows only all-day events of 2+ days.</p>
<ol class="h"><li>Google Calendar on the web &rarr; gear &rarr; <b>Settings</b></li>
<li>Under <b>Settings for my calendars</b>, tap your calendar</li>
<li><b>Integrate calendar</b> &rarr; <b>Secret address in iCal format</b> &rarr; copy</li></ol>
{errors}
<form method="post" autocomplete="off">
<label for="l1">Secret address in iCal format</label>
<input id="l1" name="link1" type="text" required autocapitalize="off" autocorrect="off" spellcheck="false" value="">
<label for="l2">Another calendar <span class="o">(optional)</span></label>
<input id="l2" name="link2" type="text" autocapitalize="off" autocorrect="off" spellcheck="false" value="">
<label for="l3">And another <span class="o">(optional)</span></label>
<input id="l3" name="link3" type="text" autocapitalize="off" autocorrect="off" spellcheck="false" value="">
<button type="submit">Save</button></form>"""


def cmd_paste(args):
    key = args.key or pysecrets.token_urlsafe(12)
    ip = lan_ip()
    host = "%s:%d" % (ip, args.port)
    url = "http://%s/g/%s" % (host, key)
    state = {"done": False}

    class H(BaseHTTPRequestHandler):
        def log_message(self, fmt, *a):  # method, masked path and status only
            sys.stderr.write("%s %s %s\n" % (self.command, "/g/…" if self.path.startswith("/g/") else "/…",
                                             a[1] if len(a) > 1 else ""))

        def _send(self, code, title, body):
            b = PAGE.format(title=title, body=body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def _allowed(self):
            if not on_lan(self.client_address[0]):
                self._send(403, "Not here", "<p>Only on the home network.</p>")
                return False
            if urllib.parse.urlsplit(self.path).path.rstrip("/") != "/g/" + key:
                self._send(404, "Not found", "<p>Nothing here.</p>")
                return False
            return True

        def do_GET(self):
            if self._allowed():
                self._send(200, "Calendar link", FORM.format(host=html.escape(host), errors=""))

        def do_POST(self):
            if not self._allowed():
                return
            n = int(self.headers.get("Content-Length") or 0)
            form = urllib.parse.parse_qs(self.rfile.read(min(n, 20000)).decode("utf-8", "replace"))
            links, errs = [], []
            for i in range(1, MAX_LINKS + 1):
                raw = (form.get("link%d" % i) or [""])[0]
                link, why = clean_link(raw)
                if why:
                    errs.append("Link %d: %s" % (i, why))
                    print("link %d refused (%s): %s" % (i, why[:40], shape(raw)), flush=True)
                elif link and link not in links:
                    links.append(link)
            if errs or not links:
                errs = errs or ["Paste the Secret address in iCal format."]
                box = "".join('<div class="e">%s</div>' % html.escape(e) for e in errs)
                return self._send(400, "Calendar link", FORM.format(host=html.escape(host), errors=box))
            checks = [quick_check(l) for l in links]
            bad = ["Link %d: %s" % (i + 1, m) for i, (k, m) in enumerate(checks) if k == "bad"]
            if bad:
                box = "".join('<div class="e">%s</div>' % html.escape(e) for e in bad)
                print("not saved: %s" % "; ".join(bad), flush=True)
                return self._send(400, "Calendar link", FORM.format(host=html.escape(host), errors=box))
            data = {"GCAL_SAVED_AT": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            for i, l in enumerate(links):
                data["GCAL_ICS_URL_%d" % (i + 1)] = l
            path = save_env(data)
            rows = "".join('<div class="%s">Calendar %d: %s</div>' % ("ok" if k == "ok" else "e", i + 1, html.escape(m))
                           for i, (k, m) in enumerate(checks))
            self._send(200, "Saved. Thank you!", rows + "<p>You can close this page. Claude takes it from here.</p>")
            print("saved %d link(s) to %s (chmod 600): %s" % (len(links), path,
                  "; ".join("%d: %s" % (i + 1, m) for i, (_, m) in enumerate(checks))), flush=True)
            state["done"] = True

    srv = ThreadingHTTPServer(("0.0.0.0", args.port), H)
    srv.timeout = 1
    srv.daemon_threads = False
    print("Open this on a phone on the same Wi-Fi (or on this Mac):\n  %s" % url)
    print("Waiting up to %d min for one Save; then this exits." % args.minutes, flush=True)
    if args.url_file:
        fd = os.open(args.url_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(url + "\n")
    deadline = time.monotonic() + args.minutes * 60
    try:
        while not state["done"] and time.monotonic() < deadline:
            srv.handle_request()
    finally:
        srv.server_close()
    if not state["done"]:
        sys.exit("timed out: nothing saved")


# ---------------------------------------------------------------- measure / check


def cmd_measure(args):
    links = saved_links()
    if not links:
        sys.exit("No link saved on this Mac: run tools/gcal_link.py paste first.")
    out = []
    for i, link in enumerate(links, 1):
        st, hd, body, ttfb, ms = fetch(link)
        h = {k.lower(): v for k, v in hd.items()}
        row = {"link": i, "status": st, "bytes": len(body), "ttfb_ms": ttfb, "ms": ms,
               "headers": {k: h.get(k) for k in ("content-type", "content-length", "transfer-encoding",
                                                  "content-encoding", "cache-control", "etag", "last-modified",
                                                  "expires", "accept-ranges", "vary")}}
        if st == 200:
            row.update(stats_of(body.decode("utf-8", "replace")))
            # does Google shrink it? gzip, conditional GET, a range
            for name, hdrs in (("gzip", {"Accept-Encoding": "gzip"}),
                               ("range_0_1023", {"Range": "bytes=0-1023"})):
                try:
                    s2, h2, b2, _, ms2 = fetch(link, hdrs)
                    h2 = {k.lower(): v for k, v in h2.items()}
                    row[name] = {"status": s2, "bytes": len(b2), "ms": ms2,
                                 "content-encoding": h2.get("content-encoding"),
                                 "content-range": h2.get("content-range")}
                except Exception as e:
                    row[name] = {"error": type(e).__name__}
            cond = {}
            if h.get("etag"):
                cond["If-None-Match"] = h["etag"]
            if h.get("last-modified"):
                cond["If-Modified-Since"] = h["last-modified"]
            if cond:
                s3, _, b3, _, ms3 = fetch(link, cond)
                row["conditional"] = {"status": s3, "bytes": len(b3), "ms": ms3, "sent": sorted(cond)}
            else:
                row["conditional"] = {"status": None, "note": "no ETag or Last-Modified to send"}
            for q in ("?start-min=2026-12-01T00:00:00Z", "?futureevents=true"):
                try:
                    s4, _, b4, _, ms4 = fetch(link + q)
                    row["query " + q] = {"status": s4, "bytes": len(b4), "ms": ms4}
                except Exception as e:
                    row["query " + q] = {"error": type(e).__name__}
        out.append(row)
    text = json.dumps(out, indent=1, sort_keys=True)
    print(text)
    if args.json:
        Path(args.json).write_text(text + "\n")


def cmd_check(args):
    """The badge's own streaming parser (cal/events.py) on the live feed(s),
    filtered (what the badge asks for) and whole. Numbers only."""
    from cal import events as E
    from cal import log

    log.echo = False
    links = saved_links()
    if not links:
        sys.exit("No link saved on this Mac.")
    t = time.localtime()
    y, m = (args.year, args.month) if args.year else (t.tm_year, t.tm_mon)
    lo, hi = E.window((y, m, 1))
    for i, link in enumerate(links, 1):
        for name, url in (("filtered", E.filtered(link, lo, hi)), ("whole", link)):
            t0 = time.monotonic()
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            p = E.Parser(lo, hi)
            with urllib.request.urlopen(req, timeout=60) as r:
                while True:
                    chunk = r.read(2048)
                    if not chunk:
                        break
                    p.feed(chunk)
            evs = p.close()
            s = p.stats()
            print("link %d %-8s: %7d bytes in %.1f s, %4d VEVENTs, %d bars for %04d-%02d and the next month "
                  "(multi-day %d, recurring %d, skipped rules %d)"
                  % (i, name, s["bytes"], time.monotonic() - t0, s["vevents"], len(evs), y, m, s["multi_day"],
                     s["recurring"], s["rrule_skipped"]))


# ---------------------------------------------------------------- the badge (USB)


def gcal_object(links, saved_at=None):
    from cal import contracts as C

    g = {"urls": list(links), "saved_at": saved_at}
    errs = C.gcal_errors(g)
    if errs or not C.gcal_connected(g):
        raise SystemExit("the saved link(s) don't fit C-3's gcal: " + "; ".join(errs))
    return g


def merge_secrets(raw, g):
    """secrets.json bytes from the badge + the gcal object -> new bytes."""
    from cal import contracts as C

    try:
        sec = json.loads(raw.decode()) if raw else {}
    except ValueError:
        sec = {}
    if not isinstance(sec, dict):
        sec = {}
    sec.setdefault("v", C.SECRETS_VERSION)
    sec.setdefault("wifi", [])
    if g is None:
        sec.pop("gcal", None)
    else:
        sec["gcal"] = g
    C.validate_secrets(sec)  # raises without showing values
    return json.dumps(sec).encode()


def install_usb(g, wait_min=10, reset=True):
    import badge

    lk = badge.read_lock()
    had = bool(lk and lk.get("who") == WHO and lk.get("until", 0) > time.time() + 300)
    ok, msg = (True, "") if had else badge.take_lock(WHO, 15, "gcal_link install", wait_s=120)
    if not ok:
        print("The badge is in use by another tool (%s). Try again later." % msg)
        return False
    try:
        if not badge.glob.glob(badge.PORT_GLOB):
            print("Plug the badge into this Mac and press its update button (Menu -) to wake it.")
            print("Waiting up to %d min." % wait_min, flush=True)
        port = badge.wait_port(wait_min * 60)
        with badge.Board(port) as b:
            b.enter_raw()
            try:
                raw = b.fs_read(SECRETS)
            except badge.BadgeError:
                raw = b""
            b.fs_write(SECRETS, merge_secrets(raw, g))
            check = json.loads(b.fs_read(SECRETS).decode())
            if (check.get("gcal") or None) != g:
                print("The link didn't stick on the badge. Try again.")
                return False
            if reset:
                b.hard_reset(wait=False)
        print("Installed %s. %s" % ("%d link(s)" % len(g["urls"]) if g else "no links (removed)",
                                     "The badge restarts and loads them (about a minute)." if reset else ""))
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


def saved_at_epoch(env):
    try:
        return int(datetime.fromisoformat(env["GCAL_SAVED_AT"]).timestamp())
    except (KeyError, ValueError):
        return None


def cmd_install(args):
    env = load_env()
    links = saved_links(env)
    if not links and not args.remove:
        sys.exit("No link saved on this Mac: run tools/gcal_link.py paste first.")
    g = None if args.remove else gcal_object(links, saved_at_epoch(env))
    sys.exit(0 if install_usb(g, args.wait, reset=not args.no_reset) else 1)


def cmd_status(args):
    env = load_env()
    links = saved_links(env)
    print("%d link(s) saved in %s%s" % (len(links), env_path(),
                                         (", on " + env["GCAL_SAVED_AT"]) if env.get("GCAL_SAVED_AT") else ""))
    for i, l in enumerate(links, 1):
        print("  %d: %s" % (i, mask(l)))


def cmd_forget(args):
    p = env_path()
    if p.exists():
        p.unlink()
        print("removed %s" % p)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("paste")
    p.add_argument("--port", type=int, default=PORT)
    p.add_argument("--minutes", type=int, default=240)
    p.add_argument("--url-file", help="also write the page's URL here (chmod 600), for an agent to relay")
    p.add_argument("--key", help="reuse this random path (keeps a link already sent working)")
    p.set_defaults(fn=cmd_paste)
    p = sub.add_parser("measure")
    p.add_argument("--json", help="write the numbers here")
    p.set_defaults(fn=cmd_measure)
    p = sub.add_parser("check")
    p.add_argument("--year", type=int)
    p.add_argument("--month", type=int)
    p.set_defaults(fn=cmd_check)
    p = sub.add_parser("install")
    p.add_argument("--wait", type=int, default=10, help="minutes to wait for the badge on USB")
    p.add_argument("--remove", action="store_true", help="take the links off the badge")
    p.add_argument("--no-reset", action="store_true")
    p.set_defaults(fn=cmd_install)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    sub.add_parser("forget").set_defaults(fn=cmd_forget)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
