"""A small QR encoder for the setup screen's Wi-Fi code (D-12).

Byte mode, error correction level L, versions 1 to 6 (up to 134 bytes), which
is plenty for "WIFI:T:WPA;S:Calendar-3F2;P:48213907;;" (38 bytes, version 3).

Ported from Photo Upload (user_apps/photo_upload/photo_upload.py, by Travis
Foss; removed from this fork by P0, see `git show 1eec4e6:user_apps/
photo_upload/photo_upload.py`). Pure Python: runs on the badge and in the host
tests, which decode the result with zxing-cpp.
"""

_VERSIONS = {1: (26, 7, 1), 2: (44, 10, 1), 3: (70, 15, 1),
             4: (100, 20, 1), 5: (134, 26, 1), 6: (172, 18, 2)}  # total, EC per block, blocks
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34]}
_EXP = bytearray(512)
_LOG = bytearray(256)
_v = 1
for _i in range(255):
    _EXP[_i] = _v
    _LOG[_v] = _i
    _v <<= 1
    if _v & 0x100:
        _v ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def wifi_string(ssid, password, security="WPA"):
    """The join code phones read: WIFI:T:WPA;S:<ssid>;P:<pw>;; with \\ ; , : "
    escaped (the de-facto ZXing format)."""

    def esc(s):
        out = ""
        for ch in s:
            if ch in '\\;,:"':
                out += "\\"
            out += ch
        return out

    return "WIFI:T:%s;S:%s;P:%s;;" % (security, esc(ssid), esc(password))


def _gmul(a, b):
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _rs_ec(data, n):
    gen = [1]
    for i in range(n):
        nxt = [0] * (len(gen) + 1)
        for j, g in enumerate(gen):
            nxt[j] ^= g
            nxt[j + 1] ^= _gmul(g, _EXP[i])
        gen = nxt
    rem = [0] * n
    for d in data:
        factor = d ^ rem[0]
        rem = rem[1:] + [0]
        if factor:
            for j in range(n):
                rem[j] ^= _gmul(gen[j + 1], factor)
    return rem


def _codewords(data, ver):
    total, ec_n, blocks = _VERSIONS[ver]
    data_n = total - ec_n * blocks
    bits = []

    def put(val, length):
        for i in range(length - 1, -1, -1):
            bits.append((val >> i) & 1)

    put(0b0100, 4)
    put(len(data), 8)
    for b in data:
        put(b, 8)
    put(0, min(4, data_n * 8 - len(bits)))
    while len(bits) % 8:
        bits.append(0)
    out = []
    for i in range(0, len(bits), 8):
        v = 0
        for b in bits[i:i + 8]:
            v = (v << 1) | b
        out.append(v)
    i = 0
    while len(out) < data_n:
        out.append(0xEC if i % 2 == 0 else 0x11)
        i += 1
    per = data_n // blocks
    dblocks = [out[i * per:(i + 1) * per] for i in range(blocks)]
    eblocks = [_rs_ec(b, ec_n) for b in dblocks]
    res = []
    for i in range(per):
        for b in dblocks:
            res.append(b[i])
    for i in range(ec_n):
        for b in eblocks:
            res.append(b[i])
    return res


def _mask(m, r, c):
    if m == 0:
        return (r + c) % 2 == 0
    if m == 1:
        return r % 2 == 0
    if m == 2:
        return c % 3 == 0
    if m == 3:
        return (r + c) % 3 == 0
    if m == 4:
        return (r // 2 + c // 3) % 2 == 0
    if m == 5:
        return (r * c) % 2 + (r * c) % 3 == 0
    if m == 6:
        return ((r * c) % 2 + (r * c) % 3) % 2 == 0
    return ((r + c) % 2 + (r * c) % 3) % 2 == 0


def _format(mask):
    data = (0b01 << 3) | mask  # EC level L
    v = data << 10
    for i in range(14, 9, -1):
        if v & (1 << i):
            v ^= 0x537 << (i - 10)
    return ((data << 10) | v) ^ 0x5412


def matrix(text):
    """Rows of 0/1 (1 = dark), without the quiet zone."""
    data = text.encode() if isinstance(text, str) else bytes(text)
    ver = None
    for v in range(1, 7):
        total, ec_n, blocks = _VERSIONS[v]
        if len(data) <= total - ec_n * blocks - 2:
            ver = v
            break
    if ver is None:
        raise ValueError("QR text too long")
    size = 17 + 4 * ver
    m = [[0] * size for _ in range(size)]
    fixed = [[False] * size for _ in range(size)]

    def setf(r, c, val):
        m[r][c] = val
        fixed[r][c] = True

    for (r0, c0) in ((0, 0), (0, size - 7), (size - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                rr, cc = r0 + r, c0 + c
                if 0 <= rr < size and 0 <= cc < size:
                    on = (0 <= r <= 6 and 0 <= c <= 6 and
                          (r in (0, 6) or c in (0, 6) or (2 <= r <= 4 and 2 <= c <= 4)))
                    setf(rr, cc, 1 if on else 0)
    for i in range(8, size - 8):
        setf(6, i, 1 - i % 2)
        setf(i, 6, 1 - i % 2)
    al = _ALIGN[ver]
    for r in al:
        for c in al:
            if fixed[r][c]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    setf(r + dr, c + dc, 1 if max(abs(dr), abs(dc)) != 1 else 0)
    for i in range(9):
        if not fixed[8][i]:
            setf(8, i, 0)
        if not fixed[i][8]:
            setf(i, 8, 0)
    for i in range(8):
        setf(8, size - 1 - i, 0)
        setf(size - 1 - i, 8, 0)
    setf(size - 8, 8, 1)

    bits = []
    for b in _codewords(data, ver):
        for i in range(7, -1, -1):
            bits.append((b >> i) & 1)
    idx, up, c = 0, True, size - 1
    while c > 0:
        if c == 6:
            c -= 1
        for r in (range(size - 1, -1, -1) if up else range(size)):
            for cc in (c, c - 1):
                if not fixed[r][cc]:
                    m[r][cc] = bits[idx] if idx < len(bits) else 0
                    idx += 1
        up = not up
        c -= 2

    best, best_score = None, None
    for mask in range(8):
        out = [row[:] for row in m]
        for r in range(size):
            for c in range(size):
                if not fixed[r][c] and _mask(mask, r, c):
                    out[r][c] ^= 1
        f = _format(mask)
        for i in range(15):
            bit = (f >> i) & 1
            if i < 6:
                out[i][8] = bit
            elif i < 8:
                out[i + 1][8] = bit
            else:
                out[8][14 - i if i > 8 else 7] = bit
            if i < 8:
                out[8][size - 1 - i] = bit
            else:
                out[size - 15 + i][8] = bit
        out[size - 8][8] = 1
        score = _penalty(out, size)
        if best_score is None or score < best_score:
            best, best_score = out, score
    return best


def _penalty(m, size):
    score = 0
    for lines in (m, [list(col) for col in zip(*m)]):
        for row in lines:
            run = 1
            for i in range(1, size):
                if row[i] == row[i - 1]:
                    run += 1
                else:
                    if run >= 5:
                        score += run - 2
                    run = 1
            if run >= 5:
                score += run - 2
    for r in range(size - 1):
        for c in range(size - 1):
            if m[r][c] == m[r][c + 1] == m[r + 1][c] == m[r + 1][c + 1]:
                score += 3
    dark = sum(sum(row) for row in m)
    return score + 10 * (abs(dark * 20 - size * size * 10) // (size * size))


def draw(fb, text, x, y, box, color=1):
    """Draw the code with its 4-module quiet zone as large as fits a box x box
    square at (x, y) on a framebuf-like object (fill_rect). Returns the module
    size in pixels."""
    m = matrix(text)
    n = len(m) + 8
    scale = box // n
    x += (box - n * scale) // 2
    y += (box - n * scale) // 2
    for r, row in enumerate(m):
        c = 0
        while c < len(row):  # one fill_rect per horizontal run
            if row[c]:
                start = c
                while c < len(row) and row[c]:
                    c += 1
                fb.fill_rect(x + (start + 4) * scale, y + (r + 4) * scale, (c - start) * scale, scale, color)
            else:
                c += 1
    return scale
