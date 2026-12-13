"""Captive DNS: every name resolves to the badge, so a phone that joins the
setup network asks the badge for its captive-portal probe and opens the setup
page by itself (plan 3.2).

Built from Photo Upload's CaptiveDNS (user_apps/photo_upload/photo_upload.py,
by Travis Foss; `git show 1eec4e6:user_apps/photo_upload/photo_upload.py`).
Changes: the reply builder is a plain function (host-tested), malformed
queries are dropped, the socket is bound to the AP's address only, and the
loop is cancellable.
"""

import asyncio


def reply(query, ip):
    """The answer to one DNS query (bytes), or None to drop it.

    A (type 1) questions get `ip` (4 bytes) with a 60 s TTL; any other type
    (AAAA, HTTPS ...) gets NOERROR with no answer, so the phone falls back to
    IPv4. Responses (QR bit set) and queries without exactly one question are
    dropped."""
    if len(query) < 17 or query[2] & 0x80:
        return None
    if query[4] != 0 or query[5] != 1:  # QDCOUNT must be 1
        return None
    i = 12
    while i < len(query) and query[i]:
        if query[i] & 0xC0:  # no compression in a question
            return None
        i += 1 + query[i]
    end = i + 5  # the zero label, then QTYPE and QCLASS
    if end > len(query):
        return None
    qtype = (query[i + 1] << 8) | query[i + 2]
    answer = qtype == 1
    rd = query[2] & 0x01
    head = (query[:2] + bytes((0x84 | rd, 0x80)) + b"\x00\x01" + (b"\x00\x01" if answer else b"\x00\x00")
            + b"\x00\x00\x00\x00")
    out = head + query[12:end]
    if answer:
        out += b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04" + bytes(ip)
    return out


def ip_bytes(ip):
    return bytes(int(p) for p in ip.split("."))


class CaptiveDNS:
    def __init__(self, ip):
        import socket

        self.ip = ip_bytes(ip)
        self.count = 0
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.setblocking(False)
        self.sock.bind(socket.getaddrinfo(ip, 53)[0][-1])
        self.running = True

    async def run(self):
        try:
            while self.running:
                try:
                    q, addr = self.sock.recvfrom(512)
                except OSError:  # EAGAIN: nothing waiting
                    await asyncio.sleep(0.03)
                    continue
                r = reply(q, self.ip)
                if r:
                    self.count += 1
                    try:
                        self.sock.sendto(r, addr)
                    except OSError:
                        pass
                await asyncio.sleep(0)
        finally:
            self.sock.close()

    def stop(self):
        self.running = False
