"""C1: the remote file (parsing, precedence, wake times, the refresh value) and
the firmware download (manifest checks, staging). The wake itself runs through
I1's harness in test_c1_wake.py."""

import hashlib
import json
import os
import sys

import pytest

import fwguard as G
from cal import config, remote as R
from cal import contracts as C

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
LOCAL = dict(config.default_config(), city="Springfield", lat=39.8, lon=-89.6, city_source="ip")


# ---------------------------------------------------------------- the file


def test_the_repo_file_has_no_overrides():
    """remote/badge.json as committed: v1, the firmware ref, nothing else."""
    with open(os.path.join(REPO, "remote", "badge.json")) as f:
        doc = json.load(f)
    ov, notes = R.parse_doc(doc)
    assert notes == [] and set(ov) <= {"firmware"}
    assert R.effective(LOCAL, ov) == LOCAL


def test_parse_everything():
    ov, notes = R.parse_doc({"v": 1, "city": "  Chicago ", "units": "c", "wake_times": ["7:00", "18:30"],
                             "low_battery": 15, "refresh": 3, "firmware": "badge-2"})
    assert notes == []
    assert ov == {"city": "Chicago", "temp_unit": "C", "wake_times": ["00:05", "07:00", "18:30"],
                  "low_battery_pct": 15, "refresh": "3", "firmware": "badge-2"}


@pytest.mark.parametrize("doc", [None, [], "x", {"v": 2, "units": "C"}, {"units": "C"}, {"v": "1"}])
def test_whole_file_ignored(doc):
    ov, notes = R.parse_doc(doc)
    assert ov is None and notes


@pytest.mark.parametrize("key,val", [
    ("city", ""), ("city", "x"), ("city", 3), ("city", None),
    ("units", "K"), ("units", 1), ("units", None),
    ("wake_times", []), ("wake_times", "07:00"), ("wake_times", ["7"]), ("wake_times", ["24:00"]),
    ("wake_times", ["07:60"]), ("wake_times", ["01:00", "02:00", "03:00", "04:00", "05:00", "06:00"]),
    ("wake_times", [7]), ("wake_times", ["00:10"] * 7),
    ("low_battery", 4), ("low_battery", 51), ("low_battery", "10"), ("low_battery", True), ("low_battery", 9.5),
    ("refresh", ""), ("refresh", None), ("refresh", [1]), ("refresh", "x" * 41), ("refresh", True),
    ("firmware", ""), ("firmware", "../x"), ("firmware", "a b"), ("firmware", "/x"), ("firmware", 3),
    ("firmware", "x" * 65), ("firmware", "tag;rm"),
])
def test_bad_values_are_ignored_with_a_note(key, val):
    good = {"low_battery": 20} if key == "units" else {"units": "C"}
    ov, notes = R.parse_doc(dict({"v": 1, key: val}, **good))
    assert ov == R.parse_doc(dict({"v": 1}, **good))[0]  # the bad key is as if it weren't there
    assert len(notes) == 1 and key in notes[0]


def test_unknown_keys_are_ignored():
    ov, notes = R.parse_doc({"v": 1, "demo": True, "wifi": "x", "units": "F"})
    assert ov == {"temp_unit": "F"} and len(notes) == 2


def test_wake_times():
    n = R.norm_wake_times
    assert n(["07:00"]) == ["00:05", "07:00"]  # the date change needs a wake in the first hour
    assert n(["00:30", "12:00"]) == ["00:30", "12:00"]  # 00:30 counts as the midnight wake
    assert n(["18:00", "7:00", "07:00"]) == ["00:05", "07:00", "18:00"]  # sorted, deduplicated
    assert n(["00:00", "04:00", "08:00", "12:00", "16:00", "20:00"]) is not None  # six
    assert n(["03:00", "06:00", "09:00", "12:00", "15:00", "18:00"]) is None  # +00:05 makes seven
    assert n(["01:00", "02:00", "03:00", "04:00", "05:00"]) == ["00:05", "01:00", "02:00", "03:00",
                                                                "04:00", "05:00"]
    cfg = R.effective(LOCAL, {"wake_times": n(["06:30", "21:15"])})
    assert C.config_errors(cfg) == []
    from cal import clock

    # Springfield-ish rule; 06:00 local -> next is 06:30 (S1's next_wake with the remote list)
    rule = "CST6CDT,M3.2.0,M11.1.0"
    from cal import tz

    t = tz.local_to_utc(2026, 12, 14, 6, 0, 0, rule)
    nxt = clock.next_wake(t, wake_times=cfg["wake_times"], rule_text=rule)
    assert clock.hhmm(nxt, rule) == "06:30"
    nxt = clock.next_wake(tz.local_to_utc(2026, 12, 14, 22, 0, 0, rule), wake_times=cfg["wake_times"],
                          rule_text=rule)
    assert clock.hhmm(nxt, rule) == "00:05"


# ---------------------------------------------------------------- precedence


def test_remote_wins_while_the_key_is_there_and_local_comes_back():
    ov, _ = R.parse_doc({"v": 1, "units": "C", "low_battery": 20, "wake_times": ["08:00"]})
    cfg = R.effective(LOCAL, ov)
    assert (cfg["temp_unit"], cfg["low_battery_pct"], cfg["wake_times"]) == ("C", 20, ["00:05", "08:00"])
    assert LOCAL["temp_unit"] == "F"  # not changed in place
    ov, _ = R.parse_doc({"v": 1})
    assert R.effective(LOCAL, ov) == LOCAL  # key removed: the badge's own setting


def test_remote_city_and_its_lookup():
    ov = {"city": "Chicago"}
    cfg = R.effective(LOCAL, ov)
    assert (cfg["city"], cfg["lat"], cfg["lon"], cfg["city_source"]) == ("Chicago", None, None, "typed")
    place = {"query": "Chicago", "city": "Chicago", "lat": 41.85, "lon": -87.65}
    cfg = R.effective(LOCAL, ov, place)
    assert (cfg["city"], cfg["lat"], cfg["city_source"]) == ("Chicago", 41.85, "typed")
    # a lookup for another (older) remote city isn't used
    cfg = R.effective(LOCAL, {"city": "Paris, Texas"}, place)
    assert (cfg["city"], cfg["lat"]) == ("Paris, Texas", None)
    # no remote city: the IP guess underneath
    assert R.effective(LOCAL, {}, place)["city"] == "Springfield"


@pytest.fixture
def fs(monkeypatch):
    files = {}

    def read_json(path):
        v = files.get(path)
        try:
            return json.loads(v) if v is not None else None
        except ValueError:
            return None

    def write_json(path, doc):
        files[path] = json.dumps(doc)

    monkeypatch.setattr(config, "_read_json", read_json)
    monkeypatch.setattr(config, "_write_json", write_json)
    files[C.CONFIG_PATH] = json.dumps(LOCAL)
    return files


def test_save_place_keeps_remote_values_out_of_config_json(fs):
    # a remote units override and the IP guess saving its city: only place keys go to config.json
    fs[R.CACHE_PATH] = json.dumps({"v": 1, "ov": {"temp_unit": "C", "wake_times": ["00:05", "08:00"]}})
    eff = R.current(config.load_config())
    assert eff["temp_unit"] == "C"
    eff.update(city="Shelbyville", lat=39.4, lon=-88.8, city_source="ip")
    R.save_place(eff)
    saved = json.loads(fs[C.CONFIG_PATH])
    assert (saved["city"], saved["temp_unit"], saved["wake_times"]) == ("Shelbyville", "F",
                                                                        LOCAL["wake_times"])


def test_save_place_with_a_remote_city_leaves_config_json_alone(fs):
    fs[R.CACHE_PATH] = json.dumps({"v": 1, "ov": {"city": "Chicago"}})
    eff = R.current(config.load_config())
    eff.update(city="Chicago", lat=41.85, lon=-87.65)  # what weather.resolve() does after geocoding
    R.save_place(eff)
    assert json.loads(fs[C.CONFIG_PATH]) == LOCAL
    assert json.loads(fs[R.STATE_PATH])["place"] == {"query": "Chicago", "city": "Chicago", "lat": 41.85,
                                                     "lon": -87.65}
    assert R.current(config.load_config())["lat"] == 41.85
    # take the key out: the local city is back, the lookup stays cached for next time
    fs[R.CACHE_PATH] = json.dumps({"v": 1, "ov": {}})
    assert R.current(config.load_config())["city"] == "Springfield"


def test_setup_page_changes_stay_local_and_lose_to_the_remote(fs):
    from cal import weather

    fs[R.CACHE_PATH] = json.dumps({"v": 1, "ov": {"temp_unit": "F"}})
    weather.save_setup("", "C")  # the setup page picks °C: saved in config.json
    assert json.loads(fs[C.CONFIG_PATH])["temp_unit"] == "C"
    assert R.current(config.load_config())["temp_unit"] == "F"  # the remote key wins while it's there
    fs[R.CACHE_PATH] = json.dumps({"v": 1, "ov": {}})
    assert R.current(config.load_config())["temp_unit"] == "C"  # and the page's choice is back


# ---------------------------------------------------------------- fetching the file


def getter(status, body):
    calls = []

    def get(path, cap):
        calls.append(path)
        if isinstance(body, Exception):
            raise body
        return status, body if isinstance(body, bytes) else json.dumps(body).encode()

    get.calls = calls
    return get


def test_check_logs_changes_and_caches(fs):
    g = getter(200, {"v": 1, "units": "C"})
    r = R.check(getter=g)
    assert r["did"] == "changed" and r["ov"] == {"temp_unit": "C"}
    assert g.calls == ["/cjoshmartin/E-paper-TickTick-calendar/main/remote/badge.json"]
    assert R.check(getter=g)["did"] == "same"
    r = R.check(getter=getter(200, {"v": 1}))
    assert r["did"] == "changed" and r["ov"] == {}


@pytest.mark.parametrize("status,body,did", [
    (404, b"", "missing"), (500, b"", "http_500"), (200, b"{nope", "bad_json"),
    (200, {"v": 9, "units": "F"}, "ignored"), (200, OSError("no route"), "failed"),
    (200, MemoryError(), "failed"),
])
def test_bad_or_unreachable_file_changes_nothing(fs, status, body, did):
    fs[R.CACHE_PATH] = json.dumps({"v": 1, "ov": {"temp_unit": "C"}})
    r = R.check(getter=getter(status, body))
    assert r["did"] == did and r["ov"] == {"temp_unit": "C"}


def test_branch_switch_and_off(fs):
    g = getter(200, {"v": 1})
    R.check({"remote_branch": "c1-test-remote"}, getter=g)
    assert g.calls == ["/cjoshmartin/E-paper-TickTick-calendar/c1-test-remote/remote/badge.json"]
    assert R.check({"remote_off": True}, getter=g)["did"] == "off" and len(g.calls) == 1


def test_refresh_value_runs_once(fs):
    assert not R.refresh_due({})
    assert R.refresh_due({"refresh": "1"})
    R.mark_refreshed({"refresh": "1"})
    assert not R.refresh_due({"refresh": "1"})
    assert R.refresh_due({"refresh": "2"})
    assert not R.refresh_due({})  # the key taken out: nothing


# ---------------------------------------------------------------- firmware: deciding


INST = {"v": 1, "ref": "badge-1", "commit": "0123456789abcdef0123456789abcdef01234567", "dirty": False}


def test_matches():
    assert R.matches("badge-1", INST)
    assert R.matches("0123456", INST) and R.matches("0123456789ABCDEF", INST)
    assert not R.matches("012345", INST)  # too short to be a sha
    assert not R.matches("badge-2", INST) and not R.matches("badge-1", None)
    assert not R.matches("0123456", dict(INST, dirty=True))


def test_update_wanted():
    w = R.update_wanted
    assert w({}, INST, None, {}, 0) == (None, "no firmware line")
    assert w({"firmware": "badge-1"}, INST, None, {}, 0) == (None, "current")
    assert w({"firmware": "badge-2"}, INST, None, {}, 0) == ("badge-2", "update")
    assert w({"firmware": "badge-2"}, None, None, {}, 0) == ("badge-2", "update")  # no version.json
    assert w({"firmware": "badge-2"}, INST, None, {}, 0, pending="trial")[0] is None
    rb = {"result": "rolled_back", "ref": "badge-2"}
    assert w({"firmware": "badge-2"}, INST, rb, {}, 0)[0] is None
    assert w({"firmware": "badge-3"}, INST, rb, {}, 0)[0] == "badge-3"  # a new line: try it
    fail = {"fw_fail": {"ref": "badge-2", "at": 1000}}
    assert w({"firmware": "badge-2"}, INST, None, fail, 2000)[0] is None
    assert w({"firmware": "badge-2"}, INST, None, fail, 2000, button=True)[0] == "badge-2"
    assert w({"firmware": "badge-2"}, INST, None, fail, 1000 + R.FW_RETRY_S)[0] == "badge-2"
    low = {"usb": False, "pct": 15}
    assert w({"firmware": "badge-2"}, INST, None, {}, 0, bat=low)[0] is None
    assert w({"firmware": "badge-2"}, INST, None, {}, 0, bat=dict(low, usb=True))[0] == "badge-2"


# ---------------------------------------------------------------- firmware: a build, staged


@pytest.fixture
def build(tmp_path):
    """A real build of this checkout (tools/make_manifest.py), as raw files."""
    import make_manifest

    out = tmp_path / "out"
    man = make_manifest.build("c1-test-x", str(out), commit="f" * 40, no_mpy=True)
    d = out / "builds" / "c1-test-x"
    return man, (d / "manifest.json").read_bytes(), (d / "bundle.bin").read_bytes()


class FakeResp:
    def __init__(self, status, data, chunk=1500, length=None):
        self.status, self.data, self.length, self.chunk, self.closed = status, data, length, chunk, False

    def read(self, n):
        n = min(n, self.chunk)
        out, self.data = self.data[:n], self.data[n:]
        return out

    def close(self):
        self.closed = True


@pytest.fixture
def badge(tmp_path, monkeypatch):
    base = tmp_path / "badge"
    base.mkdir()
    monkeypatch.setattr(G, "ROOT", str(base))
    monkeypatch.setattr(R, "_free_bytes", lambda: 2 * 1024 * 1024)
    return base


def _stage(man_bytes, bundle, ref="c1-test-x", **kw):
    get = lambda path, cap: (200, man_bytes) if path.endswith("/manifest.json") else (404, b"")
    opener = lambda path: FakeResp(200, bundle)
    feeds = []
    R.stage(ref, INST, feed=lambda: feeds.append(1), carry={"wake": "timer", "leds": False}, getter=get,
            opener=opener, **kw)
    return feeds


def test_stage_a_real_build(build, badge):
    man, mb, bundle = build
    assert R.build_path("c1-test-x", "manifest.json") == \
        "/cjoshmartin/E-paper-TickTick-calendar/badge-builds/builds/c1-test-x/manifest.json"
    feeds = _stage(mb, bundle)
    st = G.read_json(G.STATE)
    assert st["phase"] == "staged" and st["ref"] == "c1-test-x" and st["commit"] == "f" * 40
    assert set(st["units"]) == {"/README.md", "/boot.py", "/cal", "/data/fonts", "/data/panel_config.json",
                                "/data/rendered_luts.py", "/lib", "/main.py"}
    assert st["from"] == {"ref": "badge-1", "commit": INST["commit"]} and st["carry"]["wake"] == "timer"
    for e in man["files"]:
        with open(str(badge) + "/upd/new" + e["path"], "rb") as f:
            assert hashlib.sha256(f.read()).hexdigest() == e["sha256"]
    assert not os.path.exists(str(badge) + "/upd/new/fwguard.py")
    assert G.read_json("/upd/new/cal/version.json")["ref"] == "c1-test-x"
    assert len(feeds) >= 3


def _corrupt_one(bundle, man, path):
    off = 0
    for e in man["files"]:
        if e["path"] == path:
            b = bytearray(bundle)
            b[off] ^= 0x20
            return bytes(b)
        off += e["size"]
    raise KeyError(path)


@pytest.mark.parametrize("break_it,msg", [
    (lambda man, mb, b: (mb, b[:-10]), "cut short"),
    (lambda man, mb, b: (mb, b + b"x"), "longer"),
    (lambda man, mb, b: (mb, _corrupt_one(b, man, "/cal/remote.py")), "sha256 of /cal/remote.py"),
    (lambda man, mb, b: (mb.replace(b'"ref": "c1-test-x"', b'"ref": "c1-test-y"'), b), "not 'c1-test-x'"),
    (lambda man, mb, b: (b"<html>", b), "not JSON"),
])
def test_stage_refuses_a_bad_download(build, badge, break_it, msg):
    man, mb, bundle = build
    mb2, b2 = break_it(man, mb, bundle)
    with pytest.raises((R.FwError, R.RemoteError)) as e:
        _stage(mb2, b2)
    assert msg in str(e.value)
    assert G.pending() is None  # nothing staged, nothing live touched


def test_stage_checks_content_length(build, badge):
    man, mb, bundle = build
    get = lambda path, cap: (200, mb)
    with pytest.raises(R.FwError, match="the manifest says"):
        R.stage("c1-test-x", INST, getter=get, opener=lambda p: FakeResp(200, bundle, length=len(bundle) - 1))
    with pytest.raises(R.FwError, match="HTTP 404"):
        R.stage("c1-test-x", INST, getter=get, opener=lambda p: FakeResp(404, b""))
    assert G.pending() is None


def test_stage_needs_the_flash(build, badge, monkeypatch):
    man, mb, bundle = build
    monkeypatch.setattr(R, "_free_bytes", lambda: 100 * 1024)
    with pytest.raises(R.FwError, match="not enough flash"):
        _stage(mb, bundle)


def test_stage_missing_build(badge):
    with pytest.raises(R.FwError, match="no build"):
        R.stage("badge-9", INST, getter=lambda p, c: (404, b""), opener=None)


def edit_manifest(mb, fn):
    m = json.loads(mb)
    fn(m)
    return json.dumps(m).encode()


@pytest.mark.parametrize("fn,msg", [
    (lambda m: m["files"].append({"path": "/data/secrets.json", "size": 0, "sha256": "0" * 64}),
     "may replace"),
    (lambda m: m["files"].append({"path": "/fwguard.py", "size": 0, "sha256": "0" * 64}), "may replace"),
    (lambda m: m["files"].append({"path": "/cal/../x", "size": 0, "sha256": "0" * 64}), "may replace"),
    (lambda m: m["files"].append(dict(m["files"][0])), "twice"),
    (lambda m: m["files"].__setitem__(0, dict(m["files"][0], size=-1)), "bad size"),
    (lambda m: m["files"].__setitem__(0, dict(m["files"][0], sha256="zz")), "bad sha256"),
    (lambda m: m.__setitem__("files", [f for f in m["files"] if f["path"] != "/main.py"]), "main.py missing"),
    (lambda m: m["bundle"].__setitem__("size", 1), "bundle size"),
    (lambda m: m.__setitem__("v", 2), "not v1"),
])
def test_check_manifest(build, fn, msg):
    _, mb, _ = build
    with pytest.raises(R.FwError, match=msg):
        R.check_manifest(json.loads(edit_manifest(mb, fn)), "c1-test-x")


def test_check_boot_and_compiles():
    R.check_boot(G.GUARD_BLOCK + "print(1)\n")
    with pytest.raises(R.FwError):
        R.check_boot("import machine\n" + G.GUARD_BLOCK)
    R.check_compiles("main.py", "x = 1\n")
    with pytest.raises(R.FwError, match="compile"):
        R.check_compiles("main.py", "def (:\n")


def test_stage_refuses_a_boot_py_without_the_guard(tmp_path, badge):
    import make_manifest
    import shutil

    src = tmp_path / "src"
    shutil.copytree(os.path.join(REPO, "firmware", "badge"), src,
                    ignore=shutil.ignore_patterns("tests", "__pycache__"))
    os.makedirs(src / "tests" / "fixtures")
    (src / "boot.py").write_text("print('no guard')\n")
    make_manifest.build  # the tool itself refuses in check(); stage() refuses too
    out = tmp_path / "out"
    make_manifest.build("c1-test-x", str(out), src=str(src), commit="e" * 40, no_mpy=True)
    d = out / "builds" / "c1-test-x"
    with pytest.raises(make_manifest.BuildError, match="GUARD_BLOCK"):
        make_manifest.check(str(d))
    with pytest.raises(R.FwError, match="guard"):
        _stage((d / "manifest.json").read_bytes(), (d / "bundle.bin").read_bytes())
    assert G.pending() is None


def test_a_staged_build_swaps_in_and_rolls_back(build, badge):
    """End to end on the host: stage a real build over a fake 'old' badge,
    swap, two failed trial wakes, roll back."""
    man, mb, bundle = build
    old = {"/main.py": "old", "/boot.py": G.GUARD_BLOCK + "old", "/cal/x.mpy": "old cal",
           "/cal/version.json": json.dumps(INST), "/data/secrets.json": "{}"}
    for path, text in old.items():
        full = str(badge) + path
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            f.write(text)
    _stage(mb, bundle)
    resets = []
    G.boot(reset=lambda: resets.append(1), arm=lambda: None)
    assert G.read_json("/cal/version.json")["ref"] == "c1-test-x"
    assert G.boot(reset=lambda: resets.append(1), arm=lambda: None) == {"wake": "timer", "leds": False}
    G.boot(reset=lambda: resets.append(1), arm=lambda: None)
    G.boot(reset=lambda: resets.append(1), arm=lambda: None)
    assert len(resets) == 2
    assert G.read_json("/cal/version.json")["ref"] == "badge-1"
    with open(str(badge) + "/main.py") as f:
        assert f.read() == "old"
    assert not os.path.exists(str(badge) + "/data/fonts")  # added by the update, gone again
    with open(str(badge) + "/data/secrets.json") as f:
        assert f.read() == "{}"
    assert G.read_json(G.LAST)["result"] == "rolled_back"
