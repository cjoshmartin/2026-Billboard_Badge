"""The network list on the setup page (plan 3.2): duplicate SSIDs merged
(strongest wins), hidden ones dropped (they go under "Other network..."),
sorted by signal, at most 15, open/locked marked, 802.1X and WPA3-only
networks marked as refused."""

MAX = 15
# network.AUTH_* on this build (lv_micropython 1.24, ESP-IDF 5): 0 OPEN, 1 WEP,
# 2 WPA_PSK, 3 WPA2_PSK, 4 WPA_WPA2_PSK, 5 WPA2_ENTERPRISE, 6 WPA3_PSK,
# 7 WPA2_WPA3_PSK, 8 WAPI_PSK, 9 OWE, 10 WPA3_ENT_192, 11 WPA3_EXT_PSK,
# 12 WPA3_EXT_PSK_MIXED_MODE
_OPEN = (0, 9)  # OWE ("enhanced open") has no password either
_ENTERPRISE = (5, 10)
_WPA3_ONLY = (6, 11, 12)


def bars(rssi):
    return 4 if rssi >= -55 else 3 if rssi >= -67 else 2 if rssi >= -78 else 1


def refuse_reason(authmode):
    if authmode in _ENTERPRISE:
        return "enterprise"
    if authmode in _WPA3_ONLY:
        return "wpa3"
    return None


def build(scan):
    """scan() tuples (ssid, rssi, authmode, channel) -> list of dicts."""
    best = {}
    for ssid, rssi, auth, ch in scan:
        if not ssid or not ssid.strip("\x00"):
            continue
        if ssid not in best or rssi > best[ssid][1]:
            best[ssid] = (ssid, rssi, auth, ch)
    nets = sorted(best.values(), key=lambda n: -n[1])[:MAX]
    return [{"ssid": s, "rssi": r, "auth": a, "channel": c, "lock": a not in _OPEN, "bars": bars(r),
             "refuse": refuse_reason(a)} for s, r, a, c in nets]


def find(networks, ssid):
    for n in networks:
        if n["ssid"] == ssid:
            return n
    return None
