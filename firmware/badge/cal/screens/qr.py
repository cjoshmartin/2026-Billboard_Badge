"""A small QR code encoder for the setup screens (R1). Pure, host-tested against segno.

Byte mode only, versions 1 to 10, error correction L/M/Q/H, the mask chosen by
the standard's penalty rules. Enough for `WIFI:T:WPA;S:Calendar-3F2;P:...;;`
and a short http:// address. The firmware's LVGL has no QR widget
(LV_USE_QRCODE 0), so the screens draw the modules themselves.

    m = qr.encode("WIFI:T:WPA;S:Calendar-3F2;P:48213907;;")   # list of rows of 0/1
"""

# (data codewords per block structure) for versions 1-10:
# ECC codewords per block, and (blocks in group 1, data codewords each, blocks in group 2, ...)
_EC = {
    "L": ((7, 1, 19, 0, 0), (10, 1, 34, 0, 0), (15, 1, 55, 0, 0), (20, 1, 80, 0, 0), (26, 1, 108, 0, 0),
          (18, 2, 68, 0, 0), (20, 2, 78, 0, 0), (24, 2, 97, 0, 0), (30, 2, 116, 0, 0), (18, 2, 68, 2, 69)),
    "M": ((10, 1, 16, 0, 0), (16, 1, 28, 0, 0), (26, 1, 44, 0, 0), (18, 2, 32, 0, 0), (24, 2, 43, 0, 0),
          (16, 4, 27, 0, 0), (18, 4, 31, 0, 0), (22, 2, 38, 2, 39), (22, 3, 36, 2, 37), (26, 4, 43, 1, 44)),
    "Q": ((13, 1, 13, 0, 0), (22, 1, 22, 0, 0), (18, 2, 17, 0, 0), (26, 2, 24, 0, 0), (18, 2, 15, 2, 16),
          (24, 4, 19, 0, 0), (18, 2, 14, 4, 15), (22, 4, 18, 2, 19), (20, 4, 16, 4, 17), (24, 6, 19, 2, 20)),
    "H": ((17, 1, 9, 0, 0), (28, 1, 16, 0, 0), (22, 2, 13, 0, 0), (16, 4, 9, 0, 0), (22, 2, 11, 2, 12),
          (28, 4, 15, 0, 0), (26, 4, 13, 1, 14), (26, 4, 14, 2, 15), (24, 4, 12, 4, 13), (28, 6, 15, 2, 16)),
}
_EC_BITS = {"L": 1, "M": 0, "Q": 3, "H": 2}
_ALIGN = ((), (6, 18), (6, 22), (6, 26), (6, 30), (6, 34), (6, 22, 38), (6, 24, 42), (6, 26, 46), (6, 28, 50))
MAX_VERSION = 10

# GF(256) with the QR polynomial 0x11D
_EXP = bytearray(512)
_LOG = bytearray(256)
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]
del _x, _i


def _mul(a, b):
    if a == 0 or b == 0:
        return 0
    return _EXP[_LOG[a] + _LOG[b]]


def _rs_generator(n):
    g = [1]
    for i in range(n):
        ng = [0] * (len(g) + 1)
        for j, c in enumerate(g):
            ng[j] ^= c
            ng[j + 1] ^= _mul(c, _EXP[i])
        g = ng
    return g


def _rs_remainder(data, n):
    gen = _rs_generator(n)
    rem = [0] * n
    for b in data:
        f = b ^ rem[0]
        rem = rem[1:] + [0]
        if f:
            for j in range(n):
                rem[j] ^= _mul(gen[j + 1], f)
    return rem


def _capacity(version, ec):
    e = _EC[ec][version - 1]
    return e[1] * e[2] + e[3] * e[4]


def _bch(value, poly, poly_bits, data_bits):
    v = value << (poly_bits - 1)
    for i in range(data_bits + poly_bits - 2, poly_bits - 2, -1):
        if (v >> i) & 1:
            v ^= poly << (i - poly_bits + 1)
    return (value << (poly_bits - 1)) | v


def _format_bits(ec, mask):
    return _bch((_EC_BITS[ec] << 3) | mask, 0x537, 11, 5) ^ 0x5412


def _version_bits(version):
    return _bch(version, 0x1F25, 13, 6)


def pick_version(data, ec="M"):
    """Smallest version 1..10 that holds `data` (bytes) in byte mode, or ValueError."""
    for v in range(1, MAX_VERSION + 1):
        count_bits = 8 if v < 10 else 16
        need = 4 + count_bits + 8 * len(data)
        if need <= 8 * _capacity(v, ec):
            return v
    raise ValueError("too long for a version 1-10 QR code")


def _codewords(data, version, ec):
    cap = _capacity(version, ec)
    bits = []

    def put(val, n):
        for i in range(n - 1, -1, -1):
            bits.append((val >> i) & 1)

    put(4, 4)  # byte mode
    put(len(data), 8 if version < 10 else 16)
    for b in data:
        put(b, 8)
    put(0, min(4, cap * 8 - len(bits)))  # terminator
    while len(bits) % 8:
        bits.append(0)
    out = []
    for i in range(0, len(bits), 8):
        v = 0
        for b in bits[i:i + 8]:
            v = (v << 1) | b
        out.append(v)
    pad = (0xEC, 0x11)
    i = 0
    while len(out) < cap:
        out.append(pad[i & 1])
        i += 1
    # split into blocks, add ECC, interleave
    ecn, n1, d1, n2, d2 = _EC[ec][version - 1]
    blocks = []
    pos = 0
    for n, d in ((n1, d1), (n2, d2)):
        for _ in range(n):
            blk = out[pos:pos + d]
            pos += d
            blocks.append((blk, _rs_remainder(blk, ecn)))
    res = []
    for i in range(max(d1, d2)):
        for blk, _ in blocks:
            if i < len(blk):
                res.append(blk[i])
    for i in range(ecn):
        for _, e in blocks:
            res.append(e[i])
    return res


class _Grid:
    def __init__(self, version):
        self.n = n = 17 + 4 * version
        self.m = [bytearray(n) for _ in range(n)]
        self.f = [bytearray(n) for _ in range(n)]  # function modules

    def set(self, x, y, v):
        self.m[y][x] = v
        self.f[y][x] = 1


def _function_patterns(g, version):
    n = g.n
    for i in range(n):  # timing
        g.set(6, i, (i + 1) & 1)
        g.set(i, 6, (i + 1) & 1)
    for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):  # finders and separators
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < n and 0 <= y < n:
                    d = max(abs(dx), abs(dy))
                    g.set(x, y, 1 if d not in (2, 4) else 0)
    al = _ALIGN[version - 1]
    for i, ax in enumerate(al):
        for j, ay in enumerate(al):
            if (i == 0 and j == 0) or (i == 0 and j == len(al) - 1) or (i == len(al) - 1 and j == 0):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    g.set(ax + dx, ay + dy, 1 if max(abs(dx), abs(dy)) != 1 else 0)
    _draw_format(g, "L", 0)  # reserve; overwritten later
    if version >= 7:
        bits = _version_bits(version)
        for i in range(18):
            b = (bits >> i) & 1
            a, c = n - 11 + i % 3, i // 3
            g.set(a, c, b)
            g.set(c, a, b)


def _draw_format(g, ec, mask):
    bits = _format_bits(ec, mask)
    n = g.n
    for i in range(6):
        g.set(8, i, (bits >> i) & 1)
    g.set(8, 7, (bits >> 6) & 1)
    g.set(8, 8, (bits >> 7) & 1)
    g.set(7, 8, (bits >> 8) & 1)
    for i in range(9, 15):
        g.set(14 - i, 8, (bits >> i) & 1)
    for i in range(8):
        g.set(n - 1 - i, 8, (bits >> i) & 1)
    for i in range(8, 15):
        g.set(8, n - 15 + i, (bits >> i) & 1)
    g.set(8, n - 8, 1)  # dark module


def _place_data(g, codewords):
    n = g.n
    i = 0
    total = len(codewords) * 8
    right = n - 1
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(n):
            for j in range(2):
                x = right - j
                upward = ((right + 1) & 2) == 0
                y = n - 1 - vert if upward else vert
                if not g.f[y][x] and i < total:
                    g.m[y][x] = (codewords[i >> 3] >> (7 - (i & 7))) & 1
                    i += 1
        right -= 2


def _mask_bit(mask, x, y):
    if mask == 0:
        return (x + y) % 2 == 0
    if mask == 1:
        return y % 2 == 0
    if mask == 2:
        return x % 3 == 0
    if mask == 3:
        return (x + y) % 3 == 0
    if mask == 4:
        return (x // 3 + y // 2) % 2 == 0
    if mask == 5:
        return x * y % 2 + x * y % 3 == 0
    if mask == 6:
        return (x * y % 2 + x * y % 3) % 2 == 0
    return ((x + y) % 2 + x * y % 3) % 2 == 0


def _apply_mask(g, mask):
    n = g.n
    for y in range(n):
        row, f = g.m[y], g.f[y]
        for x in range(n):
            if not f[x] and _mask_bit(mask, x, y):
                row[x] ^= 1


_PAT1 = bytes((1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0))
_PAT2 = bytes((0, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1))


def _count(ln, pat):
    n = 0
    i = ln.find(pat)
    while i >= 0:
        n += 1
        i = ln.find(pat, i + 1)
    return n


def _penalty(m):
    """The standard's four mask penalty rules (as python-qrcode and Nayuki score them)."""
    n = len(m)
    score = 0
    rows = [bytes(r) for r in m]
    cols = [bytes(m[y][x] for y in range(n)) for x in range(n)]
    for ln in rows + cols:
        run = 1
        prev = ln[0]
        for i in range(1, n):
            v = ln[i]
            if v == prev:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
                prev = v
        if run >= 5:
            score += run - 2
        score += 40 * (_count(ln, _PAT1) + _count(ln, _PAT2))
    for y in range(n - 1):
        a, b = rows[y], rows[y + 1]
        for x in range(n - 1):
            c = a[x]
            if c == a[x + 1] and c == b[x] and c == b[x + 1]:
                score += 3
    dark = sum(sum(r) for r in rows)
    total = n * n
    k = 0
    while abs(dark * 20 - total * 10) > (k + 1) * total:
        k += 1
    return score + k * 10


def encode(text, ec="M", version=None, mask=None):
    """The QR code for `text` (str or bytes): a list of rows, 1 = dark module.
    No quiet zone (leave 4 modules of white around it)."""
    data = text.encode() if isinstance(text, str) else bytes(text)
    if version is None:
        version = pick_version(data, ec)
    cw = _codewords(data, version, ec)
    best = None
    for msk in (range(8) if mask is None else (mask,)):
        g = _Grid(version)
        _function_patterns(g, version)
        _place_data(g, cw)
        _apply_mask(g, msk)
        _draw_format(g, ec, msk)
        if mask is not None:
            return [list(r) for r in g.m]
        p = _penalty(g.m)
        if best is None or p < best[0]:
            best = (p, g)
    return [list(r) for r in best[1].m]


def wifi_string(ssid, password):
    """`WIFI:T:WPA;S:<ssid>;P:<password>;;` with \\ ; , : " escaped (the de-facto
    ZXing format; plan 3.2 / D-12)."""

    def esc(s):
        out = []
        for ch in s:
            if ch in '\\;,:"':
                out.append("\\")
            out.append(ch)
        return "".join(out)

    return "WIFI:T:WPA;S:%s;P:%s;;" % (esc(ssid), esc(password))
