"""tools/badge.py (lock, framebuffer <-> PNG) and tools/deploy.py (what gets copied)."""

import json
import os
import time

import pytest

import badge
import deploy


@pytest.fixture
def lockdir(tmp_path, monkeypatch):
    monkeypatch.setattr(badge, "LOCK_DIR", str(tmp_path))
    monkeypatch.setattr(badge, "LOCK_FILE", str(tmp_path / "board.lock"))
    monkeypatch.setattr(badge, "GUARD_FILE", str(tmp_path / "board.guard"))
    return tmp_path


def test_lock_blocks_a_second_caller(lockdir):
    ok, msg = badge.take_lock("r1", 20)
    assert ok, msg
    ok2, msg2 = badge.take_lock("w1", 20)
    assert not ok2 and "busy" in msg2 and "'r1'" in msg2
    badge.require_lock("r1")
    with pytest.raises(badge.BadgeError):
        badge.require_lock("w1")
    with pytest.raises(badge.BadgeError):
        badge.release_lock("w1")
    assert "released" in badge.release_lock("r1")
    assert badge.take_lock("w1", 20)[0]


def test_commands_need_a_lock_and_a_name(lockdir):
    with pytest.raises(badge.BadgeError, match="take the lock"):
        badge.require_lock("s1")
    with pytest.raises(badge.BadgeError, match="who"):
        badge.require_lock(None)


def test_renew_keeps_since(lockdir):
    badge.take_lock("s1", 1)
    since = badge.read_lock()["since"]
    time.sleep(0.01)
    badge.take_lock("s1", 20)
    lk = badge.read_lock()
    assert lk["since"] == since and lk["until"] > since + 19 * 60


def test_expired_lock_refuses_commands(lockdir):
    badge.take_lock("s1", 20)
    lk = badge.read_lock()
    lk["until"] = time.time() - 1
    (lockdir / "board.lock").write_text(json.dumps(lk))
    with pytest.raises(badge.BadgeError, match="expired"):
        badge.require_lock("s1")


def test_stale_lock_can_be_taken(lockdir):
    stale = {"who": "w1", "pid": 999999, "since": 0, "until": time.time() - 31 * 60}
    (lockdir / "board.lock").write_text(json.dumps(stale))
    ok, msg = badge.take_lock("s1", 20)
    assert ok and "STALE" in msg


def test_live_but_expired_lock_is_not_stale(lockdir):
    live = {"who": "w1", "pid": os.getpid(), "since": 0, "until": time.time() - 31 * 60}
    (lockdir / "board.lock").write_text(json.dumps(live))
    assert not badge.take_lock("s1", 20)[0]


def test_lock_minutes_bounds(lockdir):
    with pytest.raises(badge.BadgeError):
        badge.take_lock("s1", 0)
    ok, msg = badge.take_lock("s1", 6 * 60)  # S1's sleep test
    assert ok and "more than 20 min" in msg


def _planes_from_kinds(kinds):
    black = bytearray(badge.FB_BYTES)
    red = bytearray(badge.FB_BYTES)
    for i, k in enumerate(kinds):
        if k in (1, 3):
            black[i >> 3] |= 0x80 >> (i & 7)
        if k in (2, 3):
            red[i >> 3] |= 0x80 >> (i & 7)
    return bytes(black), bytes(red)


def test_fbdump_png_roundtrip(tmp_path):
    pytest.importorskip("PIL")
    mock = os.path.join(badge.__file__.rsplit("/tools/", 1)[0], "docs", "design", "screen-01-calendar.png")
    want = badge.png_to_kinds(mock)
    black, red = _planes_from_kinds(want)
    out = tmp_path / "dump.png"
    badge.planes_to_png(black, red, str(out))
    assert badge.png_to_kinds(str(out)) == want
    assert badge.png_to_kinds_from_planes(black, red) == want
    assert 2 in want and 1 in want  # the mockup has red and black


def test_deploy_file_list():
    files = deploy.local_files()
    assert "/main.py" in files and "/boot.py" in files
    assert "/cal/contracts.py" in files and "/lib/epd.py" in files
    assert "/cal/demo/tasks_dec2026.json" in files
    assert not any(p.startswith("/tests/") for p in files)
    assert not any(p.endswith(".pyc") or "__pycache__" in p for p in files)
    assert not any(p.startswith("/apps/") for p in files)  # gone in P0 (D-21)
    for runtime in ("config.json", "secrets.json", "dev.json", "dev_wifi.json", "tasks.json", "log.txt"):
        assert "/data/" + runtime not in files


def test_deploy_plan(tmp_path):
    a = tmp_path / "a.py"
    a.write_text("x = 1\n")
    b = tmp_path / "b.py"
    b.write_text("y = 2\n")
    local = {"/cal/a.py": str(a), "/cal/b.py": str(b)}
    hashes = {"/cal/a.py": deploy.sha256_file(str(a)), "/cal/b.py": "0" * 64}
    remote = {"/cal/a.py", "/cal/b.py", "/cal/old.py", "/data/config.json", "/lib/app_switcher.py"}
    copy, remove = deploy.plan(local, hashes, remote)
    assert copy == ["/cal/b.py"]
    assert remove == ["/cal/old.py", "/lib/app_switcher.py"]  # /data is never pruned
