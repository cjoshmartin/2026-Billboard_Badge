"""The Wi-Fi setup portal (plan section 3, C-5):

    from cal import portal
    portal.run(timeout_s=600, notice=None) -> "joined" | "timeout"

1. Scan (STA), then a WPA2 access point "Calendar-XXX" on the strongest
   network's channel, with the 8-digit password from secrets.json (ap.py).
2. Captive DNS (dns.py) and the setup page on port 80 (http.py, pages.py).
3. The setup screen with the Wi-Fi QR on the panel (screen.py).
4. POST /connect joins the home network in AP_STA mode (20 s). Wi-Fi and the
   time zone are saved only once it has an IP. Nothing is saved on failure,
   so in the automatic fallback (notice=...) the old networks stay.
5. "joined" after POST /done, or 60 s after it connected; the AP goes off and
   the station stays connected for the rest of the wake. Once connected, the
   phones' captive probes get their "online" answers (X1, D-44): Apple's
   Success page turns the iPhone sheet's Cancel into Done.
X1: the page also has a City field and a °F / °C choice (cal/weather.py),
saved with the Wi-Fi after the join.
   "timeout" after timeout_s with nobody setting it up (a request in the last
   minute, or a join in progress, holds it open).
"""

import gc
import time

from cal import contracts as C
from cal import log

DONE_AFTER_S = 60  # connected, no /done: close anyway
ACTIVE_GRACE_S = 60  # a request this recently keeps the portal open past timeout_s
JOIN_DELAY_S = 1.0  # let the phone load the "connecting" page before the radio moves
MAX_PSK = 63

try:
    from time import ticks_ms as _ticks_ms

    def _now():
        return _ticks_ms() / 1000
except ImportError:  # CPython
    _now = time.time


def _tz_posix_fn():
    """S1's tz.posix_for(name) if S1 has landed, else None."""
    try:
        from cal import tz

        return tz.posix_for
    except (ImportError, AttributeError):
        return None


def valid_tz_name(name):
    if not name or len(name) > 64:
        return False
    for ch in name:
        if not (ch.isalpha() and ord(ch) < 128 or ch.isdigit() or ch in "/_+-"):
            return False
    return True


def check_psk(psk):
    """A WPA2 passphrase is 8 to 63 characters, or 64 hex digits."""
    if 8 <= len(psk) <= MAX_PSK:
        return True
    if len(psk) == 64:
        try:
            int(psk, 16)
            return True
        except ValueError:
            return False
    return False


class Session:
    """The portal's state, shared by the HTTP routes and run()."""

    def __init__(self, ip, networks, notice=None, scan_fn=None, join_fn=None, save_fn=None,
                 tz_fn=None, clock=None, join_delay=JOIN_DELAY_S, prefs=None, wx_save_fn=None):
        from cal import wifi

        self.ip = ip
        self.networks = networks
        self.notice = notice
        self.scan_fn = scan_fn
        self.join_fn = join_fn or wifi.join_async
        self.save_fn = save_fn or save
        self.tz_fn = tz_fn
        self.clock = clock or _now
        self.join_delay = join_delay
        self.state = "idle"  # idle, connecting, connected, failed, done
        self.ssid = None
        self.reason = None
        self.message = None
        self.hidden = False
        self.tz = None
        self.connected_at = None
        self.last_activity = None
        self.task = None
        self.attempts = 0
        self.heap_min = None
        self.internal_min = None
        # X1: the weather fields. prefs: weather.setup_prefs() (what the page
        # shows); wx: what the phone sent (city, unit); wx_saved: save_setup()'s result
        self.prefs = prefs or {"city": "", "unit": "F", "hint": "Leave blank to find it automatically.",
                               "bad": False}
        self.wx_save_fn = wx_save_fn
        self.wx = (None, None)
        self.wx_saved = None
        self.probes_ok = 0  # captive probes answered "online" after connecting

    def touch(self):
        self.last_activity = self.clock()
        self.sample_heap()

    def sample_heap(self):
        try:
            free = gc.mem_free()
        except AttributeError:  # CPython
            return
        if self.heap_min is None or free < self.heap_min:
            self.heap_min = free
        try:
            import esp32

            internal = sum(h[1] for h in esp32.idf_heap_info(esp32.HEAP_DATA) if h[0] < 1024 * 1024)
            if self.internal_min is None or internal < self.internal_min:
                self.internal_min = internal
        except Exception:
            pass

    def status(self):
        return {"state": self.state, "ssid": self.ssid, "reason": self.reason,
                "message": self.message}

    async def rescan(self):
        if self.scan_fn:
            from cal.portal import netlist

            try:
                self.networks = netlist.build(self.scan_fn())
            except Exception as e:
                log.warn("portal", "rescan failed", err=repr(e))

    def _fail(self, ssid, reason, hidden, msg=None):
        from cal.portal import pages

        self.state, self.ssid, self.reason, self.hidden = "failed", ssid, reason, hidden
        self.message = msg or pages.message(reason)
        log.info("portal", "refused", ssid=ssid, reason=reason)
        return 400, self.status()

    def connect(self, ssid, psk, tz, hidden=False, city=None, unit=None):
        """Validate and start a join in the background. -> (http code, status doc).
        city/unit (X1): None when the form didn't send them (left as saved)."""
        from cal.portal import netlist

        if self.state in ("connecting", "connected", "done"):
            return 409, self.status()
        self.tz = tz or self.tz
        if city is not None:
            city = " ".join(city.split())[:64]
        self.wx = (city, unit if unit in C.TEMP_UNITS else None)
        net = netlist.find(self.networks, ssid)
        hidden = hidden or net is None
        if not ssid or not ssid.strip() or len(ssid.encode()) > 32:
            return self._fail(ssid, "bad_ssid", hidden)
        if net and net["refuse"]:
            return self._fail(ssid, net["refuse"], hidden)
        if psk:
            log.add_secret(psk)
            if not check_psk(psk):
                return self._fail(ssid, "bad_password", hidden)
        elif net and net["lock"]:
            return self._fail(ssid, "need_password", hidden)
        posix = None
        if tz:
            if not valid_tz_name(tz):
                return self._fail(ssid, "bad_tz", hidden)
            if self.tz_fn:
                try:
                    posix = self.tz_fn(tz)
                except Exception:
                    posix = None
                if not posix:
                    return self._fail(ssid, "bad_tz", hidden)
        self.state, self.ssid, self.hidden = "connecting", ssid, hidden
        self.reason = self.message = None
        self.attempts += 1
        import asyncio

        self.task = asyncio.create_task(self._join(ssid, psk, tz, posix))
        log.info("portal", "connect", ssid=ssid, hidden=hidden, tz=tz or "-")
        return 200, self.status()

    async def _join(self, ssid, psk, tz, posix):
        import asyncio

        await asyncio.sleep(self.join_delay)
        t0 = self.clock()
        try:
            reason = await self.join_fn(ssid, psk, C.JOIN_TIMEOUT_S)
        except Exception as e:
            log.warn("portal", "join error", err=repr(e))
            reason = "timeout"
        self.sample_heap()
        log.info("portal", "join", ssid=ssid, reason=reason, s=round(self.clock() - t0, 1))
        if reason != "ok":
            from cal.portal import pages

            self.state, self.reason, self.message = "failed", reason, pages.message(reason)
            return
        try:
            self.save_fn(ssid, psk, tz, posix)
        except Exception as e:  # joined, but couldn't save: say so rather than claim success
            log.exception("portal", e)
            self.state, self.reason, self.message = "failed", "save_failed", "Couldn't save the settings."
            return
        if self.wx_save_fn:  # X1: the weather fields; a problem here never undoes the Wi-Fi
            try:
                self.wx_saved = self.wx_save_fn(*self.wx)
            except Exception as e:
                log.exception("portal", e)
        self.state, self.reason = "connected", "ok"
        self.connected_at = self.clock()

    def done(self):
        # T1: a TickTick token pasted with Wi-Fi already saved can close it too (tt.py)
        if self.state != "connected" and not (getattr(self, "token_done", False) and self.state != "connecting"):
            return False
        self.state = "done"
        return True

    def finished(self, started, timeout_s):
        """None while the portal should stay up, else "joined" or "timeout"."""
        now = self.clock()
        if self.state == "done":
            return "joined"
        if self.state == "connected":
            return "joined" if now - self.connected_at >= DONE_AFTER_S else None
        if self.state == "connecting" or now - started < timeout_s:
            return None
        if self.last_activity is not None and now - self.last_activity < ACTIVE_GRACE_S:
            return None
        return "timeout"


def save(ssid, psk, tz, posix):
    """After a join got an IP: the network to the front of secrets.json, the
    time zone into config.json. Without S1's tz module, tz_posix is left as it
    was (C-2 needs a rule there); I1 recomputes it from tz_name."""
    from cal import config, wifi

    wifi.save_network(ssid, psk)
    if tz:
        cfg = config.load_config()
        cfg["tz_name"] = tz
        if posix:
            cfg["tz_posix"] = posix
        config.save_config(cfg)
    log.info("portal", "saved", ssid=ssid, tz=tz or "-", tz_posix=bool(posix))


async def _run(timeout_s, notice, draw):
    import asyncio

    from cal import config, wifi
    from cal.portal import ap, dns, http, netlist, screen

    t0 = _now()
    gc.collect()
    log.info("portal", "start", timeout_s=timeout_s, notice=bool(notice), free=gc.mem_free())
    sta = wifi._wlan()
    try:
        sta.disconnect()
    except Exception:
        pass
    try:
        scan = wifi.scan(sta)
    except Exception as e:
        log.warn("portal", "scan failed", err=repr(e))
        scan = []
    password = config.ensure_ap_password()
    log.add_secret(password)
    import network

    ap_if = network.WLAN(network.AP_IF)
    ap_if.active(True)
    ssid = ap.ssid_for_mac(ap_if.config("mac"))
    channel = ap.pick_channel(scan, [s for s, _ in wifi.saved_networks()])
    ap_if, ip = ap.start(ssid, password, channel)
    log.info("portal", "ap up", ssid=ssid, channel=channel, ip=ip, networks=len(scan),
             s=round(_now() - t0, 1))

    from cal import weather

    sess = Session(ip, netlist.build(scan), notice=notice, scan_fn=lambda: wifi.scan(sta),
                   tz_fn=_tz_posix_fn(), prefs=weather.setup_prefs(config.load_config(), weather.load_loc()),
                   wx_save_fn=weather.save_setup)
    sess.sample_heap()
    server = http.Server(sess)
    dns_srv = dns.CaptiveDNS(ip)
    dns_task = asyncio.create_task(dns_srv.run())
    await server.start(ip, 80)

    refresh_task = None
    if draw:
        try:
            how = screen.draw(ssid, password, notice)
            log.info("portal", "screen", drawer=how)
            refresh_task = asyncio.create_task(screen.refresh())
        except Exception as e:
            log.exception("portal", e)

    result = None
    last_sample = 0
    try:
        while result is None:
            await asyncio.sleep(0.25)
            now = _now()
            if now - last_sample >= 1:
                sess.sample_heap()
                last_sample = now
            result = sess.finished(t0, timeout_s)
        if sess.state == "done":
            await asyncio.sleep(3)  # let the "Done" page reach the phone
    finally:
        server.stop()
        dns_srv.stop()
        try:
            await asyncio.wait_for(dns_task, 1)
        except Exception:
            pass
        ap.stop(ap_if)  # before waiting on the panel: the AP goes off right after /done
        log.info("portal", "ap off", s=round(_now() - t0, 1))
        if refresh_task:
            try:
                await refresh_task  # don't leave the panel mid-refresh
            except Exception as e:
                log.warn("portal", "refresh failed", err=repr(e))
        if result != "joined":
            try:
                sta.disconnect()
            except Exception:
                pass
    log.info("portal", "end", result=result, s=round(_now() - t0, 1), requests=server.requests,
             probes_ok=sess.probes_ok,
             dns=dns_srv.count, attempts=sess.attempts, heap_min=sess.heap_min,
             internal_min=sess.internal_min)
    log.flush()
    return result


def run(timeout_s=C.PORTAL_TIMEOUT_S, notice=None, draw=True):
    """Run the setup portal until it joins or times out (C-5)."""
    import asyncio

    return asyncio.run(_run(timeout_s, notice, draw))
