"""cal/wifi.py stub: reasons, saved networks and the join loop with a fake WLAN."""

import json

import pytest

from cal import log
from cal import wifi


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    monkeypatch.setattr(log, "echo", False)
    monkeypatch.setattr(log, "flush", lambda: None)
    monkeypatch.setattr(wifi.time, "sleep", lambda s: None)


class FakeWLAN:
    """Replays a list of status() values, one per poll, holding the last."""

    def __init__(self, statuses, good_psk="right"):
        self.statuses = list(statuses)
        self.good_psk = good_psk
        self.connected_to = None
        self.polls = 0

    def connect(self, ssid, psk):
        self.connected_to = (ssid, psk)
        if psk != self.good_psk:
            self.statuses = [1001, 1001, 202]

    def disconnect(self):
        pass

    def status(self):
        self.polls += 1
        return self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]

    def isconnected(self):
        return self.statuses[0] == 1010 and self.polls > 0

    def ifconfig(self):
        return ("192.168.1.50", "255.255.255.0", "192.168.1.1", "192.168.1.1")

    def active(self, *a):
        return True

    def scan(self):
        return [(b"Weak", b"\x00" * 6, 6, -80, 3, False), (b"Strong", b"\x01" * 6, 11, -40, 3, False)]


@pytest.fixture
def clock(monkeypatch):
    t = [0.0]

    def now():
        t[0] += 0.1
        return t[0]

    monkeypatch.setattr(wifi, "_now", now)
    return t


@pytest.fixture
def dev_file(tmp_path, monkeypatch):
    p = tmp_path / "dev_wifi.json"

    def write(doc):
        p.write_text(json.dumps(doc))
        monkeypatch.setattr(wifi.C, "DEV_WIFI_PATH", str(p))
        monkeypatch.setattr(wifi.saved_networks, "__defaults__", (str(p), str(tmp_path / "none.json")))

    return write


@pytest.mark.parametrize("status, reason", [(1010, "ok"), (202, "wrong_password"), (15, "wrong_password"),
                                            (204, "wrong_password"), (201, "not_found"), (1001, None),
                                            (1000, None)])
def test_reason_for_status(status, reason):
    assert wifi.reason_for_status(status) == reason


def test_join_ok(dev_file, clock):
    dev_file({"ssid": "Home", "psk": "right"})
    w = FakeWLAN([1001, 1001, 1010])
    assert wifi.join(wlan=w) == (True, "ok")
    assert w.connected_to == ("Home", "right") and wifi.last_reason() == "ok"


def test_join_wrong_password(dev_file, clock):
    dev_file({"ssid": "Home", "psk": "wrong"})
    assert wifi.join(wlan=FakeWLAN([1001])) == (False, "wrong_password")


def test_join_not_found(dev_file, clock):
    dev_file({"ssid": "Nowhere", "psk": "right"})
    assert wifi.join(wlan=FakeWLAN([1001, 201])) == (False, "not_found")


def test_stale_failure_from_the_last_attempt_is_ignored(dev_file, clock):
    dev_file({"ssid": "Home", "psk": "right"})
    # status() still says NO_AP_FOUND from before for a few polls, then connects
    assert wifi.join(wlan=FakeWLAN([201] * 10 + [1001, 1001, 1010])) == (True, "ok")


def test_join_timeout(dev_file, clock):
    dev_file({"ssid": "Slow", "psk": "right"})
    assert wifi.join(timeout_s=2, wlan=FakeWLAN([1001])) == (False, "timeout")


def test_tries_each_network(dev_file, clock):
    dev_file({"wifi": [{"ssid": "Old", "psk": "wrong"}, {"ssid": "New", "psk": "right"}]})
    w = FakeWLAN([1001, 1010])

    def connect(ssid, psk, w=w):
        w.connected_to = (ssid, psk)
        w.statuses = [1001, 202] if psk != "right" else [1001, 1010]

    w.connect = connect
    assert wifi.join(wlan=w) == (True, "ok")
    assert w.connected_to == ("New", "right")


def test_no_saved_network(dev_file):
    dev_file({})
    assert wifi.join(wlan=FakeWLAN([1000])) == (False, "no_saved_network")


def test_password_is_masked_in_logs(dev_file, clock, monkeypatch):
    monkeypatch.setattr(log, "_secrets_loaded", True)
    dev_file({"ssid": "Home", "psk": "super-secret-psk"})
    wifi.saved_networks()
    assert "super-secret-psk" not in log.format_line("I", "t", "psk=super-secret-psk")


def test_scan_sorted_strongest_first():
    assert wifi.scan(wlan=FakeWLAN([1000])) == [("Strong", -40, 3, 11), ("Weak", -80, 3, 6)]
