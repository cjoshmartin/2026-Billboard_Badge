"""Remote control through a file on GitHub (C1, D-49 to D-53).

Josh edits `remote/badge.json` on `main` from the GitHub app. Every wake reads
it right after Wi-Fi and the clock (one small verified TLS GET, ~1 to 2 s), so
a change lands at the next scheduled wake (00:05, 07:00, 12:00, 18:00) or the
next press of the update button. Nothing here ever fails the wake.

    {"v": 1, "city": "Chicago", "units": "C", "wake_times": ["00:05", "08:00"],
     "low_battery": 15, "refresh": 3, "firmware": "badge-2"}

Every key but "v" is optional. **A key that's there wins over the badge's own
setting; take it out and the badge's own setting is back.** Unknown keys are
ignored; a bad value is ignored (as if the key weren't there) with a log line;
a file that's missing, unreachable or not v1 changes nothing (the last good
one stays in force). Secrets never go in it: it's public.

  city         the weather's city (looked up once; the IP guess stays underneath)
  units        "F" or "C"
  wake_times   1 to 6 "HH:MM" local times; 00:05 is added when none is between
               00:00 and 00:59 (the date has to change on the panel)
  low_battery  the charge-me level, 5..50 %. Read before Wi-Fi, so it takes
               effect from the wake after the one that fetched it
  refresh      any number or short text; a new value forces one full refresh
  firmware     a tag or commit sha with a build on the badge-builds branch
               (.github/workflows/badge-build.yml). Installed when it differs
               from /cal/version.json; see fwguard.py for the swap and rollback

Files: /data/remote.json (the last good overrides), /data/remote_state.json
(the refresh value seen, the remote city's coordinates, the last firmware
failure), /cal/version.json (what's installed), /upd/ (fwguard.py).
"""

import json
import os

from cal import contracts as C

REPO = "cjoshmartin/E-paper-TickTick-calendar"
HOST = "raw.githubusercontent.com"
BRANCH = "main"
FILE = "remote/badge.json"
BUILDS = "badge-builds"  # the branch the build workflow writes builds/<ref>/ to
CACHE_PATH = "/data/remote.json"
STATE_PATH = "/data/remote_state.json"
VERSION_PATH = "/cal/version.json"
CA_FILES = ("isrg_x1.der", "digicert_g2.der", "usertrust_rsa.der")  # in cal/certs/
TIMEOUT_S = 15
MAX_FILE = 4096
MAX_MANIFEST = 32 * 1024
FILE_VERSION = 1
MAX_WAKES = 6
MIDNIGHT = "00:05"
LOW_RANGE = (5, 50)
NONCE_MAX = 40
REF_MAX = 64
FW_RETRY_S = 24 * 3600  # a failed install is tried again after this (or on a button press)
FW_MIN_PCT = 20  # on battery, don't start an install below this
FREE_MARGIN = 64 * 1024
KEYS = ("v", "city", "units", "wake_times", "low_battery", "refresh", "firmware")


class RemoteError(Exception):
    pass


class FwError(Exception):
    pass


# ---------------------------------------------------------------- validation (pure)


def norm_hhmm(s):
    """'7:00' or '07:00' -> '07:00', else None."""
    if not isinstance(s, str):
        return None
    s = s.strip()
    h, sep, m = s.partition(":")
    if not sep or not 1 <= len(h) <= 2 or len(m) != 2 or not h.isdigit() or not m.isdigit():
        return None
    h, m = int(h), int(m)
    if h > 23 or m > 59:
        return None
    return "%02d:%02d" % (h, m)


def norm_wake_times(v):
    """A remote wake_times value -> sorted distinct 'HH:MM' list (00:05 added
    when none is in the first hour), or None if it isn't valid."""
    if not isinstance(v, list) or not 1 <= len(v) <= MAX_WAKES:
        return None
    out = []
    for x in v:
        n = norm_hhmm(x)
        if n is None:
            return None
        if n not in out:
            out.append(n)
    if not any(t < "01:00" for t in out):
        out.append(MIDNIGHT)
    out.sort()
    return out if len(out) <= MAX_WAKES else None


def valid_ref(v):
    """A tag or sha: letters, digits, . _ - /, no '..', <= 64 chars."""
    if not isinstance(v, str) or not 1 <= len(v) <= REF_MAX or ".." in v or v.startswith(("/", "-")):
        return False
    for ch in v:
        if not (ch.isalpha() or ch.isdigit() or ch in "._-/"):
            return False
    return v.isascii() if hasattr(v, "isascii") else all(ord(c) < 128 for c in v)


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def parse_doc(doc):
    """The remote file's JSON -> (overrides, notes), or (None, notes) if the
    whole file is to be ignored. Overrides use config.json's names:
    city, temp_unit, wake_times, low_battery_pct, plus refresh and firmware."""
    if not isinstance(doc, dict):
        return None, ["not a JSON object: ignored"]
    if doc.get("v") != FILE_VERSION:
        return None, ["v is %r, not %d: ignored" % (doc.get("v"), FILE_VERSION)]
    ov, notes = {}, []
    for k in doc:
        if k not in KEYS:
            notes.append("unknown key %r ignored" % (k,))
    if "city" in doc:
        from cal import weather

        c = weather.clean_city(doc["city"]) if isinstance(doc["city"], str) else ""
        if len(c) >= 2:
            ov["city"] = c
        else:
            notes.append("city %r ignored: a name, 2 to 64 characters" % (doc["city"],))
    if "units" in doc:
        u = doc["units"].strip().upper() if isinstance(doc["units"], str) else None
        u = {"°F": "F", "°C": "C"}.get(u, u)
        if u in C.TEMP_UNITS:
            ov["temp_unit"] = u
        else:
            notes.append("units %r ignored: \"F\" or \"C\"" % (doc["units"],))
    if "wake_times" in doc:
        wt = norm_wake_times(doc["wake_times"])
        if wt:
            ov["wake_times"] = wt
        else:
            notes.append("wake_times %r ignored: 1 to %d \"HH:MM\" times" % (doc["wake_times"], MAX_WAKES))
    if "low_battery" in doc:
        lb = doc["low_battery"]
        if _is_int(lb) and LOW_RANGE[0] <= lb <= LOW_RANGE[1]:
            ov["low_battery_pct"] = lb
        else:
            notes.append("low_battery %r ignored: a whole number %d..%d" % ((lb,) + LOW_RANGE))
    if "refresh" in doc:
        r = doc["refresh"]
        if (_is_int(r) or isinstance(r, str)) and 0 < len(str(r)) <= NONCE_MAX:
            ov["refresh"] = str(r)
        else:
            notes.append("refresh %r ignored: a number or short text" % (r,))
    if "firmware" in doc:
        f = doc["firmware"].strip() if isinstance(doc["firmware"], str) else None
        if f and valid_ref(f):
            ov["firmware"] = f
        else:
            notes.append("firmware %r ignored: a tag or commit sha" % (doc["firmware"],))
    return ov, notes


SETTINGS = ("city", "temp_unit", "wake_times", "low_battery_pct")


def effective(local, ov, place=None):
    """The config this wake uses: config.json's values (`local`, C-2) with the
    remote overrides on top. `place`: the remote city's lookup
    {"query", "city", "lat", "lon"} from remote_state.json. A copy; `local`
    isn't changed and nothing is saved."""
    cfg = dict(local)
    ov = ov or {}
    for k in ("temp_unit", "wake_times", "low_battery_pct"):
        if k in ov:
            cfg[k] = list(ov[k]) if k == "wake_times" else ov[k]
    if "city" in ov:
        cfg["city_source"] = "typed"
        if isinstance(place, dict) and place.get("query") == ov["city"] and place.get("lat") is not None:
            cfg.update(city=place["city"], lat=place["lat"], lon=place["lon"])
        else:
            cfg.update(city=ov["city"], lat=None, lon=None)  # weather.resolve() geocodes it
    return cfg


def changes(old, new):
    """[(key, old value, new value)] between two override dicts."""
    old, new = old or {}, new or {}
    out = []
    for k in sorted(set(old) | set(new)):
        if old.get(k) != new.get(k):
            out.append((k, old.get(k), new.get(k)))
    return out


def matches(ref, inst):
    """Does the firmware line name what's installed (/cal/version.json)?"""
    if not ref or not isinstance(inst, dict):
        return False
    if ref == inst.get("ref"):
        return True
    commit = inst.get("commit") or ""
    r = ref.lower()
    return len(r) >= 7 and all(c in "0123456789abcdef" for c in r) and commit.startswith(r) \
        and not inst.get("dirty")


def update_wanted(ov, inst, last, st, now, button=False, bat=None, pending=None):
    """(ref or None, why): should this wake install a firmware build?"""
    ref = (ov or {}).get("firmware")
    if not ref:
        return None, "no firmware line"
    if matches(ref, inst):
        return None, "current"
    if pending:
        return None, "an update is still in its trial (%s)" % pending
    if isinstance(last, dict) and last.get("result") == "rolled_back" and last.get("ref") == ref:
        return None, "rolled back: change the firmware line to try again"
    f = (st or {}).get("fw_fail")
    if isinstance(f, dict) and f.get("ref") == ref and now - (f.get("at") or 0) < FW_RETRY_S and not button:
        return None, "failed %s ago, retry later" % _ago(now - (f.get("at") or 0))
    if bat and not bat.get("usb") and bat.get("pct") is not None and bat["pct"] < FW_MIN_PCT:
        return None, "battery under %d%%" % FW_MIN_PCT
    return ref, "update"


def _ago(s):
    return "%dh" % (s // 3600) if s >= 3600 else "%dm" % (s // 60)


def check_manifest(doc, ref):
    """A build's manifest.json -> (files, units, total bytes). Raises FwError.
    files: [(path, size, sha256 hex)] in bundle order."""
    import fwguard

    if not isinstance(doc, dict) or doc.get("v") != 1:
        raise FwError("manifest: not v1")
    if doc.get("ref") != ref:
        raise FwError("manifest: for %r, not %r" % (doc.get("ref"), ref))
    files = doc.get("files")
    if not isinstance(files, list) or not files:
        raise FwError("manifest: no files")
    out, seen, units, total = [], set(), [], 0
    for f in files:
        if not isinstance(f, dict):
            raise FwError("manifest: bad entry")
        path, size, h = f.get("path"), f.get("size"), f.get("sha256")
        u = fwguard.unit_of(path)
        if u is None:
            raise FwError("manifest: %r isn't something an update may replace" % (path,))
        if path in seen:
            raise FwError("manifest: %r twice" % path)
        if not _is_int(size) or size < 0:
            raise FwError("manifest: bad size for %r" % path)
        if not isinstance(h, str) or len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
            raise FwError("manifest: bad sha256 for %r" % path)
        seen.add(path)
        if u not in units:
            units.append(u)
        total += size
        out.append((path, size, h))
    for need in ("/boot.py", "/main.py", VERSION_PATH):
        if need not in seen:
            raise FwError("manifest: %s missing" % need)
    b = doc.get("bundle")
    if not isinstance(b, dict) or b.get("size") != total:
        raise FwError("manifest: the bundle size doesn't match the files")
    return out, units, total


def check_boot(text):
    """A new boot.py must start with fwguard's block, or a broken one could
    leave the badge awake at the REPL with no rollback."""
    import fwguard

    if not text.startswith(fwguard.GUARD_BLOCK):
        raise FwError("boot.py doesn't start with the update guard")


def check_compiles(name, text):
    try:
        compile(text, name, "exec")
    except SyntaxError as e:
        raise FwError("%s doesn't compile: %r" % (name, e))
    except NameError:  # a build without compile(): skip the check
        pass


# ---------------------------------------------------------------- files


def _read_json(path):
    from cal import config

    return config._read_json(path)


def _write_json(path, doc):
    from cal import config

    config._write_json(path, doc)


def load_cache():
    d = _read_json(CACHE_PATH)
    return d.get("ov") if isinstance(d, dict) and isinstance(d.get("ov"), dict) else {}


def load_state():
    d = _read_json(STATE_PATH)
    return d if isinstance(d, dict) else {"v": 1}


def save_state(st):
    st["v"] = 1
    _write_json(STATE_PATH, st)


def installed():
    d = _read_json(VERSION_PATH)
    return d if isinstance(d, dict) else None


def current(local):
    """The config with the last fetched overrides (what this wake uses before
    and after the fetch, and what safe_sleep's next wake uses)."""
    return effective(local, load_cache(), load_state().get("place"))


def save_place(cfg_eff, local=None):
    """weather.update()'s save_cfg: where the weather is for.

    With a remote city, its coordinates go into remote_state.json, so the
    badge's own city (the IP guess or the setup page's) stays underneath.
    Without one, only the place keys go into config.json, never a remote
    override (units, wake times...)."""
    from cal import config

    ov = load_cache()
    if "city" in ov:
        st = load_state()
        st["place"] = {"query": ov["city"], "city": cfg_eff.get("city"), "lat": cfg_eff.get("lat"),
                       "lon": cfg_eff.get("lon")}
        save_state(st)
        return
    loc = local if local is not None else config.load_config()
    for k in ("city", "lat", "lon", "city_source"):
        loc[k] = cfg_eff.get(k)
    config.save_config(loc)


# ---------------------------------------------------------------- HTTPS with pinned roots

_cas = None
_good = 0  # the root that worked last (try it first)


def _ca_dir():
    try:
        here = __file__
    except NameError:
        here = "/cal/remote.py"
    i = max(here.rfind("/"), here.rfind("\\"))
    return (here[:i] if i >= 0 else ".") + "/certs/"


def _load_cas():
    global _cas
    if _cas is None:
        out = []
        for n in CA_FILES:
            try:
                with open(_ca_dir() + n, "rb") as f:
                    out.append(f.read())
            except OSError:
                pass
        if not out:
            raise RemoteError("no root certificates in cal/certs")
        _cas = out
    return _cas


def _is_cert_error(e):
    s = repr(e).lower()
    return "certificate" in s or "verify" in s or "x509" in s


class Response:
    """An open HTTP/1.0 reply: status, headers, then read(n) from the body."""

    def __init__(self, sock, mp):
        self.sock = sock
        self._rd = sock.read if mp else sock.recv
        self.buf = b""
        self.status = 0
        self.headers = {}
        self.length = None

    def _more(self, n=2048):
        return self._rd(n) or b""

    def head(self):
        while b"\r\n\r\n" not in self.buf:
            b = self._more(1024)
            if not b:
                raise RemoteError("no HTTP header")
            self.buf += b
            if len(self.buf) > 16384:
                raise RemoteError("HTTP header too big")
        head, _, self.buf = self.buf.partition(b"\r\n\r\n")
        lines = head.split(b"\r\n")
        parts = lines[0].split(b" ")
        if len(parts) < 2 or not parts[0].startswith(b"HTTP/"):
            raise RemoteError("not an HTTP reply")
        self.status = int(parts[1])
        for ln in lines[1:]:
            k, _, v = ln.partition(b":")
            self.headers[k.strip().lower().decode()] = v.strip().decode()
        if self.headers.get("transfer-encoding", "").lower() == "chunked":
            raise RemoteError("chunked reply")
        if "content-length" in self.headers:
            self.length = int(self.headers["content-length"])
        self.left = self.length
        return self

    def read(self, n):
        """Up to n body bytes; b"" at the end."""
        if self.left is not None:
            n = min(n, self.left)
            if n <= 0:
                return b""
        if not self.buf:
            self.buf = self._more(max(n, 512))
        out, self.buf = self.buf[:n], self.buf[n:]
        if self.left is not None:
            self.left -= len(out)
        return out

    def read_exact(self, n):
        parts = []
        while n > 0:
            b = self.read(min(n, 4096))
            if not b:
                raise RemoteError("reply cut short")
            parts.append(b)
            n -= len(b)
        return b"".join(parts)

    def read_all(self, cap):
        parts, size = [], 0
        while True:
            b = self.read(2048)
            if not b:
                break
            size += len(b)
            if size > cap:
                raise RemoteError("reply over %d bytes" % cap)
            parts.append(b)
        if self.length is not None and size < self.length:
            raise RemoteError("reply cut short")
        return b"".join(parts)

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def _open(path, ca):
    import socket
    import ssl
    import sys

    mp = sys.implementation.name == "micropython"
    ai = socket.getaddrinfo(HOST, 443, 0, socket.SOCK_STREAM)[0]
    s = socket.socket(ai[0], ai[1], ai[2])
    try:
        s.settimeout(TIMEOUT_S)
        s.connect(ai[-1])
        if mp:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.verify_mode = ssl.CERT_REQUIRED
            ctx.load_verify_locations(cadata=ca)
        else:  # CPython (the Mac): the same pinned root, nothing else trusted
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.load_verify_locations(cadata=ca)
        s = ctx.wrap_socket(s, server_hostname=HOST)
        req = ("GET %s HTTP/1.0\r\nHost: %s\r\nUser-Agent: calendar-badge/1.0\r\n"
               "Connection: close\r\n\r\n" % (path, HOST)).encode()
        if mp:
            s.write(req)
        else:
            s.sendall(req)
        return Response(s, mp).head()
    except BaseException:
        try:
            s.close()
        except Exception:
            pass
        raise


def get(path):
    """GET https://raw.githubusercontent.com<path> -> open Response (status
    read). Tries the pinned roots, the last good one first. Close it."""
    global _good
    cas = _load_cas()
    order = [_good] + [i for i in range(len(cas)) if i != _good]
    err = None
    for i in order:
        try:
            r = _open(path, cas[i])
            _good = i
            return r
        except Exception as e:
            if not _is_cert_error(e):
                raise RemoteError("%s: %r" % (HOST, e))
            err = e
    raise RemoteError("TLS: %s's certificate didn't verify with any pinned root (%r)" % (HOST, err))


def get_bytes(path, cap):
    r = get(path)
    try:
        return r.status, (r.read_all(cap) if r.status == 200 else b"")
    finally:
        r.close()


# ---------------------------------------------------------------- the wake


def file_path(branch=None):
    return "/%s/%s/%s" % (REPO, branch or BRANCH, FILE)


def build_path(ref, name):
    return "/%s/%s/builds/%s/%s" % (REPO, BUILDS, ref, name)


def _ticks():
    try:
        import time

        return time.ticks_ms()
    except AttributeError:
        import time

        return int(time.monotonic() * 1000)


def check(dev=None, getter=None):
    """The wake's fetch of the remote file. Never raises.

    -> {"did": "same" | "changed" | "missing" | "http_N" | "bad_json" |
        "ignored" | "failed" | "off", "ms", "ov": the overrides in force}"""
    from cal import log

    t0 = _ticks()
    dev = dev or {}
    res = {"did": "-", "ms": 0, "ov": None}
    try:
        if dev.get("remote_off"):
            res["did"] = "off"
        else:
            status, body = (getter or get_bytes)(file_path(dev.get("remote_branch")), MAX_FILE)
            if status == 404:
                res["did"] = "missing"
                log.warn("remote", "no remote file: nothing changes", path=FILE)
            elif status != 200:
                res["did"] = "http_%d" % status
                log.warn("remote", "fetch failed: nothing changes", status=status)
            else:
                try:
                    doc = json.loads(body)
                except ValueError:
                    doc = None
                    res["did"] = "bad_json"
                    log.warn("remote", "not valid JSON: nothing changes")
                if res["did"] == "-":
                    ov, notes = parse_doc(doc)
                    for n in notes:
                        log.warn("remote", n)
                    if ov is None:
                        res["did"] = "ignored"
                    else:
                        old = load_cache()
                        ch = changes(old, ov)
                        for k, a, b in ch:
                            log.info("remote", "change", key=k, was=a, now=b)
                        if ch or not _read_json(CACHE_PATH):
                            _write_json(CACHE_PATH, {"v": 1, "ov": ov})
                        res["did"] = "changed" if ch else "same"
    except Exception as e:  # network, TLS, memory: never the wake's problem
        res["did"] = "failed"
        try:
            log.warn("remote", "fetch failed: nothing changes", err=repr(e)[:120])
        except Exception:
            pass
    res["ov"] = load_cache()
    res["ms"] = _ticks() - t0
    return res


def refresh_due(ov=None):
    """A refresh value the badge hasn't acted on yet: force one full refresh."""
    ov = load_cache() if ov is None else ov
    r = ov.get("refresh")
    return r is not None and r != load_state().get("refresh_seen")


def mark_refreshed(ov=None):
    from cal import log

    ov = load_cache() if ov is None else ov
    st = load_state()
    if ov.get("refresh") is not None and st.get("refresh_seen") != ov["refresh"]:
        st["refresh_seen"] = ov["refresh"]
        save_state(st)
        log.info("remote", "forced full refresh done", refresh=ov["refresh"])


def report_last():
    """Log fwguard's last result once (installed, ok, rolled back)."""
    from cal import log
    import fwguard

    last = fwguard.read_json(fwguard.LAST)
    if not isinstance(last, dict):
        return None
    key = "%s:%s" % (last.get("result"), last.get("ref"))
    st = load_state()
    if st.get("reported") != key:
        lvl = log.warn if last.get("result") == "rolled_back" else log.info
        lvl("firmware", last.get("result") or "?", ref=last.get("ref"),
            was=(last.get("from") or {}).get("ref"), tries=last.get("tries"))
        st["reported"] = key
        save_state(st)
    return last


def firmware_step(ov, now, button=False, bat=None, feed=None, carry=None, getter=None):
    """Decide, and stage a build if one is wanted. -> (staged ref or None, why).
    Staged: the caller resets, and fwguard swaps it in on the way up."""
    from cal import log
    import fwguard

    last = report_last()
    inst = installed()
    st = load_state()
    ref, why = update_wanted(ov, inst, last, st, now, button, bat, fwguard.pending())
    if ref is None:
        if why not in ("no firmware line", "current"):
            log.info("firmware", "not installing", want=(ov or {}).get("firmware"), why=why)
        return None, why
    log.info("firmware", "installing", ref=ref, was=(inst or {}).get("ref"))
    try:
        stage(ref, inst, feed=feed, carry=carry, getter=getter)
    except Exception as e:
        st = load_state()
        st["fw_fail"] = {"ref": ref, "at": now, "why": repr(e)[:120]}
        save_state(st)
        log.warn("firmware", "not installed: the running version stays", ref=ref, err=repr(e)[:160])
        try:
            fwguard.rmtree(fwguard.NEW)
        except Exception:
            pass
        return None, "failed"
    st = load_state()
    st.pop("fw_fail", None)
    save_state(st)
    return ref, "staged"


def _free_bytes():
    try:
        s = os.statvfs("/")
        return s[0] * s[4]
    except Exception:
        return None


def stage(ref, inst, feed=None, carry=None, getter=None, opener=None):
    """Download the build for `ref` into /upd/new/, check every file, then
    write fwguard's journal ("staged"). Raises FwError/RemoteError; on any
    failure nothing live has changed."""
    import hashlib
    import binascii
    import fwguard
    from cal import log

    feed = feed or (lambda: None)
    if fwguard.pending():
        raise FwError("an update is already pending")
    for d in (fwguard.NEW, fwguard.PREV, fwguard.BAD):  # PREV: the version before this one
        fwguard.rmtree(d)
    status, body = (getter or get_bytes)(build_path(ref, "manifest.json"), MAX_MANIFEST)
    if status == 404:
        raise FwError("no build for %r (did the badge-build workflow finish?)" % ref)
    if status != 200:
        raise FwError("manifest: HTTP %d" % status)
    try:
        man = json.loads(body)
    except ValueError:
        raise FwError("manifest: not JSON")
    files, units, total = check_manifest(man, ref)
    free = _free_bytes()
    if free is not None and free < total + FREE_MARGIN:
        raise FwError("not enough flash: %d bytes free, the build needs %d" % (free, total + FREE_MARGIN))
    feed()
    r = (opener or get)(build_path(ref, "bundle.bin"))
    try:
        if r.status != 200:
            raise FwError("bundle: HTTP %d" % r.status)
        if r.length is not None and r.length != total:
            raise FwError("bundle: %d bytes, the manifest says %d" % (r.length, total))
        whole = hashlib.sha256()
        n = 0
        for path, size, want in files:
            dest = fwguard.NEW + path
            fwguard.makedirs(dest[:dest.rfind("/")])
            h = hashlib.sha256()
            left = size
            with open(fwguard.p(dest), "wb") as f:
                while left:
                    b = r.read(min(left, 2048))
                    if not b:
                        raise FwError("bundle cut short in %s" % path)
                    h.update(b)
                    whole.update(b)
                    f.write(b)
                    left -= len(b)
                    n += len(b)
                    if n & 0x7FFF < len(b):
                        feed()
            got = binascii.hexlify(h.digest()).decode()
            if got != want:
                raise FwError("sha256 of %s doesn't match the manifest" % path)
        if r.read(1):
            raise FwError("bundle longer than the manifest says")
        wb = (man.get("bundle") or {}).get("sha256")
        if wb and binascii.hexlify(whole.digest()).decode() != wb:
            raise FwError("the bundle's sha256 doesn't match")
    finally:
        r.close()
    feed()
    boot_src = _read_text(fwguard.NEW + "/boot.py")
    check_boot(boot_src)
    check_compiles("boot.py", boot_src)
    boot_src = None
    check_compiles("main.py", _read_text(fwguard.NEW + "/main.py"))
    ver = fwguard.read_json(fwguard.NEW + VERSION_PATH)
    if not isinstance(ver, dict) or ver.get("ref") != ref:
        raise FwError("the build's version.json isn't for %r" % ref)
    feed()
    fwguard.write_json(fwguard.STATE, {
        "v": 1, "phase": "staged", "ref": ref, "commit": man.get("commit"), "units": units,
        "from": {"ref": (inst or {}).get("ref"), "commit": (inst or {}).get("commit")},
        "carry": carry})
    log.info("firmware", "staged: restarting to swap it in", ref=ref, files=len(files), bytes=total,
             units=",".join(units))
    return units


def _read_text(path):
    import fwguard

    with open(fwguard.p(path)) as f:
        return f.read()
