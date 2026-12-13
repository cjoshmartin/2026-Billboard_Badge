"""T1 tools/ticktick_login.py (host side only): the C-3 object it writes, the
merge into the badge's secrets.json, and the terminal QR code."""

import json

import pytest

import ticktick_login as tl
from cal import contracts as C

TOKEN = "0a1b2c3d-4e5f-6a7b-8c9d-0e1f2a3b4c5d"


def test_ticktick_object_is_c3():
    tt = tl.ticktick_object(TOKEN, 1797155000, 1797155000 + tl.LIFETIME_S)
    assert tt == {"access_token": TOKEN, "scope": "tasks:read", "obtained_at": 1797155000,
                  "expires_at": 1797155000 + tl.LIFETIME_S}
    assert C.ticktick_connected(tt) and not C.ticktick_errors(tt)


def test_merge_keeps_wifi_and_replaces_the_token():
    old = {"v": 1, "wifi": [{"ssid": "Home", "psk": "pw123456"}], "ap_password": "12345678",
           "ticktick": {"access_token": "old-token-old-token", "scope": "tasks:read"}}
    tt = tl.ticktick_object(TOKEN, None, None)
    new = json.loads(tl.merge_secrets(json.dumps(old).encode(), tt))
    assert new["wifi"] == old["wifi"] and new["ap_password"] == "12345678" and new["ticktick"] == tt
    assert json.loads(tl.merge_secrets(b"", tt))["ticktick"] == tt  # no file yet
    assert json.loads(tl.merge_secrets(b"{broken", tt))["wifi"] == []


def test_saved_token_reads_the_env(monkeypatch):
    env = {"TICKTICK_BADGE_ACCESS_TOKEN": TOKEN, "TICKTICK_BADGE_TOKEN_SAVED_AT": "2026-12-13T10:05:00+00:00",
           "TICKTICK_BADGE_EXPIRES_AT": "1812707099"}
    assert tl.saved_token(env) == (TOKEN, 1797156300, 1812707099)
    del env["TICKTICK_BADGE_EXPIRES_AT"]
    assert tl.saved_token(env)[2] == 1797156300 + tl.LIFETIME_S
    assert tl.saved_token({"X": "1"}) == (None, None, None)


def test_terminal_qr_decodes():
    zxingcpp = pytest.importorskip("zxingcpp")
    Image = pytest.importorskip("PIL.Image")
    url = "http://192.168.254.109:8765/"
    for light in (False, True):
        lines = tl.terminal_qr(url, light).split("\n")
        w, h = len(lines[0]), len(lines) * 2
        img = Image.new("L", (w * 8, h * 8), 255)
        px = img.load()
        for y, line in enumerate(lines):
            for x, ch in enumerate(line):
                # a block's half is lit (the text colour): light on a dark terminal, dark on a light one
                for yy, lit in ((2 * y, ch in "\u2588\u2580"), (2 * y + 1, ch in "\u2588\u2584")):
                    v = (0 if lit else 255) if light else (255 if lit else 0)
                    for dy in range(8):
                        for dx in range(8):
                            px[x * 8 + dx, yy * 8 + dy] = v
        res = zxingcpp.read_barcodes(img, is_pure=False)
        assert [r.text for r in res] == [url]
