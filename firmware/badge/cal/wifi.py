"""Wi-Fi, P0 stub (C-5). W1 replaces this file and keeps these signatures:

    join(timeout_s=20) -> (ok, reason)     reason in contracts.WIFI_REASONS
    scan() -> [(ssid, rssi, authmode, channel)]
    off()
    last_reason() -> reason of the last join()

The stub joins the network in /data/dev_wifi.json (git-ignored, never
committed), so S1 and R2 can reach the internet before W1 lands:

    {"ssid": "MyNetwork", "psk": "the password"}

(or {"wifi": [{"ssid": ..., "psk": ...}, ...]}, tried in order). With no dev
file it falls back to the networks in /data/secrets.json (C-3).
"""

import time

from cal import contracts as C
from cal import log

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


def saved_networks(dev_path=C.DEV_WIFI_PATH, secrets_path=C.SECRETS_PATH):
    """[(ssid, psk)] to try, dev file first."""
    from cal import config

    doc = config._read_json(dev_path)
    nets = []
    if isinstance(doc, dict):
        if "wifi" in doc and isinstance(doc["wifi"], list):
            nets = [(n.get("ssid"), n.get("psk", "")) for n in doc["wifi"] if isinstance(n, dict)]
        elif doc.get("ssid"):
            nets = [(doc["ssid"], doc.get("psk", ""))]
    if not nets:
        sec = config.load_secrets(secrets_path)
        nets = [(n["ssid"], n.get("psk", "")) for n in sec.get("wifi", [])]
    for _, psk in nets:
        log.add_secret(psk)
    return [(s, p) for s, p in nets if s]


def _wlan():
    import network

    w = network.WLAN(network.STA_IF)
    w.active(True)
    return w


def _join_one(w, ssid, psk, timeout_s, sleep=time.sleep, clock=None):
    clock = clock or _now
    try:
        w.disconnect()
    except Exception:
        pass
    w.connect(ssid, psk)
    start = clock()
    failing_since = None
    reason = None
    fresh = False  # status() still shows the last attempt's failure until this one starts
    while clock() - start < timeout_s:
        st = w.status()
        if st == STAT_CONNECTING:
            fresh = True
        r = reason_for_status(st)
        if r == "ok" or w.isconnected():
            return "ok"
        if r and (fresh or clock() - start >= 3):
            # The driver retries by itself; a failure that lasts 1.5 s is real.
            reason = r
            if failing_since is None:
                failing_since = clock()
            elif clock() - failing_since >= 1.5:
                return r
        else:
            failing_since = None
        sleep(0.1)
    return reason or "timeout"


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
    for ssid, psk in nets:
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
    """Visible networks, strongest first: [(ssid, rssi, authmode, channel)]."""
    w = wlan or _wlan()
    out = []
    for entry in w.scan():
        ssid, _bssid, channel, rssi, authmode = entry[0], entry[1], entry[2], entry[3], entry[4]
        try:
            ssid = ssid.decode()
        except Exception:
            ssid = str(ssid)
        out.append((ssid, rssi, authmode, channel))
    out.sort(key=lambda n: -n[1])
    return out


def off():
    """Disconnect and power the radio down (before sleep, and before ADC2 reads)."""
    try:
        import network

        w = network.WLAN(network.STA_IF)
        try:
            w.disconnect()
        except Exception:
            pass
        w.active(False)
    except Exception as e:
        log.warn("wifi", "off failed", err=repr(e))


def last_reason():
    return _last
