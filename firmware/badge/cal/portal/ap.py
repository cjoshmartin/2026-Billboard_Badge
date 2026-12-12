"""The setup access point (plan 3.1, 3.2, 8): WPA2, "Calendar-XXX", 8 random
digits from secrets.json, one client, on the strongest network's channel.

The channel matters: while the badge joins the home network (AP_STA) the
radio has to move to the home network's channel, which drops the phone for a
moment if the AP was elsewhere. Starting on the most likely channel avoids it.
"""

from cal import log

PREFIX = "Calendar-"
AUTH_WPA2_PSK = 3  # network.AUTH_WPA2_PSK
DEFAULT_CHANNEL = 6


def ssid_for_mac(mac):
    """"Calendar-" + the MAC's last 3 hex digits, upper case (e.g. Calendar-3F2)."""
    return PREFIX + ("%02X%02X" % (mac[-2], mac[-1]))[-3:]


def pick_channel(networks, saved=()):
    """The channel to put the AP on, from scan() tuples (ssid, rssi, authmode,
    channel): the strongest saved network's if one is visible (the automatic
    fallback), else the strongest network's, else DEFAULT_CHANNEL."""
    best = None
    for ssid, rssi, _auth, ch in networks:
        if not 1 <= ch <= 13:
            continue
        key = (ssid in saved, rssi)
        if best is None or key > best[0]:
            best = (key, ch)
    return best[1] if best else DEFAULT_CHANNEL


def start(ssid, password, channel):
    """Bring the AP up; returns (wlan, ip)."""
    import network
    import time

    ap = network.WLAN(network.AP_IF)
    ap.active(True)
    ap.config(ssid=ssid, key=password, security=AUTH_WPA2_PSK, channel=channel)
    try:
        ap.config(max_clients=1)  # D-34
    except Exception as e:
        log.warn("portal", "max_clients not supported", err=repr(e))
    for _ in range(50):
        if ap.active():
            break
        time.sleep_ms(20)
    ip, mask, gw, dns = ap.ifconfig()
    if dns != ip:
        # The DHCP server hands out this DNS server: it must be us, or phones
        # never ask the captive DNS and never see the portal.
        ap.ifconfig((ip, mask, gw, ip))
    return ap, ip


def stop(ap=None):
    try:
        import network

        (ap or network.WLAN(network.AP_IF)).active(False)
    except Exception as e:
        log.warn("portal", "AP off failed", err=repr(e))


def clients(ap):
    try:
        return len(ap.status("stations"))
    except Exception:
        return 0
