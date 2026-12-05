import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from config import constants


def test_analysis_constants_match_freeze() -> None:
    assert constants.RADIUS_KM == 5
    assert constants.FIRST_WEEK == "2024-W01"
    assert constants.AS_OF_WEEK == "2026-W44"
    assert constants.SCAN_WEEKS == 26
    assert constants.NAIVE_WEEKS == 4
    assert constants.STEP_WEEKS == 6
    assert constants.HAC_LAGS == 8
    assert constants.SCAN_GAP_MIN == -0.05
    assert constants.SCAN_CONF == 0.98
    assert constants.REVIEW_CONF == 0.95
    assert constants.PLACEBO_PCT == 5


def test_scan_has_enough_history_for_year_over_year_comparison() -> None:
    first_monday = date.fromisoformat(f"{constants.FIRST_WEEK}-1")
    as_of_monday = date.fromisoformat(f"{constants.AS_OF_WEEK}-1")

    assert as_of_monday - timedelta(weeks=constants.SCAN_WEEKS) > (
        first_monday + timedelta(weeks=52)
    )


def test_generator_values_match_freeze() -> None:
    assert constants.CATEGORIES == ("A", "B", "C", "D", "E", "F")
    assert constants.NOISE_SD == 0.08
    assert constants.DRIFT == {"rho": 0.7, "long_run_sd": 0.04}
    assert constants.FESTIVE_UPLIFT == {
        "default": 0.20,
        "weeks_before": 1,
        "overrides": {("S06", "deepavali"): 0.60},
    }
    assert constants.CITY_TREND_2026 == -0.03
    assert constants.CITY_TREND_START_WEEK == "2026-W01"
    assert constants.ONLINE_SHARE == {
        "start_week": "2024-W01",
        "initial_share": 0.15,
        "annual_increase": 0.02,
    }
    assert constants.EFFECT_MAIN == -0.12
    assert constants.EFFECT_WEAK == -0.03
    assert constants.ONLINE_RISE_S01 == 0.50
    assert constants.ONLINE_RISE_START_WEEK == "2026-W16"
    assert constants.STOCK_S02 == {
        "categories": ("C", "D"),
        "sales_effect": -0.35,
        "baseline_oos_days": 0.3,
        "planted_oos_days": 2.5,
    }
    assert constants.SEEDS == {
        "demo": 1,
        "scorecard": range(101, 131),
        "held_out_agent": 131,
        "judge": range(201, 207),
    }


def test_reviewer_rules_keep_the_frozen_order() -> None:
    assert constants.REVIEW_RULES == {
        "online": ("online.online_growth", "online.combined_gap"),
        "stock": ("stock.no_stock_rise", "stock.spread_drop"),
        "competition": (
            "competition.pre_event_level",
            "competition.local_step",
            "competition.placebo",
        ),
    }
    assert constants.ACCEPT_RULE == "accept.all_rules_passed"


def test_holiday_dates_match_approved_calendar() -> None:
    assert constants.HOLIDAY_DATES == {
        "chinese_new_year": (date(2024, 2, 10), date(2025, 1, 29), date(2026, 2, 17)),
        "hari_raya_aidilfitri": (
            date(2024, 4, 10),
            date(2025, 3, 31),
            date(2026, 3, 21),
        ),
        "deepavali": (date(2024, 10, 31), date(2025, 10, 20), date(2026, 11, 8)),
    }


@pytest.mark.parametrize("use_override", [False, True])
def test_data_dir_at_import(tmp_path: Path, use_override: bool) -> None:
    env = os.environ.copy()
    home_dir = tmp_path / "home"
    env.update(HOME=str(home_dir), USERPROFILE=str(home_dir))
    env.pop("BO_DATA_DIR", None)
    expected = home_dir / "blue-ocean-data"
    if use_override:
        env["BO_DATA_DIR"] = "~/custom data"
        expected = home_dir / "custom data"

    import_data_dir = "from config.constants import DATA_DIR; print(DATA_DIR)"
    result = subprocess.run(
        [sys.executable, "-c", import_data_dir],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )

    assert Path(result.stdout.rstrip("\n")) == expected
