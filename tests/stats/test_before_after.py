import sys
from datetime import date, timedelta
from pathlib import Path
from types import ModuleType

import duckdb
import numpy as np
import pandas as pd
import pytest

from config.constants import AS_OF_WEEK, EFFECT_MAIN, STEP_WEEKS
from tools.before_after import before_after


@pytest.fixture
def event_monday() -> date:
    as_of = date.fromisoformat(f"{AS_OF_WEEK}-1")
    return as_of - timedelta(weeks=2 * STEP_WEEKS)


@pytest.fixture
def world_path(tmp_path: Path, event_monday: date) -> Path:
    path = tmp_path / "world.duckdb"
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            "CREATE TABLE syn_stores (store_id VARCHAR, lat DOUBLE, lon DOUBLE)"
        )
        connection.executemany(
            "INSERT INTO syn_stores VALUES (?, ?, ?)",
            [
                ("target", 3.15, 101.70),
                ("control", 3.15, 101.80),
                ("exposed", 3.15, 101.90),
                ("incomplete", 3.15, 102.00),
            ],
        )
        connection.execute(
            "CREATE TABLE syn_competitors (competitor_id VARCHAR, name VARCHAR, lat DOUBLE, lon DOUBLE, open_week VARCHAR)"
        )
        # The exposed peer has an opening during the event window. The control
        # has an opening just outside it.
        connection.executemany(
            "INSERT INTO syn_competitors VALUES (?, ?, ?, ?, ?)",
            [
                ("near", "Rival A", 3.15, 101.90, event_monday.strftime("%G-W%V")),
                (
                    "late",
                    "Rival B",
                    3.15,
                    101.80,
                    (event_monday + timedelta(weeks=STEP_WEEKS)).strftime("%G-W%V"),
                ),
            ],
        )
    return path


@pytest.fixture
def gap_series(event_monday: date) -> dict[str, pd.Series]:
    weeks = pd.date_range(
        event_monday - timedelta(weeks=STEP_WEEKS),
        periods=2 * STEP_WEEKS,
        freq="W-MON",
    )
    offsets = np.arange(STEP_WEEKS) * 0.001
    centered = offsets - offsets.mean()
    stable = pd.Series(np.tile(centered, 2), index=weeks)
    target = stable.copy()
    target.iloc[STEP_WEEKS:] += EFFECT_MAIN
    control = stable.copy()
    control.iloc[STEP_WEEKS:] += 0.01
    return {
        "target": target,
        "control": control,
        "exposed": stable,
        "incomplete": stable.iloc[:-1],
    }


@pytest.fixture
def stub_d1(monkeypatch: pytest.MonkeyPatch, gap_series: dict[str, pd.Series]) -> None:
    # The D3 worktree can run in isolation before D1 merges.
    d1 = ModuleType("tools.compare_with_peers")

    def weekly_gaps(connection, store_id: str, *, aligned: bool) -> pd.Series:
        assert aligned
        with pytest.raises(duckdb.Error, match="read-only"):
            connection.execute("CREATE TABLE unwanted (id INT)")
        return gap_series[store_id]

    def peers(connection, store_id: str) -> tuple[str, ...]:
        assert store_id == "target"
        return ("control", "exposed", "incomplete")

    def comparison_calendar(weeks: pd.DatetimeIndex, *, aligned: bool) -> pd.DatetimeIndex:
        assert aligned
        return weeks

    d1.comparison_calendar = comparison_calendar
    d1.weekly_gaps = weekly_gaps
    d1.peers = peers
    monkeypatch.setitem(sys.modules, d1.__name__, d1)


@pytest.mark.usefixtures("stub_d1")
def test_step_starts_in_event_week_with_a_negative_interval(
    world_path: Path, event_monday: date
) -> None:
    event_week = event_monday.strftime("%G-W%V")
    result = before_after(world_path, "target", event_week, call_id="step")
    assert result["call_id"] == "step"
    assert result["tool"] == "before_after"
    assert result["inputs"]["event_week"] == event_week
    assert result["n"] == 2 * STEP_WEEKS
    assert result["estimate"] == pytest.approx(EFFECT_MAIN)
    assert result["low"] < result["estimate"] < result["high"] < 0
    assert result["details"]["pre_event"]["estimate"] == pytest.approx(0)
    assert result["details"]["placebo_steps"] == []


@pytest.mark.usefixtures("stub_d1")
def test_ongoing_decline_has_negative_pre_level_and_no_step(
    world_path: Path, event_monday: date, gap_series: dict[str, pd.Series]
) -> None:
    gap_series["target"].iloc[:] = EFFECT_MAIN
    result = before_after(
        world_path, "target", event_monday.strftime("%G-W%V"), call_id="already-down"
    )
    pre_event = result["details"]["pre_event"]
    assert pre_event["n"] == STEP_WEEKS
    assert pre_event["estimate"] == pytest.approx(EFFECT_MAIN)
    assert pre_event["high"] < 0
    assert result["estimate"] == 0
    assert result["low"] <= 0 <= result["high"]


@pytest.mark.usefixtures("stub_d1")
def test_placebo_skips_exposed_peers_and_incomplete_windows(
    world_path: Path, event_monday: date
) -> None:
    result = before_after(
        world_path,
        "target",
        event_monday.strftime("%G-W%V"),
        placebo=True,
        call_id="placebo",
    )
    assert result["details"]["placebo_steps"] == pytest.approx([0.01])


@pytest.mark.parametrize("missing_side", ["pre", "post"])
@pytest.mark.usefixtures("stub_d1")
def test_missing_weeks_are_not_filled_or_replaced(
    world_path: Path,
    event_monday: date,
    gap_series: dict[str, pd.Series],
    missing_side: str,
) -> None:
    missing_index = 0 if missing_side == "pre" else -1
    series = gap_series["target"]
    gap_series["target"] = series.drop(series.index[missing_index])
    result = before_after(
        world_path, "target", event_monday.strftime("%G-W%V"), call_id="incomplete"
    )
    assert result["n"] == 2 * STEP_WEEKS - 1
    assert result["estimate"] is None
    assert result["low"] is None
    assert result["high"] is None
    pre_event = result["details"]["pre_event"]
    if missing_side == "pre":
        assert pre_event["estimate"] is None
    else:
        assert pre_event["estimate"] == pytest.approx(0)


@pytest.mark.usefixtures("stub_d1")
def test_future_weeks_do_not_count_even_if_present(
    world_path: Path, gap_series: dict[str, pd.Series]
) -> None:
    after_as_of = date.fromisoformat(f"{AS_OF_WEEK}-1") + timedelta(weeks=1)
    gap_series["target"].index = pd.date_range(
        after_as_of - timedelta(weeks=STEP_WEEKS),
        periods=2 * STEP_WEEKS,
        freq="W-MON",
    )
    result = before_after(
        world_path, "target", after_as_of.strftime("%G-W%V"), call_id="future"
    )
    assert result["n"] == STEP_WEEKS
    assert result["estimate"] is None


def test_real_holiday_alignment_retains_eligible_pre_event_weeks(tmp_path: Path) -> None:
    from config.constants import FIRST_WEEK

    world = tmp_path / "holiday-aligned.duckdb"
    first = date.fromisoformat(f"{FIRST_WEEK}-1")
    latest = date.fromisoformat(f"{AS_OF_WEEK}-1")
    opening = date(2026, 4, 27)
    store_ids = ("target", "control", "peer")
    with duckdb.connect(str(world)) as connection:
        connection.execute(
            "CREATE TABLE syn_stores "
            "(store_id VARCHAR, area_type VARCHAR, lat DOUBLE, lon DOUBLE)"
        )
        connection.executemany(
            "INSERT INTO syn_stores VALUES (?, 'city centre', ?, ?)",
            [(store_id, 3.15, 101.70 + 0.1 * index)
             for index, store_id in enumerate(store_ids)],
        )
        connection.execute(
            "CREATE TABLE syn_competitors "
            "(competitor_id VARCHAR, name VARCHAR, lat DOUBLE, lon DOUBLE, open_week VARCHAR)"
        )
        connection.execute(
            "CREATE TABLE syn_sales (store_id VARCHAR, week_start DATE, "
            "category VARCHAR, units INTEGER, value_rm DOUBLE)"
        )
        connection.executemany(
            "INSERT INTO syn_sales VALUES (?, ?, 'A', 1, ?)",
            [
                (store_id, week.date(),
                 100 * (1 + EFFECT_MAIN) if store_id == "target" and week.date() >= opening else 100)
                for store_id in store_ids
                for week in pd.date_range(first, latest, freq="W-MON")
            ],
        )

    result = before_after(
        world, "target", opening.strftime("%G-W%V"), placebo=True, call_id="real-alignment"
    )
    assert result["estimate"] == pytest.approx(EFFECT_MAIN)
    assert result["high"] < 0
    assert result["details"]["pre_event"]["estimate"] == pytest.approx(0)
    assert result["details"]["pre_event"]["n"] == STEP_WEEKS - 2
    assert len(result["details"]["placebo_steps"]) == len(store_ids) - 1
    assert result["details"]["missing_weeks"] == []
