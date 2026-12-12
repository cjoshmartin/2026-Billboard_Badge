"""cal/source_demo.py: fixture tasks moved around today, as C-1."""

import pytest

from cal import contracts as C
from cal import source_demo as S


@pytest.mark.parametrize("ymd", [(1970, 1, 1), (2000, 2, 29), (2026, 12, 12), (2027, 8, 31), (2100, 3, 1)])
def test_day_numbers_roundtrip(ymd):
    assert S.civil_from_days(S.days_from_civil(*ymd)) == ymd


def test_day_numbers_match_python():
    import datetime as dt

    base = dt.date(1970, 1, 1)
    for d in (dt.date(2026, 12, 12), dt.date(2028, 2, 29), dt.date(1999, 12, 31)):
        assert S.days_from_civil(d.year, d.month, d.day) == (d - base).days


def test_on_the_fixture_day_nothing_moves(fixture):
    tasks = S.fetch((2026, 12, 12, 12, 0, 5))
    assert tasks == fixture("tasks_dec2026")["tasks"]


def test_moves_with_today_and_keeps_spacing(fixture):
    tasks = S.fetch((2027, 3, 4, 7, 0, 3))
    titles = {t["title"]: t for t in tasks}
    # 12 Dec -> 4 Mar is +82 days: "Order SAO parts" was due on the fixture's today
    assert titles["Order SAO parts"]["due"] == "2027-03-04"
    assert titles["Renew car registration"]["due"] == "2027-02-18"  # still overdue, 14 days back
    assert all(t["due"] <= "2027-03-31" for t in tasks)


def test_drops_tasks_past_the_end_of_the_month():
    tasks = S.fetch((2026, 12, 25, 12, 0, 4))  # +13 days: 22 Dec .. 31 Dec land in January
    assert all(t["due"] <= "2026-12-31" for t in tasks)
    assert len(tasks) < 15


def test_epoch_now_is_read_as_utc():
    noon_utc = S.days_from_civil(2026, 12, 12) * 86400 + 12 * 3600
    assert S.fetch(noon_utc) == S.fetch((2026, 12, 12, 7, 0, 5))


def test_doc_is_valid_c1_and_undated_kept():
    doc = S.tasks_doc((2026, 12, 20, 12, 0, 6), fetched_at=1797000000, fixture="tasks_light_month")
    assert C.tasks_errors(doc) == []
    assert sum(1 for t in doc["tasks"] if t["due"] is None) == 3


def test_other_fixtures_anchor_on_their_fetched_at():
    tasks = S.fetch((2027, 8, 14, 12, 0, 5), fixture="tasks_month_6_rows")
    assert any(t["due"] == "2027-08-31" for t in tasks)


def test_write(data_dir):
    import json

    p = data_dir / "tasks.json"
    S.write((2026, 12, 12, 12, 0, 5), fetched_at=1797094800, path=str(p))
    doc = json.loads(p.read_text())
    assert C.validate_tasks(doc) and len(doc["tasks"]) == 15


def test_connected():
    assert S.connected() is True
