#!/usr/bin/env python3
"""Build a firmware update for the badge: a manifest and one bundle (C1).

    tools/make_manifest.py build --ref badge-2 --out _build      # from this checkout
    tools/make_manifest.py check _build/builds/badge-2           # re-hash a build

`build` takes exactly the files tools/deploy.py would copy (firmware/badge/
minus tests/, cal/**.py precompiled to .mpy with mpy-cross v6.3, the demo
tasks), adds /cal/version.json {"ref", "commit"} and leaves out fwguard.py
(only a USB deploy installs it). It writes

    <out>/builds/<ref>/manifest.json   {"v": 1, "ref", "commit", "built", "mpy",
                                        "bundle": {"path", "size", "sha256"},
                                        "files": [{"path", "size", "sha256"}, ...]}
    <out>/builds/<ref>/bundle.bin      every file, back to back, in manifest order

The badge (cal/remote.py) fetches both from the badge-builds branch over
verified TLS, checks each file's sha256 while it writes /upd/new/, and only
then lets fwguard.py swap them in. The GitHub workflow
.github/workflows/badge-build.yml runs `build` for every pushed tag and commits
builds/<tag>/ to the badge-builds branch.
"""

import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import deploy  # noqa: E402

sys.path.insert(0, deploy.SRC)
import fwguard  # noqa: E402

MAX_BUILD = 1024 * 1024  # a sanity cap: the whole firmware is ~0.4 MB


class BuildError(Exception):
    pass


def files_for(src, mpy_cross, tmp):
    """{badge path: local path} for a build (deploy.py's set, minus fwguard.py)."""
    local = deploy.local_files(src)
    if mpy_cross:
        local = deploy.precompile(local, mpy_cross, os.path.join(tmp, "mpy"))
    local.pop("/fwguard.py", None)
    bad = [p for p in local if fwguard.unit_of(p) is None]
    if bad:
        raise BuildError("these paths aren't in an update unit (fwguard.py DIR_UNITS/FILE_UNITS): %s"
                         % ", ".join(sorted(bad)))
    return local


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def build(ref, out, src=deploy.SRC, commit=None, mpy_cross=None, no_mpy=False, now=None):
    """Write builds/<ref>/manifest.json and bundle.bin under `out`. Returns the manifest."""
    if not ref or ".." in ref or ref.startswith(("/", "-")) or any(
            not (c.isalnum() or c in "._-/") for c in ref) or len(ref) > 64:
        raise BuildError("bad ref %r" % ref)
    if not no_mpy:
        mpy_cross = mpy_cross or deploy.find_mpy_cross()
        if not mpy_cross:
            raise BuildError("no mpy-cross emitting %s (pip install mpy-cross==1.24.1.post3, or --no-mpy)"
                             % deploy.MPY_VERSION)
    if commit is None:
        commit = subprocess.run(["git", "-C", src, "rev-parse", "HEAD"], capture_output=True,
                                text=True).stdout.strip()
    tmp = tempfile.mkdtemp(prefix="badge-build-")
    try:
        local = files_for(src, None if no_mpy else mpy_cross, tmp)
        ver = os.path.join(tmp, "version.json")
        with open(ver, "w") as f:
            json.dump({"v": 1, "ref": ref, "commit": commit, "dirty": False, "source": "github"}, f,
                      sort_keys=True)
        local["/cal/version.json"] = ver
        dest = os.path.join(out, "builds", ref)
        os.makedirs(dest, exist_ok=True)
        files, whole, total = [], hashlib.sha256(), 0
        with open(os.path.join(dest, "bundle.bin"), "wb") as bundle:
            for path in sorted(local):
                with open(local[path], "rb") as f:
                    data = f.read()
                files.append({"path": path, "size": len(data), "sha256": sha256_bytes(data)})
                bundle.write(data)
                whole.update(data)
                total += len(data)
        if total > MAX_BUILD:
            raise BuildError("build is %d bytes, over the %d cap" % (total, MAX_BUILD))
        man = {
            "v": 1, "ref": ref, "commit": commit,
            "built": (now or datetime.datetime.now(datetime.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "mpy": None if no_mpy else deploy.MPY_VERSION,
            "bundle": {"path": "bundle.bin", "size": total, "sha256": whole.hexdigest()},
            "files": files,
        }
        with open(os.path.join(dest, "manifest.json"), "w") as f:
            json.dump(man, f, indent=1, sort_keys=True)
            f.write("\n")
        return man
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def check(build_dir):
    """Re-hash a build directory against its manifest. Returns the manifest."""
    with open(os.path.join(build_dir, "manifest.json")) as f:
        man = json.load(f)
    with open(os.path.join(build_dir, "bundle.bin"), "rb") as f:
        data = f.read()
    if len(data) != man["bundle"]["size"] or sha256_bytes(data) != man["bundle"]["sha256"]:
        raise BuildError("bundle.bin doesn't match the manifest")
    off = 0
    for e in man["files"]:
        chunk = data[off:off + e["size"]]
        if sha256_bytes(chunk) != e["sha256"]:
            raise BuildError("%s doesn't match" % e["path"])
        if fwguard.unit_of(e["path"]) is None:
            raise BuildError("%s isn't in an update unit" % e["path"])
        off += e["size"]
    if off != len(data):
        raise BuildError("bundle.bin has extra bytes")
    boot = next(e for e in man["files"] if e["path"] == "/boot.py")
    off = 0
    for e in man["files"]:
        if e is boot:
            if not data[off:off + e["size"]].decode().startswith(fwguard.GUARD_BLOCK):
                raise BuildError("boot.py doesn't start with fwguard.GUARD_BLOCK")
        off += e["size"]
    return man


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="write builds/<ref>/manifest.json and bundle.bin")
    b.add_argument("--ref", required=True, help="the tag (or sha) the firmware line will name")
    b.add_argument("--out", required=True)
    b.add_argument("--src", default=deploy.SRC, help="the firmware/badge directory to build")
    b.add_argument("--commit", help="default: git rev-parse HEAD in --src")
    b.add_argument("--no-mpy", action="store_true", help="ship /cal as .py source")
    c = sub.add_parser("check", help="re-hash a build directory")
    c.add_argument("dir")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "build":
            man = build(args.ref, args.out, src=args.src, commit=args.commit, no_mpy=args.no_mpy)
            print("built %s (%s): %d files, %d bytes" % (man["ref"], man["commit"][:12], len(man["files"]),
                                                         man["bundle"]["size"]))
        else:
            man = check(args.dir)
            print("ok: %s, %d files, %d bytes" % (man["ref"], len(man["files"]), man["bundle"]["size"]))
        return 0
    except BuildError as e:
        print("make_manifest.py: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
