"""The phone's setup page (docs/design/setup-page-flow.png): five states,
rendered on the badge so it works without JavaScript.

  idle        1. Choose Wi-Fi: the scanned networks, "Other network..." (hidden)
  /?s=<ssid>  2. The network: password, time zone (Intl, or a datalist)
  connecting  3. Joining... (JS polls /status; without JS a meta refresh)
  connected   4. All set, Done
  failed      5. Try again: why, "Nothing was saved", password again
  done           You can close this page (the AP goes off)

Every string that came from the air or the phone goes through esc().
Assets are in www/ (page.html, style.css, app.js, zones.txt), read once.
"""

from cal.portal import netlist

_DIR = __file__.rsplit("/", 1)[0] + "/www/" if "/" in __file__ else "www/"
_cache = {}

MESSAGES = {
    "wrong_password": "The password was wrong.",
    "not_found": "The calendar couldn't find it. Is it a 2.4 GHz network, and in range?",
    "timeout": "It didn't answer in time.",
    "no_ip": "It joined, but the router gave it no address.",
    "enterprise": "Networks that need a user name (802.1X, enterprise) aren't supported.",
    "wpa3": "WPA3-only networks aren't supported. Set the router to WPA2/WPA3.",
    "bad_ssid": "Type the network's name (up to 32 bytes).",
    "bad_password": "Wi-Fi passwords are 8 to 63 characters.",
    "need_password": "This network needs a password.",
    "bad_tz": "That time zone isn't known. Pick one from the list.",
}


def asset(name):
    if name not in _cache:
        with open(_DIR + name) as f:
            _cache[name] = f.read()
    return _cache[name]


def esc(s):
    s = str(s)
    for a, b in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"), ('"', "&quot;"), ("'", "&#39;")):
        if a in s:
            s = s.replace(a, b)
    return s


def quote(s):
    """Percent-encode for a query string (UTF-8)."""
    out = []
    for b in s.encode():
        c = chr(b)
        if c.isalpha() and b < 128 or c.isdigit() and b < 128 or c in "-_.~":
            out.append(c)
        else:
            out.append("%%%02X" % b)
    return "".join(out)


def message(reason):
    return MESSAGES.get(reason, "Something went wrong (%s)." % reason)


def page(state, title, body, refresh=False):
    html = asset("page.html")
    head = '<noscript><meta http-equiv="refresh" content="3;url=/"></noscript>' if refresh else ""
    for k, v in (("@@CSS@@", asset("style.css")), ("@@JS@@", asset("app.js")), ("@@HEAD@@", head),
                 ("@@STATE@@", state), ("@@TITLE@@", title), ("@@BODY@@", body)):
        html = html.replace(k, v)
    return html


def _bars(n):
    return '<span class="b">' + "".join(
        '<i class="on" style="height:%dpx"></i>' % (3 + 3 * i) if i < n else
        '<i style="height:%dpx"></i>' % (3 + 3 * i) for i in range(4)) + "</span>"


def _row(net):
    name = '<span class="n">%s</span>' % esc(net["ssid"])
    lock = '<span class="l" title="Password">&#128274;</span>' if net["lock"] else ""
    if net["refuse"]:
        why = "802.1X: not supported" if net["refuse"] == "enterprise" else "WPA3 only: not supported"
        return '<li><span class="x">%s<small>%s</small></span></li>' % (name, why)
    return '<li><a href="/?s=%s">%s%s%s</a></li>' % (quote(net["ssid"]), name, lock, _bars(net["bars"]))


def choose(networks, notice=None):
    body = ""
    if notice:
        body += '<div class="e"><b>%s</b></div>' % esc(notice)
    body += '<p class="h">Pick the Wi-Fi the calendar should use.</p><ul>'
    body += "".join(_row(n) for n in networks)
    body += '<li><a href="/?other=1"><span class="n">Other network&hellip;</span></a></li></ul>'
    body += ('<p class="h">Only 2.4 GHz networks show up here.</p>'
             '<a class="btn o" href="/?scan=1">Scan again</a>'
             '<a class="btn o" href="/ticktick">TickTick sign-in</a>'  # T1 (tt.py)
             '<a class="btn o" href="/calendar">Google Calendar link</a>')  # G1 (gcal.py)
    return page("idle", "Choose Wi-Fi", body)


def _zones():
    return "".join('<option value="%s">' % esc(z) for z in asset("zones.txt").split())


def _tz_field(tz):
    return ('<label for="tz">Time zone (from this phone)</label>'
            '<input id="tz" name="tz" value="%s" list="tzl" autocapitalize="off" autocorrect="off" '
            'spellcheck="false" maxlength="64"><datalist id="tzl">%s</datalist>'
            '<p class="h">Used for \'today\' and the midnight update.</p>' % (esc(tz or ""), _zones()))


def _wx_fields(wx):
    """X1: City (optional; blank = find it from the internet address) and
    °F / °C. wx: weather.setup_prefs()'s dict, with the phone's last entry."""
    wx = wx or {"city": "", "unit": "F", "hint": "Leave blank to find it automatically.", "bad": False}
    unit = wx.get("unit") or "F"
    radio = "".join('<label class="r"><input type="radio" name="unit" value="%s"%s> &deg;%s</label>'
                    % (u, " checked" if u == unit else "", u) for u in ("F", "C"))
    return ('<label for="city">City for the weather</label><input id="city" name="city" value="%s" '
            'maxlength="64" placeholder="Leave blank to find it automatically" autocorrect="off" '
            'spellcheck="false"><p class="h%s">%s</p><label>Temperature</label><div class="rs">%s</div>'
            % (esc(wx.get("city") or ""), " bad" if wx.get("bad") else "", esc(wx.get("hint") or ""), radio))


def _wx_hidden(wx):
    if not wx:
        return ""
    return ('<input type="hidden" name="city" value="%s"><input type="hidden" name="unit" value="%s">'
            % (esc(wx.get("city") or ""), esc(wx.get("unit") or "F")))


def _pw_field(label="Password"):
    return ('<label for="pw">%s</label><input id="pw" name="psk" type="password" maxlength="64" '
            'autocapitalize="off" autocorrect="off" spellcheck="false" autocomplete="off">'
            '<button type="button" id="sp" class="sp" hidden>Show password</button>' % label)


def network(ssid, net, tz=None, wx=None):
    """Step 2. net is the netlist entry, or None for a typed (hidden) network."""
    other = net is None
    body = '<form id="cf" method="post" action="/connect">'
    if other:
        body += ('<label for="ss">Network name</label><input id="ss" name="ssid" maxlength="32" '
                 'autocapitalize="off" autocorrect="off" spellcheck="false" value="%s">'
                 '<input type="hidden" name="hidden" value="1">' % esc(ssid or ""))
    else:
        body += ('<label>Network</label><input value="%s" disabled>'
                 '<input type="hidden" name="ssid" value="%s">' % (esc(ssid), esc(ssid)))
    if other or net["lock"]:
        body += _pw_field()
    body += _tz_field(tz)
    body += _wx_fields(wx)
    body += '<button id="go" class="btn" type="submit">Connect</button></form>'
    body += '<a class="btn o" href="/?pick=1">Pick another network</a>'
    return page("network", esc(ssid) if not other else "Other network", body)


def connecting(ssid):
    body = ('<div class="c"><div class="sn"></div><h2>Joining %s&hellip;</h2>'
            '<p>Keep this page open.<br>Your phone may drop off this network for a few seconds. '
            "That's expected.</p></div>" % esc(ssid))
    return page("connecting", "Connecting", body, refresh=True)


def weather_line(saved):
    """X1: what happens to the weather, from weather.save_setup()'s result."""
    if not saved:
        return ""
    what, city, unit = saved
    if what == "typed":
        s = "Will look up %s after setup, in &deg;%s." % (esc(city), unit)
    elif what == "auto" or not city:
        s = "The weather finds your city by itself after setup, in &deg;%s." % unit
    else:
        s = "Weather for %s, in &deg;%s." % (esc(city), unit)
    return "<br>" + s


def connected(ssid, saved=None):
    body = ('<div class="c"><div class="ok">&#10003;</div><h2>Connected</h2>'
            '<p>The calendar joined %s.<br>It loads on the badge in about a minute.%s</p></div>'
            '<form method="post" action="/done"><button class="btn" type="submit">Done</button></form>'
            % (esc(ssid), weather_line(saved)))
    return page("connected", "All set", body)


def failed(ssid, reason, tz=None, hidden=False, msg=None, wx=None):
    body = ('<div class="e"><b>Couldn\'t join %s</b>%s<br>Nothing was saved.</div>'
            % (esc(ssid or "the network"), esc(msg or message(reason))))
    body += '<form id="cf" method="post" action="/connect">'
    if hidden or reason == "bad_ssid":
        body += ('<label for="ss">Network name</label><input id="ss" name="ssid" maxlength="32" value="%s">'
                 '<input type="hidden" name="hidden" value="1">' % esc(ssid or ""))
    else:
        body += '<input type="hidden" name="ssid" value="%s">' % esc(ssid or "")
    body += _pw_field()
    body += '<input type="hidden" id="tz" name="tz" value="%s">' % esc(tz or "")
    body += _wx_hidden(wx)
    body += '<button id="go" class="btn" type="submit">Try again</button></form>'
    body += '<a class="btn o" href="/?pick=1">Pick another network</a>'
    return page("failed", "Try again", body)


def done():
    body = ('<div class="c"><div class="ok">&#10003;</div><h2>Done</h2>'
            '<p>You can close this page. The setup network is turning off.</p></div>')
    return page("done", "All set", body)


def _wx_state(sess):
    """The weather fields: the saved values, or what the phone sent last."""
    prefs = getattr(sess, "prefs", None)
    if prefs is None:
        return None
    wx = dict(prefs)
    city, unit = getattr(sess, "wx", (None, None))
    if city is not None and city != prefs.get("city"):
        wx.update(city=city, hint="Will look up %s after setup." % city if city else
                  "Leave blank to find it automatically.", bad=False)
    if unit:
        wx["unit"] = unit
    return wx


def render(sess, query):
    """The page for GET / given the portal's state and the query string dict."""
    st = sess.state
    if st == "connecting":
        return connecting(sess.ssid)
    if st == "connected":
        return connected(sess.ssid, getattr(sess, "wx_saved", None))
    if st == "done":
        return done()
    wx = _wx_state(sess)
    if "s" in query:
        net = netlist.find(sess.networks, query["s"])
        if net and not net["refuse"]:
            return network(net["ssid"], net, sess.tz, wx)
    if "other" in query:
        return network("", None, sess.tz, wx)
    if st == "failed" and "pick" not in query and "scan" not in query:
        return failed(sess.ssid, sess.reason, sess.tz, sess.hidden, sess.message, wx)
    return choose(sess.networks, sess.notice)
