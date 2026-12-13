#!/usr/bin/env python3
"""Spike phase 4 (Q-10): can the badge call api.ticktick.com with a VERIFIED certificate?

STATUS: ``extract-ca`` and ``board`` (runs board_tls_check.py on the badge). Run
``board`` in phase 4, under the board lock (phases README, rule 5), on the calendar branch's
firmware (MicroPython 1.24.1, lv_micropython 44aa2b1).

  badge_tls.py extract-ca     copy the candidate root CAs from macOS's system
                              roots into certs/ as DER (public certificates)

Phase 4 plan (spike plan §5):
  1. ``tools/badge.py lock``; ``put`` the CA files and a small board script.
  2. On the badge: ``cal.wifi.join()``, then ``cal.clock.sync()`` (TLS needs the date).
  3. GET https://api.ticktick.com/open/v1/project with the token, three ways:
     a. no verification (baseline), b. ``ssl.SSLContext(PROTOCOL_TLS_CLIENT)`` with
     ``verify_mode = CERT_REQUIRED`` + ``load_verify_locations(cadata=<root DER>)`` +
     ``server_hostname``, c. the same with a WRONG root (ISRG Root X1): must fail.
  4. Record time to first byte, total time, ``gc.mem_free()`` and
     ``esp32.idf_heap_info(esp32.HEAP_DATA)`` (internal RAM) before, at the minimum
     and after. The token goes to the board in a temp file, never in the script or
     the log, and is removed afterwards.

What the server sends (checked from the Mac with openssl, 2026-12-13): leaf
``*.ticktick.com`` <- Sectigo Public Server Authentication CA DV R36 <- Sectigo
Public Server Authentication Root R46 (cross-signed by USERTrust RSA Certification
Authority) <- USERTrust RSA (self-signed). TLS 1.2, ECDHE-RSA-AES128-GCM-SHA256,
4096-bit RSA server key. Candidate pins: USERTrust RSA (expires 2038) and/or
Sectigo R46 (expires 2046).
"""

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CERTS = HERE / "certs"
SYSTEM_ROOTS = "/System/Library/Keychains/SystemRootCertificates.keychain"
CAS = {
    "usertrust_rsa.der": ("USERTrust RSA Certification Authority",
                          "E793C9B02FD8AA13E21C31228ACCB08119643B749C898964B1746D46C3D4CBD2"),
    "sectigo_r46.der": ("Sectigo Public Server Authentication Root R46",
                        "7BB647A62AEEAC88BF257AA522D01FFEA395E0AB45C73F93F65654EC38F25A06"),
    "wrong_isrg_x1.der": ("ISRG Root X1",  # the "wrong root" for the rejection test
                          "96BCEC06264976F37460779ACF28C5A7CFE8A3C0AAE11A8FFCEE05C0BDDF08C6"),
}


def pem_to_der(pem):
    import base64
    body = "".join(l for l in pem.splitlines() if l and not l.startswith("-----"))
    return base64.b64decode(body)


def cmd_extract_ca(_args):
    CERTS.mkdir(exist_ok=True)
    for name, (label, sha) in CAS.items():
        pem = subprocess.run(["security", "find-certificate", "-c", label, "-p", SYSTEM_ROOTS],
                             capture_output=True, text=True, check=True).stdout
        der = pem_to_der(pem.split("-----END CERTIFICATE-----")[0] + "-----END CERTIFICATE-----")
        got = hashlib.sha256(der).hexdigest().upper()
        if got != sha:
            sys.exit("%s: SHA-256 %s does not match the pinned %s" % (label, got, sha))
        (CERTS / name).write_bytes(der)
        print("%-20s %5d bytes  %s  sha256 ok" % (name, len(der), label))


def badge(*argv, capture=False, timeout=None):
    cmd = [sys.executable, str(HERE.parents[1] / "tools" / "badge.py"), *argv]
    env = dict(os.environ, BADGE_WHO=os.environ.get("BADGE_WHO", "t0"))
    r = subprocess.run(cmd, capture_output=capture, text=True, env=env, timeout=timeout)
    if r.returncode != 0:
        raise SystemExit("badge.py %s failed (%s)%s" % (argv[0], r.returncode,
                                                       (": " + r.stderr[-300:]) if capture else ""))
    return r.stdout if capture else ""


def cmd_board(args):
    """Phase 4. Needs our board lock first: tools/badge.py --who t0 lock --minutes 20."""
    sys.path.insert(0, str(HERE))
    import json
    import tempfile
    import common as c
    env = c.load_env()
    which = "badge" if env.get("TICKTICK_BADGE_ACCESS_TOKEN") and not args.spike_token else "oauth"
    tok = c.token(env, which)
    before = badge("ls", "/data", capture=True)
    remote = {"usertrust_rsa.der": "/data/tt_usertrust_rsa.der", "sectigo_r46.der": "/data/tt_sectigo_r46.der",
              "wrong_isrg_x1.der": "/data/tt_wrong_isrg_x1.der"}
    for name, dest in remote.items():
        badge("put", str(CERTS / name), dest, capture=True)
    fd, tmp = tempfile.mkstemp(prefix="tt_", suffix=".txt")
    try:
        os.write(fd, tok.encode())
        os.close(fd)
        badge("put", tmp, "/data/tt_spike_token.txt", capture=True)
    finally:
        os.remove(tmp)
    try:
        out = subprocess.run([sys.executable, str(HERE.parents[1] / "tools" / "badge.py"), "run",
                              str(HERE / "board_tls_check.py"), "--timeout", "90"],
                             capture_output=True, text=True, env=dict(os.environ, BADGE_WHO="t0"))
        text = out.stdout + out.stderr
        if tok in text:
            raise SystemExit("token appeared in the board output: not saving it")
        (c.RAW / "board-run.txt").write_text(text)
        rows = []
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("{"):
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
        c.write_json(c.FINDINGS / "board-tls.json", {"token": which, "rows": rows})
        for r in rows:
            print(json.dumps(r))
        if out.returncode:
            print("board run exit %s; tail:\n%s" % (out.returncode, text[-800:]))
    finally:
        badge("rm", "/data/tt_spike_token.txt", *remote.values(), capture=True)
        after = badge("ls", "/data", capture=True)
        print("/data listing unchanged:", before == after)
        if before != after:
            print("before:\n" + before + "\nafter:\n" + after)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("extract-ca").set_defaults(fn=cmd_extract_ca)
    p = sub.add_parser("board")
    p.add_argument("--spike-token", action="store_true", help="use the spike's token, not the badge's")
    p.set_defaults(fn=cmd_board)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
