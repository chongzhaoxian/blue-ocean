"""Shared constants from the F-D brief and approved planted scenarios."""

from datetime import date
from os import environ
from pathlib import Path

DATA_DIR = Path(environ.get("BO_DATA_DIR", "~/blue-ocean-data")).expanduser()

RADIUS_KM = 5
FIRST_WEEK = "2024-W01"
AS_OF_WEEK = "2026-W44"
SCAN_WEEKS = 26
NAIVE_WEEKS = 4
STEP_WEEKS = 6
HAC_LAGS = 8

# Rates and confidence levels are fractions. Percentile ranks use a 0–100 scale.
SCAN_GAP_MIN = -0.05
SCAN_CONF = 0.98
REVIEW_CONF = 0.95
PLACEBO_PCT = 5

REVIEW_RULES = {
    "online": ("online.online_growth", "online.combined_gap"),
    "stock": ("stock.no_stock_rise", "stock.spread_drop"),
    "competition": (
        "competition.pre_event_level",
        "competition.local_step",
        "competition.placebo",
    ),
}
ACCEPT_RULE = "accept.all_rules_passed"

CATEGORIES = ("A", "B", "C", "D", "E", "F")
HOLIDAY_DATES = {
    "chinese_new_year": (date(2024, 2, 10), date(2025, 1, 29), date(2026, 2, 17)),
    "hari_raya_aidilfitri": (date(2024, 4, 10), date(2025, 3, 31), date(2026, 3, 21)),
    "deepavali": (date(2024, 10, 31), date(2025, 10, 20), date(2026, 11, 8)),
}

NOISE_SD = 0.08
# These AR(1) parameters imply a weekly innovation standard deviation of about 2.9%.
DRIFT = {"rho": 0.7, "long_run_sd": 0.04}
FESTIVE_UPLIFT = {
    "default": 0.20,
    "weeks_before": 1,
    "overrides": {("S06", "deepavali"): 0.60},
}
CITY_TREND_2026 = -0.03
CITY_TREND_START_WEEK = "2026-W01"
ONLINE_SHARE = {
    "start_week": FIRST_WEEK,
    "initial_share": 0.15,
    "annual_increase": 0.02,
}
EFFECT_MAIN = -0.12
EFFECT_WEAK = -0.03
ONLINE_RISE_S01 = 0.50
ONLINE_RISE_START_WEEK = "2026-W16"
STOCK_S02 = {
    "categories": ("C", "D"),
    "sales_effect": -0.35,
    "baseline_oos_days": 0.3,
    "planted_oos_days": 2.5,
}
SEEDS = {
    "demo": 1,
    "scorecard": range(101, 131),
    "held_out_agent": 131,
    "judge": range(201, 207),
}
