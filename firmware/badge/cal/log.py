"""One-line logs to the serial port and a small ring file, /data/log.txt.

    from cal import log
    log.info("wifi", "joined", ssid="Home", ms=1834)
    log.error("fetch", "timed out")
    log.flush()  # before deep sleep; main.py also flushes in its finally

A line looks like:
    2026-12-12 17:00:03 +1234ms I wifi: joined ssid=Home ms=1834

The time is UTC from the RTC (2000-01-01 until NTP has run), then milliseconds
since boot. Lines are buffered in RAM and appended to the file on flush(), or
when the buffer passes 1 KB. When the file passes MAX_BYTES it keeps its newest
half. Anything that looks like a secret (secrets.json values, the dev Wi-Fi
password, or a value given to add_secret) is replaced by "***".
"""

import time

try:
    from time import ticks_ms as _ticks_ms
except ImportError:  # CPython (host tests)
    _t0 = time.time()

    def _ticks_ms():
        return int((time.time() - _t0) * 1000)


from cal import contracts as C

MAX_BYTES = 16 * 1024
FLUSH_AT = 1024
MASK = "***"

path = C.LOG_PATH
echo = True  # print to the serial port too
_buf = []
_buf_len = 0
_secrets = []
_secrets_loaded = False


def add_secret(value):
    """Never write this string (a password, a token) to the log."""
    if isinstance(value, str) and len(value) >= 4 and value not in _secrets:
        _secrets.append(value)
        _secrets.sort(key=len, reverse=True)  # longest first, so substrings don't leak


def _load_secrets():
    global _secrets_loaded
    _secrets_loaded = True
    try:
        from cal import config

        for s in config.secret_values(config.load_secrets()):
            add_secret(s)
    except Exception:
        pass


def mask(text):
    if not _secrets_loaded:
        _load_secrets()
    for s in _secrets:
        if s in text:
            text = text.replace(s, MASK)
    return text


def _stamp():
    t = time.gmtime()
    return "%04d-%02d-%02d %02d:%02d:%02d +%dms" % (t[0], t[1], t[2], t[3], t[4], t[5], _ticks_ms())


def format_line(level, tag, msg="", fields=None):
    parts = [_stamp(), level, tag + ":"]
    if msg:
        parts.append(str(msg))
    if fields:
        for k in sorted(fields):
            v = fields[k]
            if isinstance(v, str) and (" " in v or not v):
                v = repr(v)
            parts.append("%s=%s" % (k, v))
    return mask(" ".join(parts).replace("\n", " | "))


def _emit(level, tag, msg, fields):
    global _buf_len
    line = format_line(level, tag, msg, fields)
    if echo:
        print(line)
    _buf.append(line)
    _buf_len += len(line) + 1
    if _buf_len >= FLUSH_AT:
        flush()
    return line


def info(tag, msg="", **fields):
    return _emit("I", tag, msg, fields)


def warn(tag, msg="", **fields):
    return _emit("W", tag, msg, fields)


def error(tag, msg="", **fields):
    return _emit("E", tag, msg, fields)


def exception(tag, exc):
    """Log an exception with its traceback squeezed onto one line."""
    try:
        import io
        import sys

        s = io.StringIO()
        if hasattr(sys, "print_exception"):
            sys.print_exception(exc, s)
        else:  # CPython
            import traceback

            traceback.print_exception(type(exc), exc, exc.__traceback__, file=s)
        text = s.getvalue().strip()
    except Exception:
        text = repr(exc)
    return _emit("E", tag, text, None)


def flush():
    """Append the buffered lines to the ring file. Never raises."""
    global _buf, _buf_len
    if not _buf:
        return
    data = "\n".join(_buf) + "\n"
    _buf = []
    _buf_len = 0
    try:
        size = 0
        try:
            import os

            size = os.stat(path)[6]
        except OSError:
            pass
        if size + len(data) > MAX_BYTES:
            _trim(data)
        else:
            with open(path, "a") as f:
                f.write(data)
    except Exception as e:  # a full or read-only filesystem must not stop the wake
        if echo:
            print("log: can't write %s: %r" % (path, e))


def _trim(data):
    """Keep the newest half of the file plus the new lines, whole lines only."""
    try:
        with open(path) as f:
            old = f.read()
    except OSError:
        old = ""
    keep = old[-(MAX_BYTES // 2):]
    nl = keep.find("\n")
    if nl >= 0 and len(old) > len(keep):
        keep = keep[nl + 1:]
    text = keep + data
    if len(text) > MAX_BYTES:
        text = text[-MAX_BYTES:]
        text = text[text.find("\n") + 1:]
    with open(path, "w") as f:
        f.write(text)


def read_lines(n=None):
    """The ring file's lines (oldest first), the newest n if given."""
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except OSError:
        lines = []
    return lines[-n:] if n else lines
