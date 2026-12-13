# Runs ON THE BADGE (MicroPython 1.24.1), started by `badge_tls.py board`.
# Q-10: fetch api.ticktick.com with a verified certificate; a wrong root must fail.
# Reads the token from /data/tt_spike_token.txt (put there and removed by the host)
# and never prints it. Prints one JSON object per line.

import gc
import json
import socket
import ssl
import time

import esp32

HOST = "api.ticktick.com"
TOKEN_PATH = "/data/tt_spike_token.txt"
CAS = {"usertrust": "/data/tt_usertrust_rsa.der", "r46": "/data/tt_sectigo_r46.der",
       "wrong": "/data/tt_wrong_isrg_x1.der"}


def internal():
    """(free, min_free_ever) summed over internal-RAM regions (< 1 MB each)."""
    free = low = 0
    for total, f, largest, minf in esp32.idf_heap_info(esp32.HEAP_DATA):
        if total < 1024 * 1024:
            free += f
            low += minf
    return free, low


def emit(**kw):
    print(json.dumps(kw))


def read_file(p, mode="rb"):
    with open(p, mode) as f:
        return f.read()


def request(method, path, token, body=None, ca=None, verify=True):
    gc.collect()
    m0, (i0, low0) = gc.mem_free(), internal()
    t0 = time.ticks_ms()
    ai = socket.getaddrinfo(HOST, 443, 0, socket.SOCK_STREAM)[0][-1]
    s = socket.socket()
    s.settimeout(20)
    out = {"method": method, "path": path, "ca": ca, "verify": verify}
    try:
        s.connect(ai)
        t_conn = time.ticks_ms()
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        if verify:
            ctx.verify_mode = ssl.CERT_REQUIRED
            ctx.load_verify_locations(cadata=read_file(CAS[ca]))
        else:
            ctx.verify_mode = ssl.CERT_NONE
        ss = ctx.wrap_socket(s, server_hostname=HOST)
        t_tls = time.ticks_ms()
        i_tls, _ = internal()
        hdr = "%s %s HTTP/1.0\r\nHost: %s\r\nAuthorization: Bearer %s\r\nUser-Agent: badge-calendar-spike\r\nAccept: application/json\r\nConnection: close\r\n" % (method, path, HOST, token)
        if body is not None:
            hdr += "Content-Type: application/json\r\nContent-Length: %d\r\n" % len(body)
        ss.write(hdr.encode() + b"\r\n" + (body or b""))
        first = ss.read(1)
        t_first = time.ticks_ms()
        chunks = [first]
        while True:
            b = ss.read(2048)
            if not b:
                break
            chunks.append(b)
        t_end = time.ticks_ms()
        ss.close()
        raw = b"".join(chunks)
        chunks = None
        head, _, payload = raw.partition(b"\r\n\r\n")
        raw = None
        status = int(head.split(b" ", 2)[1])
        m1 = gc.mem_free()
        n = None
        if status == 200 and payload:
            doc = json.loads(payload)
            n = len(doc) if isinstance(doc, list) else None
            doc = None
        m2 = gc.mem_free()
        i1, low1 = internal()
        out.update(ok=True, status=status, bytes=len(payload), items=n,
                   ms_connect=time.ticks_diff(t_conn, t0), ms_tls=time.ticks_diff(t_tls, t_conn),
                   ms_first_byte=time.ticks_diff(t_first, t0), ms_total=time.ticks_diff(t_end, t0),
                   heap_before=m0, heap_after_read=m1, heap_after_parse=m2,
                   internal_before=i0, internal_after_handshake=i_tls, internal_after=i1,
                   internal_min_ever_before=low0, internal_min_ever_after=low1)
    except Exception as e:
        out.update(ok=False, error="%s: %s" % (type(e).__name__, e), ms=time.ticks_diff(time.ticks_ms(), t0))
        try:
            s.close()
        except Exception:
            pass
    gc.collect()
    emit(**out)
    return out


def main():
    from cal import wifi
    import ntptime  # plain NTP: leaves cal.clock's learned drift state alone
    gc.collect()
    emit(step="start", heap=gc.mem_free(), internal=internal()[0], internal_min_ever=internal()[1])
    t = time.ticks_ms()
    ok, reason = wifi.join()
    emit(step="wifi", ok=ok, reason=reason, ms=time.ticks_diff(time.ticks_ms(), t))
    if not ok:
        return
    t = time.ticks_ms()
    try:
        ntptime.settime()
        ntp_ok = True
    except Exception as e:
        ntp_ok = "%s" % e
    emit(step="ntp", ok=ntp_ok, ms=time.ticks_diff(time.ticks_ms(), t), year=time.localtime()[0])
    token = read_file(TOKEN_PATH, "r").strip()
    request("GET", "/open/v1/project", token, verify=False)               # baseline, no checks
    request("GET", "/open/v1/project", token, ca="usertrust")             # verified, USERTrust root
    request("GET", "/open/v1/project", token, ca="r46")                   # verified, Sectigo R46 root
    request("GET", "/open/v1/project", token, ca="wrong")                 # must FAIL
    request("POST", "/open/v1/task/filter", token, body=b'{"status":[0]}', ca="usertrust")  # the real call
    request("GET", "/open/v1/project", token, ca="usertrust")             # second verified call (warm)
    token = None
    emit(step="end", heap=gc.mem_free(), internal=internal()[0], internal_min_ever=internal()[1])


main()
