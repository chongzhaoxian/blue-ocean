import json

from app.weekly_brief import local_event_window, logged_weekly_sales, weekly_sales
from datetime import date


def test_weekly_totals_compare_only_stores_with_a_prior_week(tmp_path):
    sales = {"periods": [{"recent": ["2026-10-26"], "prior": ["2025-10-27"]}], "stores": [
        {"id": "S01", "opened": None, "history": {"2026-10-26": 15000, "2025-10-27": 10000}},
        {"id": "S02", "opened": "2026-01-01", "history": {"2026-10-26": 10000, "2025-10-27": 8000}},
    ]}
    evidence = weekly_sales(sales=sales, monday="2026-10-26", call_id="test")
    assert evidence["details"]["sales_rm"] == 250
    assert evidence["details"]["matched_current_rm"] == 150
    assert evidence["estimate"] == 0.5
    actual = logged_weekly_sales(sales, "2026-10-26", tmp_path)
    _, call = [json.loads(line) for line in next(tmp_path.glob("*.jsonl")).read_text().splitlines()]
    assert call["call_id"] == actual.call_id
    assert call["window"] == {"start": "2026-W44", "end": "2026-W44"}


def test_public_event_windows_are_local_monday_through_sunday():
    assert local_event_window(date(2026, 12, 5)) == [
        ("Last week", date(2026, 11, 23), date(2026, 11, 29)),
        ("This week", date(2026, 11, 30), date(2026, 12, 6)),
        ("Next week", date(2026, 12, 7), date(2026, 12, 13)),
    ]
