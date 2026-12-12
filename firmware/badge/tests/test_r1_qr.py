"""R1: the QR encoder (cal/screens/qr.py) and the setup screens' QR codes.

Checked against python-qrcode module for module (every mask), and decoded with
OpenCV, including straight from the golden setup screens. Both are optional
dev packages (`pip install qrcode opencv-python-headless`): those tests skip
without them.
"""

import os

import pytest

from cal.screens import qr

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden")
SAMPLES = ["WIFI:T:WPA;S:Calendar-3F2;P:48213907;;", "http://192.168.1.57/ticktick", "A", "x" * 100,
           "hello world 123", "Café ☕"]


def test_wifi_string_escapes():
    assert qr.wifi_string("Calendar-3F2", "48213907") == "WIFI:T:WPA;S:Calendar-3F2;P:48213907;;"
    assert qr.wifi_string('a;b,c:d"e\\f', "p;w") == 'WIFI:T:WPA;S:a\\;b\\,c\\:d\\"e\\\\f;P:p\\;w;;'


def test_versions():
    assert qr.pick_version(b"WIFI:T:WPA;S:Calendar-3F2;P:48213907;;", "M") == 3
    assert len(qr.encode("WIFI:T:WPA;S:Calendar-3F2;P:48213907;;")) == 29
    assert qr.pick_version(b"A", "L") == 1
    with pytest.raises(ValueError):
        qr.pick_version(b"x" * 400, "M")


def test_function_patterns():
    m = qr.encode("hello")
    n = len(m)
    for x0, y0 in ((0, 0), (n - 7, 0), (0, n - 7)):  # finder patterns
        assert [m[y0][x0 + i] for i in range(7)] == [1] * 7
        assert [m[y0 + 1][x0 + i] for i in range(7)] == [1, 0, 0, 0, 0, 0, 1]
        assert [m[y0 + 3][x0 + i] for i in range(7)] == [1, 0, 1, 1, 1, 0, 1]
    assert [m[6][i] for i in range(8, n - 8)] == [(i + 1) & 1 for i in range(8, n - 8)]  # timing
    assert m[n - 8][8] == 1  # the dark module


@pytest.mark.parametrize("text", SAMPLES)
def test_matches_python_qrcode(text):
    qrcode = pytest.importorskip("qrcode")
    levels = {"L": qrcode.constants.ERROR_CORRECT_L, "M": qrcode.constants.ERROR_CORRECT_M,
              "Q": qrcode.constants.ERROR_CORRECT_Q, "H": qrcode.constants.ERROR_CORRECT_H}
    data = text.encode()
    for ec, level in levels.items():
        try:
            v = qr.pick_version(data, ec)
        except ValueError:
            continue
        for mask in range(8):
            q = qrcode.QRCode(version=v, error_correction=level, border=0, mask_pattern=mask)
            q.add_data(qrcode.util.QRData(data, mode=qrcode.util.MODE_8BIT_BYTE))
            q.make(fit=False)
            want = [[1 if c else 0 for c in row] for row in q.get_matrix()]
            assert qr.encode(text, ec, v, mask) == want, (ec, v, mask)


def _decode(matrix, box=8):
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    n = len(matrix)
    a = np.full(((n + 8) * box, (n + 8) * box), 255, np.uint8)
    for y, row in enumerate(matrix):
        for x, v in enumerate(row):
            if v:
                a[(y + 4) * box:(y + 5) * box, (x + 4) * box:(x + 5) * box] = 0
    return cv2.QRCodeDetector().detectAndDecode(a)[0]


@pytest.mark.parametrize("text", SAMPLES[:5])
def test_decodes(text):
    for ec in "LMQH":
        assert _decode(qr.encode(text, ec)) == text


@pytest.mark.parametrize("name,want", [
    ("screen-03-wifi-setup", "WIFI:T:WPA;S:Calendar-3F2;P:48213907;;"),
    ("screen-04-wifi-setup-fallback", "WIFI:T:WPA;S:Calendar-3F2;P:48213907;;"),
    ("screen-05-connect-ticktick-draft", "http://192.168.1.57/ticktick"),
])
def test_golden_screen_qr_decodes(name, want):
    """The QR as drawn in the frame (simulator golden image) decodes to the exact string."""
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    from PIL import Image

    img = Image.open(os.path.join(GOLDEN, name + ".png")).convert("L")
    a = np.array(img)
    a = np.where(a < 128, 0, 255).astype(np.uint8)
    got = cv2.QRCodeDetector().detectAndDecode(a)[0]
    assert got == want
