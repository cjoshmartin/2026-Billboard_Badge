"""The setup page's TickTick step (T1, option A, D-45): paste the read-only
token that tools/ticktick_login.py made on the Mac.

  GET  /ticktick   the paste form (or "Saved" after a save)
  POST /ticktick   token, now (the phone's clock, epoch seconds, filled in by JS)
                   -> secrets.json "ticktick" (C-3) -> 303 back to /ticktick

Nothing is checked against TickTick here: the setup network has no internet,
and no TickTick/TLS calls run while the AP is up (D-34). The next wake's fetch
checks it (a refused token shows the Connect-TickTick screen again).

After a save with Wi-Fi already saved, "Done" closes the portal (the session's
`token_done` lets POST /done finish without a new Wi-Fi join); without saved
Wi-Fi, the page sends you back to pick a network.
"""

from cal import log
from cal.portal import pages

MIN_EPOCH = 1767225600  # 2026-01-01: a phone clock before this is ignored


def _now_epoch(phone):
    """The badge's clock if NTP ever set it, else the phone's (a RESET loses it)."""
    try:
        from cal import clock

        if clock.is_set():
            return clock.now()
    except Exception:
        pass
    try:
        t = int(float(phone))
        return t if t > MIN_EPOCH else None
    except (TypeError, ValueError):
        return None


def _wifi_saved():
    from cal import config

    return config.has_wifi(config.load_secrets())


def form_page(error=None):
    body = ""
    if error:
        body += '<div class="e"><b>That isn\'t a TickTick code</b>%s</div>' % pages.esc(error)
    body += ('<p class="h">On the Mac, run <b>tools/ticktick_login.py</b> and tap Allow on your phone. '
             'Copy the code it shows, then paste it here.</p>'
             '<form method="post" action="/ticktick">'
             '<label for="tk">TickTick code</label>'
             '<input id="tk" name="token" maxlength="300" autocapitalize="off" autocorrect="off" '
             'spellcheck="false" autocomplete="off">'
             '<input type="hidden" id="nw" name="now" value="">'
             '<button class="btn" type="submit">Save</button></form>'
             '<a class="btn o" href="/?pick=1">Back to Wi-Fi</a>'
             '<script>document.getElementById("nw").value=Math.floor(Date.now()/1000)</script>')
    return pages.page("ticktick", "TickTick sign-in", body)


def saved_page(wifi_saved):
    body = ('<div class="c"><div class="ok">&#10003;</div><h2>Saved</h2>'
            '<p>The calendar reads your tasks when setup closes.<br>'
            'It only asks TickTick to read them.</p></div>')
    if wifi_saved:
        body += '<form method="post" action="/done"><button class="btn" type="submit">Done</button></form>'
    else:
        body += '<a class="btn" href="/?pick=1">Next: pick your Wi-Fi</a>'
    return pages.page("ticktick", "TickTick", body)


def route(sess, method, query, form, json_wanted=False):
    """-> (code, html or doc). `form` is the parsed POST body (or None)."""
    if method == "POST":
        from cal import ticktick

        try:
            info = ticktick.save_token((form or {}).get("token", ""), _now_epoch((form or {}).get("now")))
        except ValueError:
            log.info("portal", "ticktick: not a token")
            if json_wanted:
                return 400, {"state": "ticktick", "saved": False}
            return 400, form_page("Copy the whole code from the Mac's page and paste it again.")
        except Exception as e:
            log.exception("portal", e)
            if json_wanted:
                return 500, {"state": "ticktick", "saved": False}
            return 400, form_page("It couldn't be saved. Try again.")
        sess.token_saved = True
        sess.token_done = _wifi_saved()
        log.info("portal", "ticktick: token saved", wifi_saved=sess.token_done, dated=info["obtained_at"] is not None)
        if json_wanted:
            return 200, {"state": "ticktick", "saved": True, "can_finish": sess.token_done}
        return 303, "/ticktick"
    if getattr(sess, "token_saved", False):
        return 200, saved_page(_wifi_saved())
    return 200, form_page()
