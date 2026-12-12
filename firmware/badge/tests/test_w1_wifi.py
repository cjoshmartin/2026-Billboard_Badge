"""W1 cal/wifi.py: saved networks (newest first), save_network, no_ip, the async join."""

import asyncio
import json

import pytest

from cal import config, log
from cal import wifi


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    monkeypatch.setattr(log, "echo", False)
    monkeypatch.setattr(log, "flush", lambda: None)
    monkeypatch.setattr(wifi.time, "sleep", lambda s: None)


@pytest.fixture
def clock(monkeypatch):
    t = [0.0]

    def now():
        t[0] += 0.1
        return t[0]

    monkeypatch.setattr(wifi, "_now", now)
    return t


@pytest.fixture
def files(data_dir, monkeypatch):
    sec, dev = str(data_dir / "secrets.json"), str(data_dir / "dev_wifi.json")
    monkeypatch.setattr(wifi.saved_networks, "__defaults__", (dev, sec))
    monkeypatch.setattr(wifi.save_network, "__defaults__", (sec,))
    return sec, dev


class FakeWLAN:
    """status() replays a list, holding the last value. rssi=True: associated."""

    def __init__(self, statuses, rssi=False):
        self.statuses = list(statuses)
        self.rssi = rssi
        self.connects = []
        self.disconnects = 0

    def connect(self, ssid, psk):
        self.connects.append((ssid, psk))

    def disconnect(self):
        self.disconnects += 1

    def status(self, param=None):
        if param == "rssi":
            if self.rssi:
                return -50
            raise OSError("Wifi Not Connected")
        return self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]

    def isconnected(self):
        return self.statuses[0] == wifi.STAT_GOT_IP

    def ifconfig(self):
        return ("192.168.1.50", "255.255.255.0", "192.168.1.1", "192.168.1.1")


def test_saved_networks_secrets_first_then_dev(files):
    sec, dev = files
    config.save_secrets({"v": 1, "wifi": [{"ssid": "New", "psk": "pw-new-123"}, {"ssid": "Old", "psk": "pw-old-123"}],
                         "ap_password": None, "ticktick": {}}, sec)
    with open(dev, "w") as f:
        json.dump({"wifi": [{"ssid": "Dev", "psk": "pw-dev-123"}, {"ssid": "Old", "psk": "dup"}]}, f)
    assert wifi.saved_networks() == [("New", "pw-new-123"), ("Old", "pw-old-123"), ("Dev", "pw-dev-123")]


def test_save_network_newest_first_dedup_and_cap(files):
    sec, _ = files
    for i in range(7):
        wifi.save_network("Net%d" % i, "password%d" % i)
    wifi.save_network("Net3", "changed-pw")
    nets = config.load_secrets(sec)["wifi"]
    assert [n["ssid"] for n in nets] == ["Net3", "Net6", "Net5", "Net4", "Net2"]
    assert nets[0]["psk"] == "changed-pw" and len(nets) == wifi.MAX_SAVED


def test_save_network_keeps_other_secrets(files):
    sec, _ = files
    config.save_secrets({"v": 1, "wifi": [], "ap_password": "12345678", "ticktick": {"token": "t"}}, sec)
    wifi.save_network("Home", "home-password")
    doc = config.load_secrets(sec)
    assert doc["ap_password"] == "12345678" and doc["ticktick"] == {"token": "t"}


def test_saved_psk_is_masked(files, monkeypatch):
    monkeypatch.setattr(log, "_secrets_loaded", True)
    wifi.save_network("Home", "very-secret-psk")
    assert "very-secret-psk" not in log.format_line("I", "t", "x very-secret-psk")


def test_join_tries_newest_first(files, clock):
    wifi.save_network("Old", "password-old")
    wifi.save_network("New", "password-new")
    w = FakeWLAN([1001, 1010])
    assert wifi.join(wlan=w) == (True, "ok")
    assert w.connects == [("New", "password-new")]


def test_no_ip_when_associated_but_no_address(files, clock):
    wifi.save_network("Home", "password-ok")
    w = FakeWLAN([1001], rssi=True)
    assert wifi.join(timeout_s=2, wlan=w) == (False, "no_ip")
    assert wifi.last_reason() == "no_ip"


def test_timeout_when_never_associated(files, clock):
    wifi.save_network("Home", "password-ok")
    assert wifi.join(timeout_s=2, wlan=FakeWLAN([1001])) == (False, "timeout")


def test_no_saved_network(files):
    assert wifi.join(wlan=FakeWLAN([1000])) == (False, "no_saved_network")


def test_join_async_ok_and_failure(clock):
    w = FakeWLAN([1001, 1001, 1010])
    assert asyncio.run(wifi.join_async("Home", "password-ok", 5, wlan=w)) == "ok"
    assert w.disconnects == 1  # only the one before connect()
    w = FakeWLAN([1001, 202])
    assert asyncio.run(wifi.join_async("Home", "password-bad", 5, wlan=w)) == "wrong_password"
    assert w.disconnects == 2  # and one after the failure


def test_join_async_not_found_ignores_stale_status(clock):
    # The previous attempt's wrong-password status lingers, then the new one isn't found
    w = FakeWLAN([202] * 5 + [1001, 201])
    assert asyncio.run(wifi.join_async("Gone", "password-ok", 10, wlan=w)) == "not_found"
