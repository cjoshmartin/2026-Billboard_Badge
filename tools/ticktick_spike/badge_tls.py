#!/usr/bin/env python3
"""Spike phase 4 (Q-10): can the badge call api.ticktick.com with a VERIFIED certificate?

STATUS: stub. Only ``extract-ca`` works yet. The board part is written and run
in phase 4, under the board lock (phases README, rule 5), on the calendar branch's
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


def cmd_board(_args):
    sys.exit("phase 4: not written yet (needs the board lock; see the docstring)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("extract-ca").set_defaults(fn=cmd_extract_ca)
    sub.add_parser("board").set_defaults(fn=cmd_board)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
