"""The setup page's Google Calendar step (G1, D-55): paste the calendar's
"Secret address in iCal format" (the main route is tools/gcal_link.py on the
Mac and a USB install; this is the no-cable way).

  GET  /calendar   the paste form (or "Saved" after a save)
  POST /calendar   link1..link3 -> secrets.json "gcal" (C-3) -> 303 back

Nothing is fetched here (no internet while the AP is up, D-34): the next
wake reads the feed; a wrong link just shows no bars, and is logged. Like the
TickTick step, a save with Wi-Fi already saved lets "Done" close the portal.
The link is a credential: it's masked in the log and never echoed back.
"""

from cal import log
from cal.portal import pages


def _wifi_saved():
    from cal import config

    return config.has_wifi(config.load_secrets())


def _now_epoch():
    try:
        from cal import clock

        return clock.now() if clock.is_set() else None
    except Exception:
        return None


def form_page(error=None, n_saved=0):
    body = ""
    if error:
        body += '<div class="e"><b>That isn\'t a calendar link</b>%s</div>' % pages.esc(error)
    if n_saved:
        body += '<p class="h">%d calendar link%s saved now. Saving here replaces %s.</p>' % (
            n_saved, "" if n_saved == 1 else "s", "it" if n_saved == 1 else "them")
    body += ('<p class="h">Google Calendar on the web &rarr; Settings &rarr; your calendar &rarr; '
             '<b>Integrate calendar</b> &rarr; <b>Secret address in iCal format</b>. Copy it and paste it here. '
             'The calendar shows all-day events of 2 or more days as red bars.</p>'
             '<form method="post" action="/calendar">'
             '<label for="g1">Secret address in iCal format</label>'
             '<input id="g1" name="link1" maxlength="300" autocapitalize="off" autocorrect="off" '
             'spellcheck="false" autocomplete="off">'
             '<label for="g2">Another calendar (optional)</label>'
             '<input id="g2" name="link2" maxlength="300" autocapitalize="off" autocorrect="off" '
             'spellcheck="false" autocomplete="off">'
             '<button class="btn" type="submit">Save</button></form>'
             '<a class="btn o" href="/?pick=1">Back to Wi-Fi</a>')
    return pages.page("calendar", "Google Calendar", body)


def saved_page(n, wifi_saved):
    body = ('<div class="c"><div class="ok">&#10003;</div><h2>Saved</h2>'
            '<p>%d calendar link%s. The calendar reads it when setup closes.</p></div>'
            % (n, "" if n == 1 else "s"))
    if wifi_saved:
        body += '<form method="post" action="/done"><button class="btn" type="submit">Done</button></form>'
    else:
        body += '<a class="btn" href="/?pick=1">Next: pick your Wi-Fi</a>'
    return pages.page("calendar", "Google Calendar", body)


def route(sess, method, query, form, json_wanted=False):
    """-> (code, html or doc). `form` is the parsed POST body (or None)."""
    from cal import events

    if method == "POST":
        form = form or {}
        links = [form.get("link%d" % i, "").strip() for i in (1, 2, 3)]
        links = [s for s in links if s]
        try:
            if not links:
                raise ValueError("empty")
            n = events.save_links(links, _now_epoch())
        except ValueError:
            log.info("portal", "calendar: not a link")
            if json_wanted:
                return 400, {"state": "calendar", "saved": False}
            return 400, form_page("Copy the whole Secret address in iCal format (it ends in /basic.ics) "
                                  "and paste it again.", len(events.urls()))
        except Exception as e:
            log.exception("portal", e)
            if json_wanted:
                return 500, {"state": "calendar", "saved": False}
            return 400, form_page("It couldn't be saved. Try again.")
        sess.gcal_saved = n
        sess.token_done = _wifi_saved()  # Done may close the portal (Session.done, T1's flag)
        log.info("portal", "calendar: links saved", n=n, wifi_saved=sess.token_done)
        if json_wanted:
            return 200, {"state": "calendar", "saved": True, "can_finish": sess.token_done}
        return 303, "/calendar"
    if getattr(sess, "gcal_saved", 0):
        return 200, saved_page(sess.gcal_saved, _wifi_saved())
    return 200, form_page(n_saved=len(events.urls()))
