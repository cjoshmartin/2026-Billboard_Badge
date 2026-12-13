#!/usr/bin/env python3
"""X1: the weather calls, live from the Mac, through cal/weather.py's own code
(https_get, the parsers, box()). Not a pytest file (it needs the internet).

    python firmware/badge/tests/x1_live.py            # IP guess, then the forecast in F and C
    python firmware/badge/tests/x1_live.py --city "Paris, Texas"

Prints the parsed C-8 documents, the box line, and each call's size and time.
Prints only the location fields of the IP answer (never the address).
"""

import argparse
import json
import os
import sys
import time

BADGE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BADGE)

from cal import weather as W  # noqa: E402
from cal.screens import layout  # noqa: E402,F401  (box() imports it)

CALLS = []


def timed_get(host, path):
    t0 = time.monotonic()
    status, body = W.https_get(host, path)
    CALLS.append((host, path.split("?")[0], status, len(body), round((time.monotonic() - t0) * 1000)))
    return status, body


def local_perth(epoch):
    t = time.gmtime(epoch + 8 * 3600)  # Australia/Perth, no DST
    return (t.tm_year, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_wday)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--city", help="geocode this instead of guessing from the IP")
    a = ap.parse_args()
    now = int(time.time())
    if a.city:
        p = W.geocode(a.city, timed_get)
        src = "typed"
    else:
        p = W.locate(timed_get)
        src = "ip"
        try:
            g = W.geocode(p["city"], timed_get)
            print("geocode of the guessed city: %s (%.4f, %.4f)" % (g["label"], g["lat"], g["lon"]))
        except W.WeatherError as e:
            print("geocode of the guessed city failed:", e)
    print("place (%s): %s" % (src, json.dumps({k: p[k] for k in ("city", "region", "country", "lat", "lon")})))
    for unit in ("F", "C"):
        cfg = {"city": p["city"], "lat": p["lat"], "lon": p["lon"], "city_source": src, "temp_unit": unit}
        doc = W.fetch(cfg, now, timed_get)
        print("weather.json (%s): %s" % (unit, json.dumps(doc)))
        print("box (%s): %s" % (unit, W.box_line(W.box(doc, cfg, now, local_perth))))
    print("calls:")
    for host, path, status, size, ms in CALLS:
        print("  %-30s %-14s HTTP %d  %5d B  %4d ms" % (host, path, status, size, ms))


if __name__ == "__main__":
    main()
