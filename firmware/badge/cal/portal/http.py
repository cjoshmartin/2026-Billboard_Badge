"""The setup page's HTTP server (asyncio, port 80 on the AP's address only).

Routes (plan 3.2):
  GET  /              the page for the current state (pages.render)
  GET  /networks      JSON: the scanned list
  POST /connect       ssid, psk, tz, hidden (form or JSON) -> join in the background
  GET  /status        JSON: {"state", "ssid", "reason", "message"}
  POST /done          close the portal
  GET/POST /ticktick  T1: paste the TickTick token (tt.py)
  GET/POST /calendar  G1: paste the Google Calendar secret link (gcal.py)
  captive probes      302 to http://<ap ip>/ (Apple, Android, Windows, Firefox);
                      once connected, each OS's own "online" answer (ONLINE, X1)
  anything else GET   302 to the page too (any host: the DNS sends everything here)

Limits: the request head is at most 2 KB and the body 1 KB (else 431/413),
10 s to send each, one request per connection.
"""

import asyncio
import json

from cal import log
from cal.portal import netlist, pages

MAX_HEAD = 2048
MAX_BODY = 1024
READ_TIMEOUT_S = 10

PROBES = (
    "/hotspot-detect.html", "/library/test/success.html",  # Apple
    "/generate_204", "/gen_204",  # Android, ChromeOS
    "/connecttest.txt", "/ncsi.txt", "/redirect",  # Windows
    "/canonical.html", "/success.txt",  # Firefox
)

# X1 (D-44): once the join worked, answer the probes the way the real servers
# do, so the phone sees "online": iOS then turns the sign-in sheet's Cancel
# into Done, Android gets its 204. Exact bodies from captive.apple.com,
# connectivitycheck.gstatic.com, msftconnecttest.com and detectportal.firefox.com.
APPLE_SUCCESS = "<HTML><HEAD><TITLE>Success</TITLE></HEAD><BODY>Success</BODY></HTML>\n"
ONLINE = {
    "/hotspot-detect.html": (200, APPLE_SUCCESS, "text/html"),
    "/library/test/success.html": (200, APPLE_SUCCESS, "text/html"),
    "/generate_204": (204, "", "text/plain"),
    "/gen_204": (204, "", "text/plain"),
    "/connecttest.txt": (200, "Microsoft Connect Test", "text/plain"),
    "/ncsi.txt": (200, "Microsoft NCSI", "text/plain"),
    "/success.txt": (200, "success\n", "text/plain"),
}

REASONS = {200: "OK", 204: "No Content", 302: "Found", 303: "See Other", 400: "Bad Request", 404: "Not Found",
           405: "Method Not Allowed", 409: "Conflict", 413: "Payload Too Large",
           431: "Request Header Fields Too Large"}


class BadRequest(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


# ---------------------------------------------------------------- parsing (pure)


def unquote_plus(s):
    """Form decoding: '+' is a space, %XX a byte; the bytes are UTF-8."""
    s = s.replace("+", " ")
    if "%" not in s:
        return s
    out = bytearray()
    b = s.encode()
    i = 0
    while i < len(b):
        if b[i] == 0x25 and i + 2 < len(b):
            try:
                out.append(int(b[i + 1:i + 3].decode(), 16))
                i += 3
                continue
            except (ValueError, UnicodeError):
                pass
        out.append(b[i])
        i += 1
    try:
        return bytes(out).decode()
    except UnicodeError:
        return "".join(chr(c) if c < 128 else "?" for c in out)


def parse_qs(s):
    """'a=1&b=x+y' -> {'a': '1', 'b': 'x y'} (last value wins)."""
    out = {}
    for part in s.split("&"):
        if not part:
            continue
        k, _, v = part.partition("=")
        out[unquote_plus(k)] = unquote_plus(v)
    return out


def parse_head(head):
    """The bytes before the blank line -> (method, path, query dict, headers dict)."""
    try:
        text = head.decode()
    except UnicodeError:
        raise BadRequest(400)
    lines = text.split("\r\n")
    parts = lines[0].split(" ")
    if len(parts) != 3 or not parts[2].startswith("HTTP/"):
        raise BadRequest(400)
    method, target = parts[0], parts[1]
    path, _, qs = target.partition("?")
    if path.startswith("http://"):  # absolute form
        path = "/" + path[7:].partition("/")[2]
    headers = {}
    for line in lines[1:]:
        if not line:
            continue
        k, sep, v = line.partition(":")
        if not sep:
            raise BadRequest(400)
        headers[k.strip().lower()] = v.strip()
    return method, path, parse_qs(qs), headers


def parse_body(body, headers):
    """A form or JSON body -> dict of strings."""
    ctype = headers.get("content-type", "")
    text = body.decode() if body else ""
    if "json" in ctype:
        try:
            doc = json.loads(text)
        except ValueError:
            raise BadRequest(400)
        if not isinstance(doc, dict):
            raise BadRequest(400)
        return {k: v if isinstance(v, str) else str(v) for k, v in doc.items()}
    return parse_qs(text)


async def read_request(reader, timeout=READ_TIMEOUT_S):
    """Read one request with the size limits -> (method, path, query, headers, body bytes)."""
    buf = b""
    while b"\r\n\r\n" not in buf:
        if len(buf) > MAX_HEAD:
            raise BadRequest(431)
        chunk = await asyncio.wait_for(reader.read(512), timeout)
        if not chunk:
            if not buf:
                return None
            raise BadRequest(400)
        buf += chunk
    head, _, rest = buf.partition(b"\r\n\r\n")
    if len(head) > MAX_HEAD:
        raise BadRequest(431)
    method, path, query, headers = parse_head(head)
    try:
        length = int(headers.get("content-length", "0"))
    except ValueError:
        raise BadRequest(400)
    if length < 0 or length > MAX_BODY:
        raise BadRequest(413)
    body = rest[:length]
    while len(body) < length:
        chunk = await asyncio.wait_for(reader.read(length - len(body)), timeout)
        if not chunk:
            raise BadRequest(400)
        body += chunk
    return method, path, query, headers, body


def response(code, body=b"", ctype="text/html; charset=utf-8", extra=None):
    if isinstance(body, str):
        body = body.encode()
    head = "HTTP/1.1 %d %s\r\nContent-Type: %s\r\nContent-Length: %d\r\nCache-Control: no-store\r\nConnection: close\r\n" % (
        code, REASONS.get(code, ""), ctype, len(body))
    for k, v in (extra or {}).items():
        head += "%s: %s\r\n" % (k, v)
    return head.encode() + b"\r\n", body


def redirect(location, code=302):
    return response(code, '<a href="%s">Calendar setup</a>' % location, extra={"Location": location})


def json_response(code, doc):
    return response(code, json.dumps(doc), "application/json")


def wants_json(headers):
    return "application/json" in headers.get("accept", "") or "json" in headers.get("content-type", "")


# ---------------------------------------------------------------- routes


async def route(sess, method, path, query, headers, body):
    """-> (head bytes, body bytes). sess is the portal's Session."""
    home = "http://%s/" % sess.ip
    if method == "HEAD":
        head, _ = await route(sess, "GET", path, query, headers, body)
        return head, b""
    if path == "/" and method == "GET":
        if "scan" in query and sess.state not in ("connecting", "connected", "done"):
            await sess.rescan()
        return response(200, pages.render(sess, query))
    if path == "/networks" and method == "GET":
        return json_response(200, {"networks": [{k: n[k] for k in ("ssid", "rssi", "lock", "bars", "refuse")}
                                                for n in sess.networks]})
    if path == "/status" and method == "GET":
        return json_response(200, sess.status())
    if path == "/connect":
        if method != "POST":
            return redirect(home)
        form = parse_body(body, headers)
        code, doc = sess.connect(form.get("ssid", ""), form.get("psk", ""), form.get("tz", "").strip(),
                                 hidden=bool(form.get("hidden")), city=form.get("city"), unit=form.get("unit"))
        if wants_json(headers):
            return json_response(code, doc)
        return redirect("/", 303)
    if path == "/done":
        if method != "POST":
            return redirect(home)
        ok = sess.done()
        if wants_json(headers):
            return json_response(200 if ok else 409, sess.status())
        return redirect("/", 303)
    if method == "GET" and path in ONLINE and sess.state in ("connected", "done"):
        sess.probes_ok += 1
        log.info("portal", "probe online", path=path[:40], ua=headers.get("user-agent", "")[:48])
        c, text, ctype = ONLINE[path]
        return response(c, text, ctype)
    if path in ("/ticktick", "/calendar"):  # T1: the TickTick token (tt.py); G1: the calendar link (gcal.py)
        if path == "/ticktick":
            from cal.portal import tt
        else:
            from cal.portal import gcal as tt

        code, out = tt.route(sess, method, query, parse_body(body, headers) if method == "POST" else None,
                             wants_json(headers))
        if isinstance(out, dict):
            return json_response(code, out)
        return redirect(out, 303) if code == 303 else response(code, out)
    if method == "GET":
        # Log who probes what: the per-OS captive behaviour goes in the handoff
        log.info("portal", "probe" if path in PROBES else "redirect", path=path[:40],
                 host=headers.get("host", "")[:40], ua=headers.get("user-agent", "")[:48])
        return redirect(home)
    return response(404, "Not found", "text/plain")


class Server:
    def __init__(self, sess):
        self.sess = sess
        self.server = None
        self.requests = 0

    async def handle(self, reader, writer):
        try:
            try:
                req = await read_request(reader)
                if req is None:
                    return
                method, path, query, headers, body = req
                self.requests += 1
                self.sess.touch()
                head, out = await route(self.sess, method, path, query, headers, body)
            except BadRequest as e:
                head, out = response(e.code, "Bad request", "text/plain")
            except asyncio.TimeoutError:
                return
            writer.write(head)
            for i in range(0, len(out), 2048):
                writer.write(out[i:i + 2048])
                await writer.drain()
            await writer.drain()
        except Exception as e:
            log.warn("portal", "request failed", err=repr(e))
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    async def start(self, host, port=80):
        self.server = await asyncio.start_server(self.handle, host, port, backlog=4)

    def stop(self):
        if self.server:
            self.server.close()
