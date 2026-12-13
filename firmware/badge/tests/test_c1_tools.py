"""C1: tools/make_manifest.py, deploy.py's version.json, readlog's v3 lines."""

import json
import os

import pytest

import deploy
import fwguard
import make_manifest
import readlog


def test_build_matches_deploy_minus_fwguard(tmp_path):
    man = make_manifest.build("c1-test-x", str(tmp_path), commit="c" * 40, no_mpy=True)
    paths = [f["path"] for f in man["files"]]
    want = set(deploy.local_files()) - {"/fwguard.py"} | {"/cal/version.json"}
    assert set(paths) == want and paths == sorted(paths)
    assert all(fwguard.unit_of(p) for p in paths)
    assert man["bundle"]["size"] == sum(f["size"] for f in man["files"])
    make_manifest.check(str(tmp_path / "builds" / "c1-test-x"))


def test_check_catches_a_changed_byte(tmp_path):
    make_manifest.build("c1-test-x", str(tmp_path), commit="c" * 40, no_mpy=True)
    d = tmp_path / "builds" / "c1-test-x"
    b = bytearray((d / "bundle.bin").read_bytes())
    b[100] ^= 1
    (d / "bundle.bin").write_bytes(bytes(b))
    with pytest.raises(make_manifest.BuildError):
        make_manifest.check(str(d))


@pytest.mark.parametrize("ref", ["", "../x", "-x", "a b", "x" * 65])
def test_bad_refs(tmp_path, ref):
    with pytest.raises(make_manifest.BuildError):
        make_manifest.build(ref, str(tmp_path), commit="c" * 40, no_mpy=True)


def test_version_doc(tmp_path):
    doc = deploy.version_doc()
    assert set(doc) == {"v", "ref", "commit", "dirty", "source"} and doc["source"] == "usb"
    local = {}
    deploy.add_version(local, str(tmp_path))
    with open(local["/cal/version.json"]) as f:
        assert json.load(f)["commit"] == doc["commit"]


def test_readlog_reads_v1_v2_v3():
    v1 = "1,1797000000,timer,9000,none,4100,90,0,ok,ok,0,8000000,130000,2,4,1797018000"
    v2 = v1.replace("1,", "2,", 1) + ",ok,2600"
    v3 = v2.replace("2,", "3,", 1) + ",same,1400,badge-1"
    a, b, c = readlog.parse_wakes("\n".join([v1, v2, v3]))
    assert a["remote"] == "" and b["weather"] == "ok" and b["rm_ms"] is None
    assert (c["remote"], c["rm_ms"], c["fw"]) == ("same", 1400, "badge-1")


def test_no_tuple_startswith_in_badge_code():
    """MicroPython's str.startswith/endswith take one string, not a tuple (a
    board run of C1 caught one). The modules C1 adds must not use the tuple form."""
    import re

    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name in ("cal/remote.py", "fwguard.py"):
        with open(os.path.join(here, name)) as f:
            src = f.read()
        assert not re.search(r"(startswith|endswith)\(\(", src), name
