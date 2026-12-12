"""cal/log.py: line format, the ring file and secret masking."""

import re

import pytest

from cal import log


@pytest.fixture(autouse=True)
def fresh_log(data_dir, monkeypatch):
    monkeypatch.setattr(log, "path", str(data_dir / "log.txt"))
    monkeypatch.setattr(log, "echo", False)
    monkeypatch.setattr(log, "_buf", [])
    monkeypatch.setattr(log, "_buf_len", 0)
    monkeypatch.setattr(log, "_secrets", [])
    monkeypatch.setattr(log, "_secrets_loaded", True)
    yield


LINE = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d \+\d+ms [IWE] \w+: ")


def test_line_format():
    line = log.info("wifi", "joined", ssid="My Net", ms=12, ok=True)
    assert LINE.match(line), line
    assert line.endswith("wifi: joined ms=12 ok=True ssid='My Net'")


def test_flush_appends(data_dir):
    log.info("a", "one")
    log.warn("b", "two")
    assert not (data_dir / "log.txt").exists()  # buffered
    log.flush()
    lines = log.read_lines()
    assert len(lines) == 2 and " W b: two" in lines[1]
    log.error("c", "three")
    log.flush()
    assert len(log.read_lines()) == 3 and log.read_lines(1)[0].endswith("E c: three")


def test_buffer_flushes_itself(data_dir):
    for i in range(40):
        log.info("x", "line %d with some padding to make it longer" % i)
    assert (data_dir / "log.txt").exists()


def test_ring_keeps_newest(data_dir, monkeypatch):
    monkeypatch.setattr(log, "MAX_BYTES", 2000)
    for i in range(300):
        log.info("n", str(i))
        log.flush()
    text = (data_dir / "log.txt").read_text()
    assert len(text) <= 2000
    lines = text.splitlines()
    assert lines[-1].endswith("n: 299")
    assert all(LINE.match(l) for l in lines)  # only whole lines


def test_masks_secrets():
    log.add_secret("hunter2-password")
    log.add_secret("abc")  # too short to mask safely
    line = log.info("wifi", "psk is hunter2-password", psk="hunter2-password")
    assert "hunter2" not in line and "***" in line


def test_masks_secrets_from_file(data_dir, monkeypatch, fixture):
    import json

    from cal import config

    p = data_dir / "secrets.json"
    p.write_text(json.dumps(fixture("secrets_example")))
    monkeypatch.setattr(log, "_secrets_loaded", False)
    monkeypatch.setattr(config.C, "SECRETS_PATH", str(p))
    monkeypatch.setattr(config.load_secrets, "__defaults__", (str(p),))
    line = log.info("t", "ap 48213907 psk example-psk-not-real")
    assert "48213907" not in line and "example-psk-not-real" not in line


def test_exception_one_line():
    try:
        raise ValueError("boom")
    except ValueError as e:
        line = log.exception("main", e)
    assert "\n" not in line and "ValueError: boom" in line


def test_unwritable_log_does_not_raise(monkeypatch, tmp_path):
    monkeypatch.setattr(log, "path", str(tmp_path / "missing-dir" / "log.txt"))
    log.info("x", "y")
    log.flush()  # no exception
