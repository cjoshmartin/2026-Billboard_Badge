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
| Location | **A City field on the Wi-Fi setup page.** The badge looks it up once and saves the coordinates. |
| Units | **°F by default**, with a **°F / °C option on the setup page** |
| Service | **Open-Meteo** (free, no account, no key) |

## In scope
1. **Contract C-8** (add to `cal/contracts.py` with fixtures; this is an approved contract change, D-43): `/data/weather.json` `{"v":1, "fetched_at": epoch, "city": "Manila", "unit": "F", "now": 88, "code": 2, "high": 91, "low": 79}`, and config keys `city`, `lat`, `lon`, `temp_unit` (`"F"` default).
2. `cal/weather.py`:
   - `geocode(city)`: Open-Meteo's geocoding API (`geocoding-api.open-meteo.com/v1/search?name=…&count=1`; check the current docs), done once when the city is saved.
   - `fetch()`: `api.open-meteo.com/v1/forecast` with `latitude`, `longitude`, `current=temperature_2m,weather_code`, `daily=temperature_2m_max,temperature_2m_min,weather_code`, `temperature_unit` (`fahrenheit` or `celsius`), `timezone=auto`, `forecast_days=1`. TLS like the rest of the badge.
   - It runs in the same wake as the tasks, after Wi-Fi. A failure keeps the last `weather.json` and marks it stale; it never fails the wake or turns the LEDs red on its own.
3. **Setup page** (`cal/portal/`): a **City** field (optional, with a "Check" result such as "Manila, Philippines") and a **°F / °C** choice, saved with the Wi-Fi. A city that can't be found is reported on the page, and the rest still saves.
4. **The weather box** in the space R3 reserved: a small condition icon (from `weather_code`, black only: sun, cloud, rain, storm, fog, snow), the "now" temperature and its time, and today's high and low. Hide the box if no city is set; grey out nothing (no grey on this panel): show `—` if the data is older than a day.
5. The weather goes into the render hash, so a changed temperature triggers the full refresh (D-40) on that wake. *(The temperature will change most wakes, so most wakes will now refresh. Say so in the handoff with the awake-time cost; Josh can drop "now" later if the flashing bothers him.)*
6. Update `docs/design/` (`tools/make_mockups.py`): the main screen with the weather box, and the setup page with the City and units fields.

## Out of scope
Forecasts beyond today, rain alerts, hourly data.

## Acceptance checks
**Agent verifies:**
- [ ] Host tests: geocode and forecast parsing from recorded responses (commit them as fixtures), °F and °C, stale data, no city set, a city that isn't found
- [ ] On the board: a real fetch for the saved city writes `weather.json`; the box draws in the reserved space without overlapping the grid in a 5-row and a 6-row month
- [ ] Setup from the Mac (pre-approved) with a city and °C saves `city`, `lat`, `lon`, `temp_unit`; an unknown city is reported and the Wi-Fi still saves
- [ ] With the weather service unreachable (block its host), the wake still finishes, the tasks still update, and the box shows the last data
- [ ] Awake time with the weather fetch added, recorded

**Owner checklist (Josh):** in one sitting: set your city and units once from your phone's setup page; look at the weather box from across the room.

## Handoff must include
The API calls and response sizes, awake-time cost, how often the panel now refreshes because of the temperature, and anything T1 must keep (the wake order now has two fetches).
