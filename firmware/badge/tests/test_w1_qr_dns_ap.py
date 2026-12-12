"""W1 portal pieces with no radio: the QR code, captive DNS replies, AP naming and channel."""

import struct

import pytest

from cal.portal import ap, dns, qr


# ---------------------------------------------------------------- QR


class FB:
    """A framebuf stand-in: fill_rect into a 2D list."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [[0] * w for _ in range(h)]

    def fill_rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.px[yy][xx] = c


def decode(fb):
    zxingcpp = pytest.importorskip("zxingcpp")
    Image = pytest.importorskip("PIL.Image")
    img = Image.new("L", (fb.w, fb.h), 255)
    img.putdata([0 if v else 255 for row in fb.px for v in row])
    res = zxingcpp.read_barcodes(img)
    return [r.text for r in res]


def test_wifi_string_exact():
    assert qr.wifi_string("Calendar-3F2", "48213907") == "WIFI:T:WPA;S:Calendar-3F2;P:48213907;;"


def test_wifi_string_escapes_specials():
    assert qr.wifi_string('a;b,c:d"e\\f', "p;w") == 'WIFI:T:WPA;S:a\\;b\\,c\\:d\\"e\\\\f;P:p\\;w;;'


@pytest.mark.parametrize("text", ["WIFI:T:WPA;S:Calendar-519;P:48213907;;",
                                  "WIFI:T:WPA;S:Calendar-FFF;P:00000000;;",
                                  "http://192.168.4.1/",
                                  "x" * 100])
def test_qr_decodes_to_the_exact_string(text):
    fb = FB(320, 320)
    scale = qr.draw(fb, text, 0, 0, 312)
    assert scale >= 4
    assert decode(fb) == [text]


def test_qr_too_long():
    with pytest.raises(ValueError):
        qr.matrix("x" * 200)


# ---------------------------------------------------------------- DNS


def query(name, qtype=1, qid=0x1234, flags=0x0100):
    q = struct.pack(">HHHHHH", qid, flags, 1, 0, 0, 0)
    for label in name.split("."):
        q += bytes([len(label)]) + label.encode()
    return q + b"\x00" + struct.pack(">HH", qtype, 1)


def test_dns_a_record_points_at_the_badge():
    r = dns.reply(query("captive.apple.com"), dns.ip_bytes("192.168.4.1"))
    qid, flags, qd, an, ns, ar = struct.unpack(">HHHHHH", r[:12])
    assert qid == 0x1234 and flags & 0x8000 and flags & 0x0100  # response, RD copied
    assert (qd, an, ns, ar) == (1, 1, 0, 0)
    assert r.endswith(bytes([192, 168, 4, 1]))
    assert struct.unpack(">HHIH", r[-14:-4]) == (1, 1, 60, 4)


@pytest.mark.parametrize("qtype", [28, 65, 16])  # AAAA, HTTPS, TXT
def test_dns_other_types_get_no_answer(qtype):
    r = dns.reply(query("example.org", qtype), dns.ip_bytes("192.168.4.1"))
    assert struct.unpack(">HHHHHH", r[:12])[3] == 0 and len(r) == len(query("example.org", qtype))


@pytest.mark.parametrize("bad", [b"", b"\x00" * 11, query("a.b", flags=0x8100),  # a response
                                 query("a.b")[:14],  # cut off
                                 query("a.b")[:4] + b"\x00\x02" + query("a.b")[6:],  # 2 questions
                                 query("a.b")[:12] + b"\xc0\x0c" + b"\x00\x01\x00\x01"])  # pointer
def test_dns_drops_malformed(bad):
    assert dns.reply(bad, dns.ip_bytes("192.168.4.1")) is None


# ---------------------------------------------------------------- AP


def test_ssid_from_mac():
    assert ap.ssid_for_mac(b"\x90\xdarO\x15\x19") == "Calendar-519"
    assert ap.ssid_for_mac(bytes([0, 0, 0, 0, 0x03, 0xF2])) == "Calendar-3F2"


def test_channel_strongest_network():
    scan = [("A", -70, 3, 1), ("B", -40, 3, 11), ("", -30, 3, 99)]
    assert ap.pick_channel(scan) == 11


def test_channel_prefers_a_saved_network():
    scan = [("Strong", -40, 3, 11), ("Home", -75, 3, 6)]
    assert ap.pick_channel(scan, ["Home"]) == 6


def test_channel_default_without_networks():
    assert ap.pick_channel([]) == ap.DEFAULT_CHANNEL
