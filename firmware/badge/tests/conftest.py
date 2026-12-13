"""Host tests for the badge firmware: `pytest firmware/badge/tests` under CPython.

Puts firmware/badge (and tools/) on sys.path, and stubs the MicroPython-only
modules (machine, network, lvgl, esp32, micropython, neopixel, framebuf) with
mocks, so pure logic in cal/ can be imported and tested. Each track names its
tests tests/test_<track>_*.py (phases README, rule 6).

Fixtures for tests:
    fixture(name)  -> the parsed JSON of tests/fixtures/<name>.json
    data_dir       -> a temp folder standing in for /data
"""

import json
import os
import sys
import types
from unittest import mock

import pytest

TESTS = os.path.dirname(os.path.abspath(__file__))
BADGE = os.path.dirname(TESTS)
REPO = os.path.dirname(os.path.dirname(BADGE))
FIXTURES = os.path.join(TESTS, "fixtures")

for p in (BADGE, os.path.join(REPO, "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)


def _stub(name, **attrs):
    m = mock.MagicMock(name=name)
    m.__name__ = name
    m.__spec__ = None
    for k, v in attrs.items():
        setattr(m, k, v)
    return m


def _const(x):
    return x


_micropython = types.ModuleType("micropython")
_micropython.const = _const
_micropython.native = lambda f: f
_micropython.viper = lambda f: f
_micropython.mem_info = lambda *a: None

for _name, _mod in (
    ("machine", _stub("machine")),
    ("network", _stub("network", STA_IF=0, AP_IF=1)),
    ("lvgl", _stub("lvgl")),
    ("esp32", _stub("esp32")),
    ("neopixel", _stub("neopixel")),
    ("framebuf", _stub("framebuf")),
    ("micropython", _micropython),
):
    sys.modules.setdefault(_name, _mod)


@pytest.fixture
def fixture():
    def load(name):
        with open(os.path.join(FIXTURES, name if name.endswith(".json") else name + ".json")) as f:
            return json.load(f)

    return load


@pytest.fixture
def data_dir(tmp_path):
    d = tmp_path / "data"
    d.mkdir()
    return d
