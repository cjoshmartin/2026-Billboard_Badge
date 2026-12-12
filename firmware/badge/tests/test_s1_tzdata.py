"""S1: cal/tzdata.json, the IANA name -> POSIX rule table, and its generator.

Regenerate (on a Mac or Linux box with a current /usr/share/zoneinfo):

    curl -sL https://raw.githubusercontent.com/nayarsystems/posix_tz_db/master/zones.json -o /tmp/zones.json
    python firmware/badge/tests/test_s1_tzdata.py /tmp/zones.json <posix_tz_db commit>

The zone list and the method are posix_tz_db's (MIT, notice kept in the file):
each rule is the POSIX footer of the zone's TZif file. The rules come from the
host's tzdata when it is newer (2026f on the Mac this was made on: BC, Alberta
and Manitoba stopped changing their clocks in 2026, Morocco moved to +00), and
each one is checked against Python's zoneinfo hour by hour through 2027 and
2028 with cal/tz.py, so a footer that doesn't describe the coming years (or a
stale posix_tz_db entry) is caught.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BADGE = os.path.dirname(HERE)
TZDATA = os.path.join(BADGE, "cal", "tzdata.json")
if BADGE not in sys.path:
    sys.path.insert(0, BADGE)

from cal import tz  # noqa: E402

# Names browsers (Intl.DateTimeFormat().resolvedOptions().timeZone) can report
# that posix_tz_db leaves out: ICU's older names, and new ones it doesn't have.
ALIASES = {
    "UTC": "Etc/UTC",
    "GMT": "Etc/GMT",
    "Etc/UCT": "Etc/UTC",
    "Etc/Universal": "Etc/UTC",
    "Etc/Zulu": "Etc/UTC",
    "Etc/Greenwich": "Etc/GMT",
    "Asia/Calcutta": "Asia/Kolkata",
    "Asia/Saigon": "Asia/Ho_Chi_Minh",
    "Asia/Katmandu": "Asia/Kathmandu",
    "Asia/Rangoon": "Asia/Yangon",
    "Asia/Ulan_Bator": "Asia/Ulaanbaatar",
    "Europe/Kyiv": "Europe/Kiev",
    "America/Buenos_Aires": "America/Argentina/Buenos_Aires",
    "America/Catamarca": "America/Argentina/Catamarca",
    "America/Cordoba": "America/Argentina/Cordoba",
    "America/Jujuy": "America/Argentina/Jujuy",
    "America/Mendoza": "America/Argentina/Mendoza",
    "America/Indianapolis": "America/Indiana/Indianapolis",
    "America/Louisville": "America/Kentucky/Louisville",
    "America/Ciudad_Juarez": None,  # new in tzdata 2022g: from the host
    "Pacific/Truk": "Pacific/Chuuk",
    "Pacific/Ponape": "Pacific/Pohnpei",
    "Pacific/Kanton": "Pacific/Enderbury",
    "Atlantic/Faeroe": "Atlantic/Faroe",
}

# One-off changes a POSIX rule can't hold: the table keeps the long-run rule.
KNOWN_ONE_OFFS = {
    # Cuba skipped the November 2026 fall-back: UTC-4 until 2027-11-07, then the
    # usual rule again. The badge is an hour off there until then.
    "America/Havana": (2027, 11, 8),
}

NOTICE = (
    "Generated from posix_tz_db (https://github.com/nayarsystems/posix_tz_db, "
    "zones.json; MIT License: Permission is hereby granted, free of charge, to any "
    "person obtaining a copy of this software and associated documentation files (the "
    "\"Software\"), to deal in the Software without restriction, including without "
    "limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, "
    "and/or sell copies of the Software, and to permit persons to whom the Software is "
    "furnished to do so, subject to the following conditions: The above copyright notice "
    "and this permission notice shall be included in all copies or substantial portions "
    "of the Software. THE SOFTWARE IS PROVIDED \"AS IS\", WITHOUT WARRANTY OF ANY KIND, "
    "EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, "
    "FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS "
    "OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN "
    "AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH "
    "THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.)"
)


def _footer(name):
    """The POSIX rule at the end of /usr/share/zoneinfo/<name> (TZif v2+), or None."""
    for base in ("/usr/share/zoneinfo", "/usr/lib/zoneinfo"):
        try:
            with open(os.path.join(base, name), "rb") as f:
                data = f.read()
        except OSError:
            continue
        if data[:4] == b"TZif" and data[4:5] in (b"2", b"3", b"4"):
            return data.rstrip(b"\n").rsplit(b"\n", 1)[-1].decode()
    return None


def _host_tzdata_version():
    try:
        with open("/usr/share/zoneinfo/+VERSION") as f:
            return f.read().strip()
    except OSError:
        return "unknown"


def mismatches(name, rule, start=(2026, 12, 1), end=(2029, 1, 1), step=3600):
    """Instants where cal/tz.py with `rule` disagrees with zoneinfo (first 3)."""
    import datetime as dt
    import zoneinfo

    try:
        z = zoneinfo.ZoneInfo(name)
    except Exception:
        return None
    t = tz.join(*start)
    stop = tz.join(*end)
    out = []
    while t < stop and len(out) < 3:
        want = int(dt.datetime.fromtimestamp(t, z).utcoffset().total_seconds())
        if tz.utc_offset(t, rule) != want:
            out.append((t, want, tz.utc_offset(t, rule)))
        t += step
    return out


def generate(zones_json, commit):
    with open(zones_json) as f:
        base = json.load(f)
    names = dict((k, k) for k in base)
    for alias, target in ALIASES.items():
        if alias not in base:
            names[alias] = target
    table = {}
    report = []
    for name in sorted(names):
        target = names[name]
        cands = []
        for c in (_footer(name), base.get(name), target and base.get(target)):
            if c and c not in cands:
                cands.append(c)
        pick = None
        for c in cands:
            tz.parse(c)
            if mismatches(name, c) == []:
                pick = c
                break
        if pick is None:
            report.append("%s: no candidate matches zoneinfo %r" % (name, cands))
            pick = cands[0] if cands else None
        elif base.get(name) and pick != base[name]:
            report.append("%s: %s (posix_tz_db had %s)" % (name, pick, base[name]))
        if pick:
            table[name] = pick
    doc = {
        "_notice": NOTICE,
        "_source": "posix_tz_db %s zone list + aliases; rules from tzdata %s, checked with zoneinfo 2026-12..2028"
        % (commit, _host_tzdata_version()),
    }
    doc.update(table)
    with open(TZDATA, "w") as f:
        json.dump(doc, f, separators=(",", ":"), sort_keys=False)
        f.write("\n")
    return table, report


# ---------------------------------------------------------------- tests


def _table():
    with open(TZDATA) as f:
        return json.load(f)


def test_tzdata_size_and_shape():
    size = os.path.getsize(TZDATA)
    assert size < 24 * 1024, size
    t = _table()
    assert "MIT License" in t["_notice"] and "posix_tz_db" in t["_notice"]
    zones = {k: v for k, v in t.items() if not k.startswith("_")}
    assert len(zones) > 450
    for name, rule in zones.items():
        tz.parse(rule)  # every rule parses


def test_tzdata_known_zones():
    t = _table()
    assert t["America/New_York"] == "EST5EDT,M3.2.0,M11.1.0"
    assert t["Europe/London"] == "GMT0BST,M3.5.0/1,M10.5.0"
    assert t["Asia/Kolkata"] == "IST-5:30"
    assert t["Asia/Calcutta"] == "IST-5:30"
    assert t["UTC"] == "UTC0"
    assert t["Australia/Lord_Howe"] == "<+1030>-10:30<+11>-11,M10.1.0,M4.1.0"


def test_posix_for():
    assert tz.posix_for("America/Los_Angeles") == "PST8PDT,M3.2.0,M11.1.0"
    assert tz.posix_for("Australia/Sydney") == "AEST-10AEDT,M10.1.0,M4.1.0/3"
    assert tz.posix_for("Nowhere/Atlantis") is None
    assert tz.posix_for("_notice") is None
    assert tz.posix_for("") is None
    assert tz.posix_for(None) is None
    assert tz.posix_for("Europe/London", path="/nonexistent/tzdata.json") is None


def test_portal_zone_list_is_covered():
    """Every zone W1's setup page offers (cal/portal/www/zones.txt) has a rule."""
    p = os.path.join(BADGE, "cal", "portal", "www", "zones.txt")
    if not os.path.exists(p):
        return
    t = _table()
    with open(p) as f:
        names = [l.strip() for l in f if l.strip() and not l.startswith("#")]
    assert names and [n for n in names if n not in t] == []


def test_every_zone_matches_zoneinfo_where_the_host_has_it():
    """The table against the host's zoneinfo, every 6 h of 2027 and 2028."""
    try:
        import zoneinfo  # noqa: F401
    except ImportError:
        return
    bad = []
    for name, rule in _table().items():
        if name.startswith("_"):
            continue
        start = KNOWN_ONE_OFFS.get(name, (2027, 1, 1))
        m = mismatches(name, rule, start=start, end=(2028, 12, 31), step=6 * 3600)
        if m:
            bad.append((name, rule, m[0]))
    assert not bad, bad[:10]


if __name__ == "__main__":
    table, report = generate(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "master")
    for line in report:
        print(line)
    print("%d zones, %d bytes -> %s" % (len(table), os.path.getsize(TZDATA), TZDATA))
