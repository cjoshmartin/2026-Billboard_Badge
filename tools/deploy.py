#!/usr/bin/env python3
"""Copy firmware/badge/ to the badge (only files whose sha256 differs), then reset.

    tools/deploy.py --who p0               # changed files only, then reset
    tools/deploy.py --who p0 --full        # wipe /cal and /apps (and old app data) first
    tools/deploy.py --who p0 --dry-run     # say what would change
    tools/deploy.py --who p0 --no-reset    # leave the board at the REPL
    tools/deploy.py --who p0 --follow 40   # after the reset, print the boot log

Needs your board lock (tools/badge.py lock). Never copies tests/, except the
demo-task fixtures, which go to /cal/demo/ for cal/source_demo.py. Never
touches runtime files in /data (config.json, secrets.json, dev.json,
dev_wifi.json, tasks.json, log.txt, last_frame.bin, hwconf): they aren't in
the repo. Files in /cal and /lib that the repo doesn't have are removed, so
the board matches the branch you deploy from.
"""

import argparse
import fnmatch
import hashlib
import os
import sys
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
    args = ap.parse_args(argv)
    try:
        badge.require_lock(args.who)
        local = local_files()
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
