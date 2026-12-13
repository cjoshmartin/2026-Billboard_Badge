# Endpoint comparison (Q-3, Q-4, Q-5)

Run 2026-12-13T09:51:05+00:00, user zone America/Matamoros, today 2026-12-13. Test tasks by number (spike plan §5, phase 3).

| Method | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | right |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| project-data | ok | ok | ok | ok | ok | ok (returned, client drops) | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok (returned, client drops) | 16/16 |
| filter | ok | ok | ok | ok | ok | ok | MISSING | ok | ok | ok | ok | ok | ok | ok | ok | ok | 15/16 |
| filter-all | ok | ok | ok | ok | ok | ok (returned, client drops) | ok | ok | ok | ok | ok | ok | ok | ok | ok | ok (returned, client drops) | 16/16 |
| undone | ok | ok | MISSING | ok | ok | ok | MISSING | ok | ok | ok | ok | ok | ok | ok | ok | ok | 14/16 |
| search | MISSING | MISSING | MISSING | MISSING | MISSING | ok | MISSING | MISSING | MISSING | MISSING | MISSING | ok | MISSING | MISSING | MISSING | ok | 3/16 |
| search-all | MISSING | MISSING | MISSING | MISSING | MISSING | ok | MISSING | MISSING | MISSING | MISSING | MISSING | ok | MISSING | MISSING | MISSING | ok | 3/16 |

Expected: 1=dated, 2=dated, 3=dated, 4=dated, 5=dated, 6=hidden, 7=anytime, 8=dated, 9=dated, 10=dated, 11=dated, 12=hidden, 13=dated, 14=dated, 15=dated, 16=hidden

## Whole account (counts only)

| Method | calls | bytes | ms | tasks returned | would show | not in project-data | in project-data but missing | notes |
|---|---|---|---|---|---|---|---|---|
| project-data | 6 | 26088 | 3886 | 49 | 47 | 0 | 0 | 4 lists read, 0 closed/NOTE lists skipped |
| filter | 1 | 12033 | 647 | 23 | 23 | 0 | 24 |  |
| filter-all | 1 | 24979 | 823 | 49 | 47 | 0 | 0 |  |
| undone | 4 | 10992 | 2568 | 21 | 21 | 0 | 26 | projectIds [inbox]: HTTP 200, 2 tasks; one 31-day range: HTTP 200, 0 tasks |
| search | 1 | 2 | 649 | 0 | 0 | 0 | 47 | empty: keywords may be required |
| search-all | 1 | 2 | 662 | 0 | 0 | 0 | 47 | empty: keywords may be required |

Rate-limit headers seen: none

## Dates as stored (Q-6), from project-data

| # | sent dueDate | sent zone | returned dueDate | returned startDate | timeZone | isAllDay | local date (rule) |
|---|---|---|---|---|---|---|---|
| 1 | 2026-12-13T06:00:00+0000 | America/Matamoros | 2026-12-13T06:00:00.000+0000 | 2026-12-13T06:00:00.000+0000 | America/Matamoros | True | 2026-12-13  |
| 2 | 2026-12-13T21:30:00+0000 | America/Matamoros | 2026-12-13T21:30:00.000+0000 | 2026-12-13T21:30:00.000+0000 | America/Matamoros | False | 2026-12-13 15:30 |
| 3 | 2026-11-10T06:00:00+0000 | America/Matamoros | 2026-11-10T06:00:00.000+0000 | 2026-11-10T06:00:00.000+0000 | America/Matamoros | True | 2026-11-10  |
| 4 | 2026-12-10T06:00:00+0000 | America/Matamoros | 2026-12-10T06:00:00.000+0000 | 2026-12-10T06:00:00.000+0000 | America/Matamoros | True | 2026-12-10  |
| 5 | 2026-12-28T06:00:00+0000 | America/Matamoros | 2026-12-28T06:00:00.000+0000 | 2026-12-28T06:00:00.000+0000 | America/Matamoros | True | 2026-12-28  |
| 6 | 2027-01-05T06:00:00+0000 | America/Matamoros | 2027-01-05T06:00:00.000+0000 | 2027-01-05T06:00:00.000+0000 | America/Matamoros | True | 2027-01-05  |
| 7 |  |  |  |  | America/Matamoros | False |   |
| 8 | 2026-12-14T06:00:00+0000 | America/Matamoros | 2026-12-14T06:00:00.000+0000 | 2026-12-14T06:00:00.000+0000 | America/Matamoros | True | 2026-12-14  |
| 9 | 2026-12-14T06:00:00+0000 | America/Matamoros | 2026-12-14T06:00:00.000+0000 | 2026-12-14T06:00:00.000+0000 | America/Matamoros | True | 2026-12-14  |
| 10 | 2026-12-13T15:00:00+0000 | Asia/Tokyo | 2026-12-13T15:00:00.000+0000 | 2026-12-13T15:00:00.000+0000 | Asia/Tokyo | True | 2026-12-14  |
| 11 | 2026-12-15T06:00:00+0000 | America/Matamoros | 2026-12-15T06:00:00.000+0000 | 2026-12-15T06:00:00.000+0000 | America/Matamoros | True | 2026-12-15  |
| 12 | 2026-12-13T06:00:00+0000 | America/Matamoros | 2026-12-13T06:00:00.000+0000 | 2026-12-13T06:00:00.000+0000 | America/Matamoros | True | 2026-12-13  |
| 13 | 2026-12-14T06:00:00+0000 | America/Matamoros | 2026-12-14T06:00:00.000+0000 | 2026-12-14T06:00:00.000+0000 | America/Matamoros | True | 2026-12-14  |
| 14 | 2026-12-14T00:00:00+0000 | Asia/Tokyo | 2026-12-14T00:00:00.000+0000 | 2026-12-14T00:00:00.000+0000 | Asia/Tokyo | False | 2026-12-13 18:00 |
| 15 | 2026-12-14T06:00:00+0000 | America/Matamoros | 2026-12-14T06:00:00.000+0000 | 2026-12-14T06:00:00.000+0000 | America/Matamoros | True | 2026-12-14  |
| 16 | 2027-01-03T06:00:00+0000 | America/Matamoros | 2027-01-03T06:00:00.000+0000 | 2027-01-03T06:00:00.000+0000 | America/Matamoros | True | 2027-01-03  |

Task 9 items (Q-7): [{"title": "open item", "status": 0}, {"title": "ticked item", "status": 1}]
Task 8 (Q-7): repeatFlag 'RRULE:FREQ=WEEKLY;INTERVAL=1;BYDAY=MO', repeatFrom None, dueDate 2026-12-14T06:00:00.000+0000
