#!/usr/bin/env python3
"""Collect the numbers the .scad files echo (CASE_INFO, BUTTON, DOCK_INFO) into one JSON file.

    openscad -o build/info.echo wall_dock.scad -D 'dock_part="none"'
    python tools/case_info.py build/info.echo build/case_info.json

The checks read build/case_info.json, so they always use the model's own values.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys


def main() -> int:
    src, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    out = {"buttons": []}
    for line in src.read_text().splitlines():
        m = re.match(r'ECHO: "(\w+)=(.*)"$', line.strip())
        if not m:
            continue
        key, body = m.group(1), m.group(2).replace('\\"', '"')
        val = json.loads(body)
        if key == "CASE_INFO":
            out["case"] = val
        elif key == "BUTTON":
            out["buttons"].append(val)
        elif key == "DOCK_INFO":
            out["dock"] = val
    if "case" not in out:
        print(f"case_info: no CASE_INFO in {src}", file=sys.stderr)
        return 1
    dst.write_text(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
