#!/usr/bin/env python3
"""Copy firmware/badge/ to the badge (only files whose sha256 differs), then reset.

    tools/deploy.py --who p0               # changed files only, then reset
    tools/deploy.py --who p0 --full        # wipe /cal and /apps (and old app data) first
    tools/deploy.py --who p0 --dry-run     # say what would change
    tools/deploy.py --who p0 --no-reset    # leave the board at the REPL
    tools/deploy.py --who p0 --follow 40   # after the reset, print the boot log
    tools/deploy.py --who p0 --no-mpy      # copy cal/*.py as source (no precompiling)

Needs your board lock (tools/badge.py lock). Never copies tests/, except the
demo-task fixtures, which go to /cal/demo/ for cal/source_demo.py. Never
touches runtime files in /data (config.json, secrets.json, dev.json,
dev_wifi.json, tasks.json, log.txt, last_frame.bin, hwconf): they aren't in
the repo. Files in /cal and /lib that the repo doesn't have are removed, so
the board matches the branch you deploy from.

Precompiled /cal (X1): every cal/**/*.py goes to the badge as a .mpy made by
mpy-cross from the same lv_micropython tree as the firmware (bytecode only,
mpy v6.3), so a wake doesn't spend ~2.5 s compiling. The .py files are then
removed from /cal (MicroPython imports a .py before a .mpy). main.py, boot.py
and lib/ (viper code) stay source. Without mpy-cross it falls back to .py and
says so. Tracebacks keep file names and line numbers.

Version (C1): /cal/version.json says what's installed ({"ref", "commit",
"dirty"}: the tag at HEAD if the tree is clean, else the short sha), so the
remote file's firmware line can tell whether an update is needed. A USB
deploy also clears /upd/ (cal/remote.py and fwguard.py's update state): what
you deploy is what runs, with nothing to roll back to.
"""

import argparse
import fnmatch
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import badge  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "firmware", "badge")

SKIP_DIRS = {"tests", "__pycache__", ".pytest_cache"}
SKIP_FILES = ("*.pyc", ".DS_Store", "*.swp", "*~")
EXTRA = [("tests/fixtures", "tasks_*.json", "/cal/demo")]
PRUNE_DIRS = ("/cal", "/lib")  # the repo owns everything in these
# Left on the board by the app switcher and its apps (removed in P0, D-21)
MPY_DIRS = ("/cal/",)  # precompiled to .mpy (bytecode); lib/ has viper code, left alone
MPY_VERSION = "mpy v6.3"  # the firmware's sys.implementation._mpy == 774
OBSOLETE = ("/apps", "/data/gallery", "/data/graphics", "/data/schedule.csv",
            "/data/app_list", "/data/user_apps.py")


def local_files(src=SRC):
    """{remote path: local path} for everything that goes on the badge."""
    out = {}
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for f in sorted(files):
            if any(fnmatch.fnmatch(f, pat) for pat in SKIP_FILES):
                continue
            remote = "/" + (f if rel == "." else rel.replace(os.sep, "/") + "/" + f)
            out[remote] = os.path.join(root, f)
    for sub, pat, dest in EXTRA:
        d = os.path.join(src, sub)
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if fnmatch.fnmatch(f, pat):
                out[dest + "/" + f] = os.path.join(d, f)
    return out


def find_mpy_cross():
    """mpy-cross built from the firmware's own lv_micropython tree, or None."""
    cands = [os.environ.get("MPY_CROSS")]
    for root in (REPO, os.path.dirname(os.path.dirname(REPO))):  # a worktree -> the calendar checkout
        cands.append(os.path.join(root, "firmware/sim/lv_micropython/mpy-cross/build/mpy-cross"))
    cands.append(shutil.which("mpy-cross"))
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            try:
                v = subprocess.run([c, "--version"], capture_output=True, text=True, timeout=10).stdout
            except (OSError, subprocess.SubprocessError):
                continue
            if MPY_VERSION in v:
                return c
    return None


def precompile(local, mpy_cross, out_dir):
    """Replace /cal/**.py in `local` with .mpy files compiled into out_dir."""
    out = {}
    for remote, lp in local.items():
        if remote.endswith(".py") and remote.startswith(MPY_DIRS):
            rm = remote[:-3] + ".mpy"
            dst = os.path.join(out_dir, rm.lstrip("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            subprocess.run([mpy_cross, "-s", remote.lstrip("/"), "-o", dst, lp], check=True,
                           capture_output=True, timeout=60)
            out[rm] = dst
        else:
            out[remote] = lp
    return out


def git(*args):
    try:
        return subprocess.run(["git", "-C", REPO] + list(args), capture_output=True, text=True,
                              timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def version_doc():
    """/cal/version.json for a deploy from this checkout (C1)."""
    commit = git("rev-parse", "HEAD")
    dirty = bool(git("status", "--porcelain", "--", "firmware/badge"))
    tags = [t for t in git("tag", "--points-at", "HEAD").split() if t]
    tags.sort(key=lambda t: (not t.startswith("badge-"), t))  # a release tag first
    if tags and not dirty:
        ref = tags[0]
    else:
        ref = (commit[:12] or "unknown") + ("-dirty" if dirty else "")
    return {"v": 1, "ref": ref, "commit": commit, "dirty": dirty, "source": "usb"}


def add_version(local, out_dir):
    """Put /cal/version.json in the files to copy."""
    import json

    os.makedirs(os.path.join(out_dir, "cal"), exist_ok=True)
    path = os.path.join(out_dir, "cal", "version.json")
    doc = version_doc()
    with open(path, "w") as f:
        json.dump(doc, f, sort_keys=True)
    local["/cal/version.json"] = path
    return doc


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def plan(local, remote_hashes, remote_files):
    """(to_copy, to_remove): what makes the board match `local`."""
    copy = [r for r, lp in sorted(local.items()) if remote_hashes.get(r) != sha256_file(lp)]
    remove = [p for p in sorted(remote_files)
              if p.startswith(tuple(d + "/" for d in PRUNE_DIRS)) and p not in local]
    return copy, remove


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--who", default=os.environ.get("BADGE_WHO"))
    ap.add_argument("--port")
    ap.add_argument("--full", action="store_true", help="wipe /cal and /apps and old app data first")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-reset", action="store_true")
    ap.add_argument("--follow", type=float, default=0, help="print the boot log for up to N s")
    ap.add_argument("--no-mpy", action="store_true", help="copy cal/*.py as source, not precompiled")
    args = ap.parse_args(argv)
    try:
        badge.require_lock(args.who)
        local = local_files()
        if not args.no_mpy:
            mc = find_mpy_cross()
            if mc:
                local = precompile(local, mc, tempfile.mkdtemp(prefix="deploy-mpy-"))
                print("precompiled /cal with", mc)
            else:
                print("no mpy-cross (%s): copying /cal as .py" % MPY_VERSION)
        ver = add_version(local, tempfile.mkdtemp(prefix="deploy-ver-"))
        print("version", ver["ref"], ver["commit"][:12], "(dirty)" if ver["dirty"] else "")
        t0 = time.time()
        with badge.Board(args.port) as b:
            b.enter_raw()
            if args.full and not args.dry_run:
                for p in ("/cal",) + OBSOLETE:
                    try:
                        b.fs_rm(p, recursive=True)
                        print("wiped", p)
                    except badge.BadgeError:
                        pass
            if not args.dry_run:
                try:
                    b.fs_rm("/upd", recursive=True)  # C1: a USB deploy ends any remote update
                    print("cleared /upd")
                except badge.BadgeError:
                    pass
            walked = b.fs_walk("/")
            remote_files = {p for p, size in walked if size >= 0}
            hashes = b.fs_hashes(sorted(set(local) & remote_files))
            copy, remove = plan(local, hashes, remote_files)
            if args.full:
                remove += [p for p in OBSOLETE if p in remote_files or p in {q for q, s in walked}]
            for p in remove:
                print(("would remove " if args.dry_run else "remove ") + p)
                if not args.dry_run:
                    b.fs_rm(p, recursive=True)
            total = 0
            for r in copy:
                with open(local[r], "rb") as f:
                    data = f.read()
                total += len(data)
                print(("would copy " if args.dry_run else "copy ") + r + " (%d bytes)" % len(data))
                if not args.dry_run:
                    b.fs_write(r, data)
            print("%d to copy (%d bytes), %d to remove, %d unchanged, %.1f s"
                  % (len(copy), total, len(remove), len(local) - len(copy), time.time() - t0))
            if args.dry_run or args.no_reset:
                return 0
            before = badge.log_size(b)
            b.hard_reset(wait=True, interrupt=False)
            if args.follow:
                seen = badge.follow_boot(b, args.follow, log_from=before)
                print("\n[deploy.py] the REPL answered" if seen else "\n[deploy.py] no REPL prompt yet")
            else:
                print("reset")
        return 0
    except badge.BadgeError as e:
        print("deploy.py: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
