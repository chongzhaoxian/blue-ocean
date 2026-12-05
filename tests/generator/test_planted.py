from pathlib import Path

from generator.build_planted import build
from config.constants import SEEDS
from tools.data_check import data_check
from tools.compare_with_peers import scan


def test_demo_world(tmp_path):
    path = build(tmp_path, SEEDS["demo"])
    duplicate = data_check(path, call_id="quality")["details"]["duplicate_store_weeks"]
    assert duplicate == [{"store_id": "S05", "week": "2026-W30", "removed_rows": 6}]
    flags = {r["store_id"]: r["flagged"] for r in scan(path, call_id="scan")["details"]["stores"]}
    assert len(flags) == 20
    assert flags["S05"] and flags["S08"] and not flags["S07"]
