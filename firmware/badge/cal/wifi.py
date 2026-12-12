"""Wi-Fi (C-5), W1. Replaces P0's stub with the same signatures:

    join(timeout_s=20) -> (ok, reason)     reason in contracts.WIFI_REASONS
    scan() -> [(ssid, rssi, authmode, channel)]   strongest first
    off()
    last_reason() -> reason of the last join()

Saved networks live in /data/secrets.json (C-3) as "wifi": [{"ssid", "psk"}],
newest first; the captive portal (cal/portal) adds to the front with
save_network() only after a join got an IP. /data/dev_wifi.json (git-ignored,
{"ssid": ..., "psk": ...} or {"wifi": [...]}) is still tried after them, so
the other tracks can test on the board without running the portal.

Reasons: ok, wrong_password, not_found, timeout (nothing decisive in time),
no_ip (associated with the router but DHCP never answered), no_saved_network.

The join loop is a small state machine (Attempt) polled by the blocking
join() and by the portal's asyncio join_async(), so both read WLAN.status()
the same way.
"""

import time

from cal import contracts as C
from cal import log

MAX_SAVED = 5  # networks kept in secrets.json

_last = None

try:
    from time import ticks_ms as _ticks_ms

    def _now():
        return _ticks_ms() / 1000
except ImportError:  # CPython
    _now = time.time

# WLAN.status() on the esp32 port: STAT_* while connecting or connected, or the
# ESP-IDF disconnect reason (wifi_err_reason_t) after a failure.
STAT_IDLE = 1000
STAT_CONNECTING = 1001
STAT_GOT_IP = 1010
_WRONG_PASSWORD = (2, 15, 202, 204)  # AUTH_EXPIRE, 4WAY_HANDSHAKE_TIMEOUT, AUTH_FAIL, HANDSHAKE_TIMEOUT
_NOT_FOUND = (201,)  # NO_AP_FOUND


def reason_for_status(status):
    """A WLAN.status() value -> a C-5 reason, or None while still connecting."""
    if status == STAT_GOT_IP:
        return "ok"
    if status in _WRONG_PASSWORD:
        return "wrong_password"
    if status in _NOT_FOUND:
        return "not_found"
    return None


# ---------------------------------------------------------------- saved networks


def _dev_networks(path):
    from cal import config

    doc = config._read_json(path)
    nets = []
    if isinstance(doc, dict):
        if isinstance(doc.get("wifi"), list):
            nets = [(n.get("ssid"), n.get("psk", "")) for n in doc["wifi"] if isinstance(n, dict)]
        elif doc.get("ssid"):
            nets = [(doc["ssid"], doc.get("psk", ""))]
    return nets


def saved_networks(dev_path=C.DEV_WIFI_PATH, secrets_path=C.SECRETS_PATH):
    """[(ssid, psk)] to try: secrets.json (newest first), then the dev file."""
    from cal import config

    sec = config.load_secrets(secrets_path)
    nets = [(n["ssid"], n.get("psk", "")) for n in sec.get("wifi", [])]
    nets += _dev_networks(dev_path)
    out, seen = [], set()
    for ssid, psk in nets:
        if not ssid or not isinstance(ssid, str) or ssid in seen:
            continue
        seen.add(ssid)
        psk = psk if isinstance(psk, str) else ""
        log.add_secret(psk)
        out.append((ssid, psk))
    return out


def save_network(ssid, psk, secrets_path=C.SECRETS_PATH):
    """Put a network that just worked at the front of secrets.json (C-3),
    replacing an older entry with the same SSID, keeping MAX_SAVED."""
    from cal import config

    log.add_secret(psk)
    sec = config.load_secrets(secrets_path)
    rest = [n for n in sec.get("wifi", []) if n.get("ssid") != ssid]
    sec["wifi"] = ([{"ssid": ssid, "psk": psk}] + rest)[:MAX_SAVED]
    config.save_secrets(sec, secrets_path)
    return sec


# ---------------------------------------------------------------- the radio


def _wlan():
    import network

    w = network.WLAN(network.STA_IF)
    w.active(True)
    return w


def _associated(w):
    """True if the station is associated with an AP (it has an RSSI), IP or not."""
    try:
        w.status("rssi")
        return True
    except Exception:
        return False


class Attempt:
    """One connect() to one network. poll() returns a reason when it's decided,
    else None. WLAN.status() keeps the previous attempt's failure for a moment
    after connect(), so a failure only counts once STAT_CONNECTING was seen (or
    3 s passed), and only if it lasts 1.5 s (the driver retries by itself)."""

    def __init__(self, w, ssid, psk, timeout_s=C.JOIN_TIMEOUT_S, clock=None):
        self.w = w
        self.clock = clock or _now
        self.timeout_s = timeout_s
        try:
            w.disconnect()
        except Exception:
            pass
        w.connect(ssid, psk)
        self.start = self.clock()
        self.failing_since = None
        self.reason = None
        self.fresh = False

    def poll(self):
        w, now = self.w, self.clock()
        st = w.status()
        if st == STAT_CONNECTING:
            self.fresh = True
        r = reason_for_status(st)
        if r == "ok" or w.isconnected():
            return "ok"
        if r and (self.fresh or now - self.start >= 3):
            self.reason = r
            if self.failing_since is None:
                self.failing_since = now
            elif now - self.failing_since >= 1.5:
                return r
        else:
            self.failing_since = None
        if now - self.start >= self.timeout_s:
            if self.reason:
                return self.reason
            return "no_ip" if _associated(w) else "timeout"
        return None


def _join_one(w, ssid, psk, timeout_s, sleep=time.sleep, clock=None):
    a = Attempt(w, ssid, psk, timeout_s, clock)
    while True:
        r = a.poll()
        if r:
            return r
        sleep(0.1)


async def join_async(ssid, psk, timeout_s=C.JOIN_TIMEOUT_S, wlan=None, clock=None):
    """Join one network without blocking the event loop (the portal's AP_STA
    join). Returns a C-5 reason; on failure the station is disconnected."""
    import asyncio

    w = wlan or _wlan()
    log.add_secret(psk)
    a = Attempt(w, ssid, psk, timeout_s, clock)
    while True:
        r = a.poll()
        if r:
            break
        await asyncio.sleep(0.1)
    if r != "ok":
        try:
            w.disconnect()
        except Exception:
            pass
    return r


def join(timeout_s=C.JOIN_TIMEOUT_S, wlan=None):
    """Join the first saved network that works. Returns (ok, reason)."""
    global _last
    nets = saved_networks()
    if not nets:
        _last = "no_saved_network"
        log.warn("wifi", "nothing to join", reason=_last)
        return False, _last
    w = wlan or _wlan()
    if w.isconnected():
        _last = "ok"
        return True, "ok"
    t0 = _now()
    reason = "timeout"
    for ssid, psk in nets[:MAX_SAVED + 1]:
        reason = _join_one(w, ssid, psk, timeout_s)
        log.info("wifi", "join", ssid=ssid, reason=reason, s=round(_now() - t0, 1))
        if reason == "ok":
            try:
                log.info("wifi", "ip", ip=w.ifconfig()[0])
            except Exception:
                pass
            break
    if reason != "ok":
        try:
            w.disconnect()
        except Exception:
            pass
    _last = reason
    return reason == "ok", reason


def scan(wlan=None):
    """Visible networks, strongest first: [(ssid, rssi, authmode, channel)].
    Hidden networks come back with ssid ""."""
    w = wlan or _wlan()
    out = []
    for entry in w.scan():
        ssid, channel, rssi, authmode = entry[0], entry[2], entry[3], entry[4]
        try:
            ssid = ssid.decode()
        except Exception:
            ssid = str(ssid)
        out.append((ssid, rssi, authmode, channel))
    out.sort(key=lambda n: -n[1])
    return out


def off():
    """Disconnect and power the radio down, station and access point (before
    sleep, and before ADC2 reads)."""
    try:
        import network

        w = network.WLAN(network.STA_IF)
        try:
            w.disconnect()
        except Exception:
            pass
        w.active(False)
        network.WLAN(network.AP_IF).active(False)
    except Exception as e:
        log.warn("wifi", "off failed", err=repr(e))


def last_reason():
    return _last
