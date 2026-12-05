"""Check the calendar exports and the source dates used for holiday lookahead."""

import csv
import json
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest

from config.constants import AS_OF_WEEK, FIRST_WEEK, HOLIDAY_DATES
from generator.calendar import build_calendar


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture
def exports(tmp_path: Path) -> Path:
    build_calendar.build(FIRST_WEEK, AS_OF_WEEK, tmp_path)
    return tmp_path


def test_exports_cover_each_week_and_day_to_the_cutoff(exports: Path) -> None:
    first_day = date.fromisoformat(f"{FIRST_WEEK}-1")
    last_monday = date.fromisoformat(f"{AS_OF_WEEK}-1")
    week_count = (last_monday - first_day).days // 7 + 1
    assert week_count == 148

    weeks = [(first_day + timedelta(weeks=i)).isoformat() for i in range(week_count)]
    days = [(first_day + timedelta(days=i)).isoformat() for i in range(week_count * 7)]
    for filename in ("pub_calendar.csv", "asm_calendar.csv"):
        assert [row["week_start"] for row in read_csv(exports / filename)] == weeks
    for filename in ("pub_calendar_daily.csv", "asm_calendar_daily.csv"):
        assert [row["date"] for row in read_csv(exports / filename)] == days


def test_holiday_lookahead_is_in_the_source_and_respects_the_cutoff(exports: Path) -> None:
    first_deepavali, next_deepavali = HOLIDAY_DATES["deepavali"][-2:]
    hari_raya = HOLIDAY_DATES["hari_raya_aidilfitri"][-1]
    assert next_deepavali.isocalendar()[:2] == (2026, 45)
    weekly_by_holiday_date = {
        holiday_date: int(row["iso_week"])
        for row in read_csv(exports / "pub_calendar.csv")
        for holiday_date in json.loads(row["holiday_dates"])
    }
    assert weekly_by_holiday_date[first_deepavali.isoformat()] == 43
    assert weekly_by_holiday_date[hari_raya.isoformat()] == 12
    assert next_deepavali.isoformat() not in weekly_by_holiday_date

    source_events = read_csv(build_calendar.HERE / "calendar_events.csv")
    assert any(
        event["name"] == "Deepavali" and event["start_date"] == next_deepavali.isoformat()
        for event in source_events
    )

    lookahead = exports / "lookahead"
    build_calendar.build(FIRST_WEEK, "2026-W45", lookahead)
    last_week = read_csv(lookahead / "pub_calendar.csv")[-1]
    assert next_deepavali.isoformat() in json.loads(last_week["holiday_dates"])


def test_default_mega_sale_labels_are_preserved_in_both_exports(exports: Path) -> None:
    for filename in ("asm_calendar_daily.csv", "asm_calendar.csv"):
        labels = {row["mega_sale"] for row in read_csv(exports / filename) if row["mega_sale"]}
        assert labels == {"9.9", "10.10", "11.11", "12.12"}


def test_mega_sale_dates_and_labels_come_from_assumption_input(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shutil.copyfile(build_calendar.HERE / "calendar_events.csv", tmp_path / "calendar_events.csv")
    (tmp_path / "mega_sale_dates.csv").write_text("month,day,label\n1,2,1.02\n", encoding="utf-8")
    monkeypatch.setattr(build_calendar, "HERE", tmp_path)

    build_calendar.build(FIRST_WEEK, AS_OF_WEEK, tmp_path)

    daily_sales = {
        row["date"]: row["mega_sale"]
        for row in read_csv(tmp_path / "asm_calendar_daily.csv")
        if row["mega_sale"]
    }
    weekly_sales = {
        row["week_start"]: row["mega_sale"]
        for row in read_csv(tmp_path / "asm_calendar.csv")
        if row["mega_sale"]
    }
    first_day = date.fromisoformat(f"{FIRST_WEEK}-1")
    first_sale = first_day + timedelta(days=1)
    assert daily_sales[first_sale.isoformat()] == "1.02"
    assert weekly_sales[first_day.isoformat()] == "1.02"
    assert set(daily_sales.values()) == {"1.02"}
    assert set(weekly_sales.values()) == {"1.02"}
