"""Weather under the calendar (X1, D-43, D-44): contract C-8.

One wake, Wi-Fi up, after the tasks fetch (main.py):

    from cal import weather
    res = weather.update(cfg, now)      # never raises; res["doc"] is C-8 or None

  1. Where: a city Josh typed on the setup page (config city_source "typed")
     is looked up once with Open-Meteo's geocoder (geocode()). With no city
     saved, the badge guesses once from its public IP (locate(): ipwho.is,
     then ipinfo.io). Either way city, lat and lon go into config.json; a
     typed city is never overwritten by the IP guess.
  2. The forecast: Open-Meteo (fetch()) -> /data/weather.json.
  A failure keeps the last weather.json (it's "stale": its fetched_at is older
  than this wake) and never fails the wake.

Networking is plain HTTP/1.0 over TLS on a socket (no chunked bodies, read to
the close, at most MAX_RESPONSE bytes). Certificates aren't verified: the
data is public, nothing secret is sent, and pinned roots would break the box
whenever a provider changes CA (X1 handoff).

Pure parts (paths, parse_*, box()) run on CPython for the host tests;
https_get() runs on both (tests/x1_live.py uses it from the Mac).
"""

import json

from cal import contracts as C

UA = "calendar-badge/1.0 (+open-meteo)"
TIMEOUT_S = 10
MAX_RESPONSE = 16 * 1024

FORECAST_HOST = "api.open-meteo.com"
GEOCODE_HOST = "geocoding-api.open-meteo.com"
# The IP lookup: free, HTTPS, no key. ipwho.is first (1000 a day per address,
# fields= keeps it ~200 B); ipinfo.io's keyless /json as the fallback.
IPWHO_HOST = "ipwho.is"
IPWHO_PATH = "/?fields=success,message,city,region,country,country_code,latitude,longitude"
IPINFO_HOST = "ipinfo.io"
IPINFO_PATH = "/json"

LOC_PATH = "/data/weather_loc.json"  # the last geocode answer (runtime, not a contract)
DASH = "—"  # shown for a value we don't have (runtime fonts have it)
DAY_S = 86400


class WeatherError(Exception):
    """A lookup or fetch failed (network, HTTP status, bad JSON): try next wake."""


class NotFound(WeatherError):
    """The geocoder doesn't know the city (don't ask again for the same name)."""


# ---------------------------------------------------------------- small helpers (pure)


def quote(s):
    """Percent-encode a query value (UTF-8)."""
    out = []
    for b in s.encode():
        c = chr(b)
        if b < 128 and (c.isalpha() or c.isdigit() or c in "-_.~"):
            out.append(c)
        else:
            out.append("%%%02X" % b)
    return "".join(out)


def iround(x):
    """Half away from zero (MicroPython's and CPython's round() go to even)."""
    return int(x + 0.5) if x >= 0 else -int(-x + 0.5)


def _num(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise WeatherError("not a number: %r" % (x,))
    return x


def coord(lat, lon):
    """Validated (lat, lon) floats."""
    lat, lon = float(_num(lat)), float(_num(lon))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise WeatherError("coordinates out of range")
    return lat, lon


def unit_name(unit):
    return "celsius" if unit == "C" else "fahrenheit"


def convert(t, src, dst):
    """A temperature from one unit to the other ("F"/"C")."""
    if t is None or src == dst:
        return t
    return iround(t * 9 / 5 + 32) if dst == "F" else iround((t - 32) * 5 / 9)


def forecast_path(lat, lon, unit):
    return ("/v1/forecast?latitude=%.4f&longitude=%.4f&current=temperature_2m,weather_code"
            "&daily=temperature_2m_max,temperature_2m_min,weather_code&temperature_unit=%s"
            "&timezone=auto&forecast_days=1" % (lat, lon, unit_name(unit)))


def geocode_path(name):
    return "/v1/search?name=%s&count=1&language=en&format=json" % quote(name.strip())


def clean_city(s):
    """A city name as typed on the setup page: trimmed, one line, <= 64 chars."""
    if not isinstance(s, str):
        return ""
    s = " ".join(s.replace("\r", " ").replace("\n", " ").split())
    return s[:64]


# ---------------------------------------------------------------- HTTP


def parse_http(raw):
    """The bytes of an HTTP/1.x response (read to the close) -> (status, body)."""
    head, sep, body = raw.partition(b"\r\n\r\n")
    if not sep:
        raise WeatherError("no end of headers")
    lines = head.split(b"\r\n")
    parts = lines[0].split(b" ")
    if len(parts) < 2 or not parts[0].startswith(b"HTTP/"):
        raise WeatherError("bad status line")
    try:
        status = int(parts[1])
    except ValueError:
        raise WeatherError("bad status line")
    length = None
    for line in lines[1:]:
        k, _, v = line.partition(b":")
        k = k.strip().lower()
        if k == b"content-length":
            try:
                length = int(v.strip())
            except ValueError:
                pass
        elif k == b"transfer-encoding" and b"chunked" in v.lower():
            raise WeatherError("chunked body")  # we ask for HTTP/1.0; shouldn't happen
    if length is not None:
        if len(body) < length:
            raise WeatherError("short body (%d of %d)" % (len(body), length))
        body = body[:length]
    return status, body


def request_bytes(host, path):
    return ("GET %s HTTP/1.0\r\nHost: %s\r\nUser-Agent: %s\r\nAccept: application/json\r\n"
            "Connection: close\r\n\r\n" % (path, host, UA)).encode()


def _tls(sock, host):
    import ssl
    import sys

    if sys.implementation.name != "micropython":  # CPython on the Mac: verified
        return ssl.create_default_context().wrap_socket(sock, server_hostname=host)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.verify_mode = ssl.CERT_NONE  # public data, see the module docstring
    return ctx.wrap_socket(sock, server_hostname=host)


def https_get(host, path, timeout=TIMEOUT_S, max_bytes=MAX_RESPONSE):
    """GET https://host/path -> (status, body bytes). Raises WeatherError."""
    import socket

    s = None
    try:
        ai = socket.getaddrinfo(host, 443, 0, socket.SOCK_STREAM)
        s = socket.socket(ai[0][0], socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect(ai[0][-1])
        s = _tls(s, host)
        req = request_bytes(host, path)
        import sys

        if sys.implementation.name == "micropython":  # its TLS socket is a stream
            s.write(req)
            rd = s.read
        else:  # CPython's SSLSocket
            s.sendall(req)
            rd = s.recv
        buf = b""
        while True:
            chunk = rd(1024)
            if not chunk:
                break
            buf += chunk
            if len(buf) > max_bytes:
                raise WeatherError("response over %d bytes" % max_bytes)
    except WeatherError:
        raise
    except Exception as e:  # OSError, ssl errors, timeouts
        raise WeatherError("%s: %r" % (host, e))
    finally:
        if s is not None:
            try:
                s.close()
            except Exception:
                pass
    return parse_http(buf)


def get_json(host, path, getter=None):
    """GET and parse JSON. A 4xx/5xx raises WeatherError with the service's reason."""
    status, body = (getter or https_get)(host, path)
    try:
        doc = json.loads(body)
    except ValueError:
        raise WeatherError("%s: HTTP %d, not JSON" % (host, status))
    if status != 200:
        why = doc.get("reason") or doc.get("message") or doc.get("error") if isinstance(doc, dict) else None
        raise WeatherError("%s: HTTP %d %s" % (host, status, why or ""))
    if not isinstance(doc, dict):
        raise WeatherError("%s: not an object" % host)
    return doc


# ---------------------------------------------------------------- parsing (pure)


def _place(city, lat, lon, country=None, region=None):
    city = clean_city(city or "")
    if not city:
        raise WeatherError("no city in the answer")
    lat, lon = coord(lat, lon)
    return {"city": city, "lat": round(lat, 4), "lon": round(lon, 4), "country": country or "",
            "region": region or ""}


def parse_ipwho(doc):
    """ipwho.is -> {"city", "lat", "lon", "country", "region"}."""
    if doc.get("success") is not True:
        raise WeatherError("ipwho.is: %s" % doc.get("message", "no success"))
    return _place(doc.get("city"), doc.get("latitude"), doc.get("longitude"), doc.get("country"),
                  doc.get("region"))


def parse_ipinfo(doc):
    """ipinfo.io /json ("loc": "lat,lon") -> the same shape."""
    if doc.get("bogon") or "loc" not in doc:
        raise WeatherError("ipinfo.io: no location")
    lat, _, lon = str(doc["loc"]).partition(",")
    try:
        lat, lon = float(lat), float(lon)
    except ValueError:
        raise WeatherError("ipinfo.io: bad loc")
    return _place(doc.get("city"), lat, lon, doc.get("country"), doc.get("region"))


def parse_geocode(doc):
    """Open-Meteo geocoding -> the first result in the same shape, plus "label"
    ("Paris, Texas, United States"). No "results" -> NotFound."""
    res = doc.get("results")
    if not res:
        raise NotFound("no results")
    r = res[0]
    p = _place(r.get("name"), r.get("latitude"), r.get("longitude"), r.get("country"), r.get("admin1"))
    p["label"] = label(p)
    return p


def label(p):
    """'Manila, Philippines'; with the region when it isn't the city's own name."""
    parts = [p["city"]]
    if p.get("region") and p["region"] != p["city"] and p.get("country") in ("United States", "US"):
        parts.append(p["region"])
    if p.get("country"):
        parts.append(p["country"])
    return ", ".join(parts)


def parse_forecast(doc, unit, city, fetched_at):
    """Open-Meteo forecast -> a C-8 document. The icon's code is today's
    (daily weather_code: the day's most severe), else the current one."""
    try:
        cur = doc["current"]
        day = doc["daily"]
        now = iround(_num(cur["temperature_2m"]))
        high = iround(_num(day["temperature_2m_max"][0]))
        low = iround(_num(day["temperature_2m_min"][0]))
        code = day.get("weather_code", [None])[0]
        if code is None:
            code = cur.get("weather_code")
        code = int(_num(code))
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise WeatherError("forecast: %r" % e)
    want = "°F" if unit == "F" else "°C"
    got = (doc.get("current_units") or {}).get("temperature_2m")
    if got and got != want:
        raise WeatherError("forecast: units %s, asked %s" % (got, want))
    return C.validate_weather({"v": C.WEATHER_VERSION, "fetched_at": int(fetched_at), "city": city,
                               "unit": unit, "now": now, "code": code, "high": high, "low": low})


# WMO weather codes (Open-Meteo docs) -> the box's six black icons
def icon(code):
    if code in (0, 1):
        return "sun"
    if code in (2, 3):
        return "cloud"
    if code in (45, 48):
        return "fog"
    if code in (71, 73, 75, 77, 85, 86):
        return "snow"
    if code in (95, 96, 97, 99):
        return "storm"
    if 51 <= code <= 67 or 80 <= code <= 82:
        return "rain"
    return "cloud"


# ---------------------------------------------------------------- what the box shows (pure)


def box(doc, cfg, now, local, clock_24h=False):
    """The weather box's content, or None to hide it.

    doc    C-8 weather.json (or None); cfg C-2 with C-8's keys
    now    this wake's epoch (the demo clock's offset already added)
    local  epoch -> (y, m, d, hh, mm, wd) in the badge's zone

    -> {"city", "now", "at", "high", "low", "icon", "unit", "note"}. Values are
    strings ("88°") or None for "—": data older than a day, or a forecast for
    another day than today. A city that couldn't be found has only "note"."""
    from cal.screens import layout

    city = cfg.get("city")
    unit = cfg.get("temp_unit") or "F"
    if not city:
        return None  # no location yet (D-44: hidden until the IP guess lands)
    if cfg.get("lat") is None or cfg.get("lon") is None:
        note = load_loc()
        if note and note.get("result") == "not_found" and note.get("query") == city:
            return {"city": city, "now": None, "at": None, "high": None, "low": None, "icon": None,
                    "unit": unit, "note": "not_found"}
        return None  # a typed city waiting for its lookup
    out = {"city": city, "now": None, "at": None, "high": None, "low": None, "icon": None,
           "unit": unit, "note": None}
    if not doc or doc.get("city") != city:
        return out
    fa = doc["fetched_at"]
    if now - fa > DAY_S or fa - now > 3600:
        return out
    lt, lnow = local(fa), local(now)
    deg = lambda t: "%d°" % convert(t, doc["unit"], unit)
    out["now"] = deg(doc["now"])
    out["at"] = layout.hhmm_12(lt[3] * 60 + lt[4], clock_24h)
    if tuple(lt[:3]) == tuple(lnow[:3]):
        out["high"], out["low"] = deg(doc["high"]), deg(doc["low"])
        out["icon"] = icon(doc["code"])
    else:  # yesterday's "now": say which day; its high and low aren't today's
        out["at"] = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[lt[5]] + " " + out["at"]
    return out


def box_line(b):
    """One line for logs and the progress note: '88° at 12:00 PM · H 91° L 79° (sun)'."""
    if b is None:
        return "(hidden)"
    if b.get("note") == "not_found":
        return "%s: not found" % b["city"]
    v = lambda s: s or DASH
    return "%s %s at %s · H %s L %s (%s)" % (b["city"], v(b["now"]), v(b["at"]), v(b["high"]),
                                             v(b["low"]), b["icon"] or "no icon")


# ---------------------------------------------------------------- the wake (board)


def _read(path):
    from cal import config

    return config._read_json(path)


def load_loc(path=LOC_PATH):
    d = _read(path)
    return d if isinstance(d, dict) else None


def load_weather(path=C.WEATHER_PATH):
    d = _read(path)
    if d is None or C.weather_errors(d):
        return None
    return d


def geocode(city, getter=None):
    """A typed city -> place dict. Raises NotFound or WeatherError."""
    name = clean_city(city)
    if len(name) < 2:
        raise NotFound("too short")
    return parse_geocode(get_json(GEOCODE_HOST, geocode_path(name), getter))


def locate(getter=None):
    """The badge's approximate place from its public IP. Raises WeatherError
    when every service fails."""
    errs = []
    for host, path, parse in ((IPWHO_HOST, IPWHO_PATH, parse_ipwho), (IPINFO_HOST, IPINFO_PATH, parse_ipinfo)):
        try:
            p = parse(get_json(host, path, getter))
            p["service"] = host
            return p
        except WeatherError as e:
            errs.append(repr(e))
    raise WeatherError("; ".join(errs))


def fetch(cfg, now, getter=None):
    """The forecast for the saved place -> C-8 doc."""
    lat, lon = coord(cfg["lat"], cfg["lon"])
    unit = cfg.get("temp_unit") or "F"
    doc = get_json(FORECAST_HOST, forecast_path(lat, lon, unit), getter)
    return parse_forecast(doc, unit, cfg["city"], now)


def resolve(cfg, now, getter=None, loc_path=LOC_PATH):
    """Make sure cfg has a place. Returns (cfg changed?, what happened). Never
    raises. A typed city is never replaced by the IP guess (D-44)."""
    from cal import config, log

    src = cfg.get("city_source")
    city = cfg.get("city")
    if src == "typed" and city and cfg.get("lat") is None:
        note = load_loc(loc_path)
        if note and note.get("query") == city and note.get("result") == "not_found":
            return False, "not_found"  # asked already; Josh fixes it on the setup page
        try:
            p = geocode(city, getter)
        except NotFound:
            log.warn("weather", "city not found", city=city)
            config._write_json(loc_path, {"v": 1, "query": city, "result": "not_found", "at": now})
            return False, "not_found"
        except WeatherError as e:
            log.warn("weather", "geocode failed", city=city, err=str(e)[:80])
            return False, "geocode_failed"
        cfg.update(city=p["city"], lat=p["lat"], lon=p["lon"], city_source="typed")
        config._write_json(loc_path, {"v": 1, "query": city, "result": "found", "label": p["label"],
                                      "at": now})
        log.info("weather", "geocoded", typed=city, city=p["city"], label=p["label"])
        return True, "geocoded"
    if src != "typed" and (not city or cfg.get("lat") is None):
        try:
            p = locate(getter)
        except WeatherError as e:
            log.warn("weather", "ip lookup failed", err=str(e)[:120])
            return False, "locate_failed"
        cfg.update(city=p["city"], lat=p["lat"], lon=p["lon"], city_source="ip")
        log.info("weather", "located from ip", city=p["city"], service=p["service"])
        return True, "located"
    return False, "known"


def update(cfg, now, getter=None, path=C.WEATHER_PATH, save_cfg=None):
    """The weather step of a wake (Wi-Fi up, clock set). Never raises.

    -> {"doc": C-8 doc or None (the last one if this fetch failed),
        "fresh": True if fetched now, "did": what happened, "ms": time taken}"""
    from cal import config, log

    t0 = _ticks()
    res = {"doc": None, "fresh": False, "did": "-", "ms": 0}
    try:
        changed, did = resolve(cfg, now, getter)
        res["did"] = did
        if changed:
            (save_cfg or config.save_config)(cfg)
        if cfg.get("lat") is not None and cfg.get("city"):
            try:
                doc = fetch(cfg, now, getter)
                config._write_json(path, doc)
                res.update(doc=doc, fresh=True, did="ok" if did == "known" else did + "+ok")
                log.info("weather", "fetched", city=doc["city"], unit=doc["unit"], now=doc["now"],
                         high=doc["high"], low=doc["low"], code=doc["code"])
            except WeatherError as e:
                res["did"] = "stale" if did == "known" else did + "+stale"
                log.warn("weather", "fetch failed: keeping the last one", err=str(e)[:120])
    except Exception as e:  # never fail the wake over the weather
        res["did"] = "error"
        try:
            log.exception("weather", e)
        except Exception:
            pass
    if res["doc"] is None:
        res["doc"] = load_weather(path)
    res["ms"] = _ticks() - t0
    return res


def _ticks():
    try:
        import time

        return time.ticks_ms()
    except AttributeError:
        import time

        return int(time.monotonic() * 1000)


# ---------------------------------------------------------------- the setup page (portal)


def apply_setup(cfg, city, unit):
    """The City and °F/°C fields from the setup page -> cfg (changed in place).

    city None (the field wasn't sent) leaves the place alone. Blank: forget
    the city and guess again from the IP on the next wake. The saved name
    (any case) changes nothing. Anything else is a typed city, looked up on
    the next wake (no internet calls while the AP is up, D-34), and from then
    on never overwritten by the IP guess (D-44).
    -> "same", "auto" or "typed"."""
    if unit in C.TEMP_UNITS:
        cfg["temp_unit"] = unit
    if city is None:
        return "same"
    city = clean_city(city)
    old = cfg.get("city")
    if not city:
        if old is not None or cfg.get("city_source"):
            cfg.update(city=None, lat=None, lon=None, city_source=None)
        return "auto"
    if old and city.lower() == old.lower():
        return "same"
    cfg.update(city=city, lat=None, lon=None, city_source="typed")
    return "typed"


def setup_prefs(cfg, note=None):
    """What the setup page shows: {"city", "unit", "hint", "bad"}. `note` is
    /data/weather_loc.json (the last lookup of a typed city)."""
    city = cfg.get("city")
    unit = cfg.get("temp_unit") or "F"
    src = cfg.get("city_source")
    hint, bad = "Leave blank to find it automatically.", False
    if city and src == "typed" and cfg.get("lat") is None:
        if note and note.get("query") == city and note.get("result") == "not_found":
            hint, bad = ("Couldn't find %s. Check the spelling, or add the country (Paris, France)." % city,
                         True)
        else:
            hint = "Will look up %s after setup." % city
    elif city and src == "typed":
        lbl = note.get("label") if note and note.get("result") == "found" else None
        hint = "Checked: %s." % (lbl or city)
    elif city:
        hint = "Found automatically. Type another city to change it."
    return {"city": city or "", "unit": unit, "hint": hint, "bad": bad}


def save_setup(city, unit):
    """The portal's save, after the Wi-Fi joined: config.json's C-8 keys.
    -> ("same" | "auto" | "typed", city or None, unit)."""
    from cal import config, log

    cfg = config.load_config()
    what = apply_setup(cfg, city, unit)
    config.save_config(cfg)
    log.info("weather", "setup saved", what=what, city=cfg.get("city") or "-", unit=cfg["temp_unit"])
    return what, cfg.get("city"), cfg["temp_unit"]
