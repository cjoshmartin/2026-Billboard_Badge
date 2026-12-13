"""X1: tools/deploy.py precompiles /cal to .mpy (I1's follow-up: ~2.5 s of
every wake went on compiling .py files)."""

import os

import pytest

import deploy

MC = deploy.find_mpy_cross()
needs_mc = pytest.mark.skipif(MC is None, reason="no mpy-cross v6.3 (build firmware/sim/lv_micropython)")


@needs_mc
def test_cal_goes_as_mpy_the_rest_as_is(tmp_path):
    local = deploy.local_files()
    out = deploy.precompile(local, MC, str(tmp_path))
    assert "/cal/weather.mpy" in out and "/cal/weather.py" not in out
    assert "/cal/screens/metrics.mpy" in out and "/cal/portal/www/page.html" in out
    assert "/main.py" in out and "/boot.py" in out and "/lib/epd.py" in out  # stay source
    assert not [r for r in out if r.startswith("/cal/") and r.endswith(".py")]
    with open(out["/cal/weather.mpy"], "rb") as f:
        head = f.read(4)
    assert head[0:1] == b"M" and head[1] == 6  # mpy v6, bytecode (no arch)


@needs_mc
def test_board_py_files_in_cal_are_pruned(tmp_path):
    out = deploy.precompile(deploy.local_files(), MC, str(tmp_path))
    remote = {"/cal/weather.py", "/cal/weather.mpy", "/main.py", "/data/config.json"}
    copy, remove = deploy.plan(out, {}, remote)
    assert "/cal/weather.py" in remove and "/data/config.json" not in remove and "/main.py" not in remove
    assert "/cal/weather.mpy" in copy


@needs_mc
def test_output_is_deterministic(tmp_path):
    a = deploy.precompile(deploy.local_files(), MC, str(tmp_path / "a"))
    b = deploy.precompile(deploy.local_files(), MC, str(tmp_path / "b"))
    assert all(deploy.sha256_file(a[k]) == deploy.sha256_file(b[k]) for k in a if k.endswith(".mpy"))


def test_without_mpy_cross_it_finds_none(monkeypatch):
    monkeypatch.setenv("MPY_CROSS", "/nonexistent")
    monkeypatch.setattr(deploy, "REPO", "/nonexistent/repo")
    monkeypatch.setattr(deploy.shutil, "which", lambda name: None)
    assert deploy.find_mpy_cross() is None
