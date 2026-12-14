"""C1: fwguard.py, the swap, trial and rollback, with a power cut at every step."""

import json
import os

import pytest

import fwguard as G

OLD = {"/cal/a.mpy": "old a", "/cal/sub/b.mpy": "old b", "/cal/version.json": '{"ref": "v1"}',
       "/main.py": "old main", "/boot.py": G.GUARD_BLOCK + "old boot", "/lib/epd.py": "old epd"}
NEW = {"/cal/a.mpy": "new a", "/cal/c.mpy": "new c", "/cal/version.json": '{"ref": "v2"}',
       "/main.py": "new main", "/boot.py": G.GUARD_BLOCK + "new boot", "/lib/epd.py": "new epd",
       "/data/fonts/x.bin": "new font"}
RUNTIME = {"/data/config.json": "{}", "/data/secrets.json": '{"wifi": []}'}
UNITS = ["/boot.py", "/cal", "/data/fonts", "/lib", "/main.py"]


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "ROOT", str(tmp_path))
    monkeypatch.setattr(G, "CUT", None)
    monkeypatch.setattr(G, "_ops", 0)
    put(tmp_path, OLD)
    put(tmp_path, RUNTIME)
    return tmp_path


def put(base, files, prefix=""):
    for path, text in files.items():
        full = str(base) + prefix + path
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            f.write(text)


def tree(base, sub=""):
    """{path: text} of every file under base+sub (paths relative to base+sub)."""
    out = {}
    top = str(base) + sub
    for d, _, files in os.walk(top):
        for f in files:
            full = os.path.join(d, f)
            out["/" + os.path.relpath(full, top)] = open(full).read()
    return out


def live(base):
    return {k: v for k, v in tree(base).items() if not k.startswith("/upd/")}


def stage(base, carry=None):
    put(base, NEW, "/upd/new")
    G.write_json(G.STATE, {"v": 1, "phase": "staged", "ref": "v2", "commit": "abc", "units": UNITS,
                           "from": {"ref": "v1"}, "carry": carry})


class Resets:
    def __init__(self):
        self.n = 0

    def __call__(self):
        self.n += 1


def test_unit_of():
    assert G.unit_of("/cal/x.mpy") == "/cal"
    assert G.unit_of("/cal/portal/www/a.css") == "/cal"
    assert G.unit_of("/data/fonts/f.bin") == "/data/fonts"
    assert G.unit_of("/main.py") == "/main.py"
    for bad in ("/data/secrets.json", "/data/config.json", "/fwguard.py", "/cal", "/cal/", "cal/x",
                "/cal/../data/secrets.json", "/cal//x", "/upd/state.json", "/other.py", None, 3):
        assert G.unit_of(bad) is None, bad


def test_guard_block_is_first_in_boot_py():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(here, "boot.py")) as f:
        assert f.read().startswith(G.GUARD_BLOCK)
    compile(G.GUARD_BLOCK, "guard", "exec")


def test_no_state_does_nothing(root):
    r = Resets()
    assert G.boot(reset=r) is None and r.n == 0
    assert live(root) == {**OLD, **RUNTIME}


def test_swap_then_trial_then_confirm(root):
    stage(root, carry={"wake": "timer", "leds": False})
    r = Resets()
    assert G.boot(reset=r, arm=lambda: None) is None
    assert r.n == 1  # swapped, then a reset so the new boot.py runs
    assert live(root) == {**NEW, **RUNTIME}  # /cal/sub/b.mpy gone with the old /cal
    assert tree(root, "/upd/prev") == OLD
    assert not os.path.exists(str(root) + "/upd/new")
    st = G.read_json(G.STATE)
    assert st["phase"] == "trial" and st["tries"] == 0 and st["fresh"] == ["/data/fonts"]
    assert G.read_json(G.LAST)["result"] == "installed"
    armed = []
    assert G.boot(reset=r, arm=lambda: armed.append(1)) == {"wake": "timer", "leds": False}
    assert armed == [1] and G.read_json(G.STATE)["tries"] == 1
    assert G.confirm() == "v2"
    assert G.pending() is None and G.read_json(G.LAST)["result"] == "ok"
    assert G.confirm() is None
    assert G.boot(reset=r) is None and r.n == 1
    assert live(root) == {**NEW, **RUNTIME}


def test_rollback_after_two_failed_wakes(root):
    stage(root)
    r = Resets()
    G.boot(reset=r, arm=lambda: None)  # swap
    G.boot(reset=r, arm=lambda: None)  # trial wake 1: never confirms
    G.boot(reset=r, arm=lambda: None)  # trial wake 2: never confirms
    assert live(root) == {**NEW, **RUNTIME} and r.n == 1
    G.boot(reset=r, arm=lambda: None)  # 3rd boot: roll back
    assert r.n == 2
    assert live(root) == {**OLD, **RUNTIME}
    assert G.pending() == "done"
    G.boot(reset=r, arm=lambda: None)  # the old version's first boot: the journal goes
    assert G.pending() is None and r.n == 2
    last = G.read_json(G.LAST)
    assert last["result"] == "rolled_back" and last["ref"] == "v2" and last["tries"] == 2
    assert not os.path.exists(str(root) + "/upd/bad")


def test_tool_resets_dont_count(root):
    stage(root)
    G.boot(reset=Resets(), arm=lambda: None)
    put(root, {"/data/dev_skip_main": ""})
    for _ in range(5):
        G.boot(reset=Resets(), arm=lambda: None)
    assert G.read_json(G.STATE)["tries"] == 0


def test_stay_awake_doesnt_arm_the_watchdog(root):
    stage(root)
    G.boot(reset=Resets(), arm=lambda: None)
    put(root, {"/data/dev.json": '{"stay_awake": true}'})
    armed = []
    G.boot(reset=Resets(), arm=lambda: armed.append(1))
    assert armed == []


def test_unreadable_state_is_set_aside(root):
    put(root, {"/upd/state.json": "{not json"})
    assert G.boot(reset=Resets()) is None
    assert not os.path.exists(str(root) + "/upd/state.json")
    assert os.path.exists(str(root) + "/upd/state.bad")
    assert live(root) == {**OLD, **RUNTIME}


@pytest.mark.parametrize("confirm", [True, False])
def test_power_cut_at_every_step(tmp_path, monkeypatch, confirm):
    """Cut the power before each filesystem change of the swap (and of the
    rollback): whatever happens, the badge ends with exactly the old or exactly
    the new files, and the runtime files are untouched."""
    monkeypatch.setattr(G, "CUT", None)
    n = 0

    def fresh(i):
        base = tmp_path / ("r%d" % i)
        base.mkdir()
        monkeypatch.setattr(G, "ROOT", str(base))
        put(base, OLD)
        put(base, RUNTIME)
        return base

    # count the steps of a full swap + (no confirm) rollback
    base = fresh(0)
    stage(base)
    G._ops = 0
    G.boot(reset=lambda: None, arm=lambda: None)
    swap_ops = G._ops
    for _ in range(3):
        G.boot(reset=lambda: None, arm=lambda: None)
    total_ops = G._ops
    assert live(base) == {**OLD, **RUNTIME}
    assert swap_ops > 10 and total_ops > swap_ops

    for cut in range(1, total_ops + 1):
        base = fresh(cut)
        stage(base)
        G._ops = 0
        G.CUT = cut
        try:
            G.boot(reset=lambda: None, arm=lambda: None)
            for _ in range(3):
                if confirm and G.pending() == "trial":
                    G.CUT = None
                    G.confirm()
                    break
                G.boot(reset=lambda: None, arm=lambda: None)
        except G.PowerCut:
            n += 1
        G.CUT = None
        for _ in range(6):  # power back: keep booting until nothing is pending
            if G.pending() is None:
                break
            G.boot(reset=lambda: None, arm=lambda: None)
            if confirm and G.pending() == "trial":
                G.confirm()
        got = live(base)
        assert got in ({**OLD, **RUNTIME}, {**NEW, **RUNTIME}), (cut, sorted(got))
        if confirm and cut > swap_ops:
            assert got == {**NEW, **RUNTIME}
        assert G.pending() is None
    assert n > 10
