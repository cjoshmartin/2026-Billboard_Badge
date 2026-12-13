# X1: Weather under the calendar

**Wave:** 3, right after I1 and R3 (Josh: build it right after I1, before TickTick). **Unblocks:** T0.
**Read first:** [`README.md`](README.md), every handoff (I1's for the wake cycle, R3's for fonts and the reserved space, W1's for the setup page), `calendar-plan.md` §0 (D-43), §2.1, §5, §6.

## Goal
The empty space under the calendar grid shows the weather for Josh's city: the temperature at the last update and today's high and low, from Open-Meteo, in °F by default.

## Josh's answers (2026-12-13)
| Question | Answer |
|---|---|
| What to show | **The temperature at the last update plus today's high and low** (for example `88° at 12:00 PM · H 91° L 79°`). The "now" value can be up to 6 h old; say when it's from. |
| Where | **The empty space under the calendar grid**, bottom right, right of the to-do list |
| Location | **Automatic, and Josh can correct it** (D-44). He asked for the browser's location API. That needs HTTPS, so it can't run on the `http://192.168.4.1` setup page. Instead the badge guesses from its public IP, and a **City field on the setup page** overrides the guess. |
| Units | **°F by default**, with a **°F / °C option on the setup page** |
| Service | **Open-Meteo** (free, no account, no key) |
| iPhone sign-in sheet (I1 session, iPhone 16 Plus) | Josh wants the sheet's **Done** button to show up once setup is finished (today it only offers Cancel) |

## In scope
1. **Contract C-8** (add to `cal/contracts.py` with fixtures; this is an approved contract change, D-43/D-44): `/data/weather.json` `{"v":1, "fetched_at": epoch, "city": "Manila", "unit": "F", "now": 88, "code": 2, "high": 91, "low": 79}`, and config keys `city`, `lat`, `lon`, `city_source` (`"ip"` or `"typed"`), `temp_unit` (`"F"` default).
2. `cal/weather.py`:
   - `geocode(city)`: Open-Meteo's geocoding API (`geocoding-api.open-meteo.com/v1/search?name=…&count=1`; check the current docs), done once when the city is saved.
   - `fetch()`: `api.open-meteo.com/v1/forecast` with `latitude`, `longitude`, `current=temperature_2m,weather_code`, `daily=temperature_2m_max,temperature_2m_min,weather_code`, `temperature_unit` (`fahrenheit` or `celsius`), `timezone=auto`, `forecast_days=1`. TLS like the rest of the badge.
   - `locate()`: when no city is saved, guess the location once from the badge's public IP, on the first wake after setup. Use a free HTTPS service that needs no key; check its current docs and limits, and pick one with a fallback. Save `city`, `lat` and `lon` with `"city_source": "ip"`. A city Josh typed (`"city_source": "typed"`) always wins and is never overwritten. If the lookup fails, try again at the next wake and hide the box meanwhile.
   - It runs in the same wake as the tasks, after Wi-Fi. A failure keeps the last `weather.json` and marks it stale; it never fails the wake or turns the LEDs red on its own.
3. **Setup page** (`cal/portal/`): a **City** field, filled with the saved city if there is one, otherwise left blank with the hint "Leave blank to find it automatically". Optional, with a "Check" result such as "Manila, Philippines". Plus a **°F / °C** choice, saved with the Wi-Fi. A typed city overrides the IP guess. A city that can't be found is reported on the page, and the rest still saves. Geocoding needs internet, so it can't run while the AP is up (one radio, and no internet calls during setup): save the typed name and geocode it on the next wake, and show "Will look up Manila after setup" on the page.
3b. **iPhone "Done" button** (D-44): once Connect succeeds, answer Apple's probes (`/hotspot-detect.html`, `/library/test/success.html`) with Apple's exact `Success` page instead of the 302. iOS then switches the sheet's **Cancel** to **Done**. Keep the page's own Done button. If nobody taps it, close the portal by itself about 60 s after "connected" (or when the phone stops asking, if that's easy to detect). Check that Android's `generate_204` still gets the matching answer (a 204 once connected). Test on the Mac with the probe URLs; Josh confirms on his iPhone 16 Plus in X1's owner session.
4. **The weather box** in the space R3 reserved: the city name (small), a small condition icon (from `weather_code`, black only: sun, cloud, rain, storm, fog, snow), the "now" temperature and its time, and today's high and low. Hide the box if no location is known yet; grey out nothing (no grey on this panel): show `—` if the data is older than a day.
5. The weather goes into the render hash, so a changed temperature triggers the full refresh (D-40) on that wake. *(The temperature will change most wakes, so most wakes will now refresh. Say so in the handoff with the awake-time cost; Josh can drop "now" later if the flashing bothers him.)*
6. Update `docs/design/` (`tools/make_mockups.py`): the main screen with the weather box, and the setup page with the City and units fields.

## Out of scope
Forecasts beyond today, rain alerts, hourly data.

## Acceptance checks
**Agent verifies:**
- [x] Host tests: IP lookup, geocode and forecast parsing from recorded responses (commit them as fixtures), °F and °C, stale data, no location yet, a city that isn't found, a typed city never overwritten by the IP guess
- [x] On the board with no city saved: the first wake finds a location from the IP and the box shows it
- [x] Portal: after Connect, `/hotspot-detect.html` returns Apple's Success page (curl from the Mac); before Connect it still redirects; the portal closes by itself if Done isn't tapped
- [x] On the board: a real fetch for the saved city writes `weather.json`; the box draws in the reserved space without overlapping the grid in a 5-row and a 6-row month
- [x] Setup from the Mac (pre-approved) with a city and °C saves `city`, `lat`, `lon`, `temp_unit`; an unknown city is reported and the Wi-Fi still saves
- [x] With the weather service unreachable (block its host), the wake still finishes, the tasks still update, and the box shows the last data
- [x] Awake time with the weather fetch added, recorded

**Owner checklist (Josh):** in one sitting: check the city the badge guessed in the weather box; run setup once from your iPhone (hold User A + RESET) to see that **Done** appears in the sheet's corner after Connect, and fix the city or pick °C there if you want; look at the weather box from across the room.

## Handoff must include
The API calls and response sizes (IP lookup included, and which service and why), awake-time cost, how often the panel now refreshes because of the temperature, and anything T1 must keep (the wake order now has two fetches).
