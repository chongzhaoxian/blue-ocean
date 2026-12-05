"""Report competitor openings within a store's configured catchment."""

from pathlib import Path

import duckdb

from config.constants import RADIUS_KM
from tools._envelope import ToolEnvelope
from tools._rivals import rival_distances


def nearby_competitors(
    world_path: str | Path, store_id: str, *, call_id: str
) -> ToolEnvelope:
    """Read a world and return nearby competitors with opening weeks and distances.

    Takes a store ID and caller-supplied call ID. Covered by
    test_nearby_competitors_excludes_points_outside_radius.
    """
    with duckdb.connect(str(world_path), read_only=True) as connection:
        candidates = rival_distances(connection, store_id)
    nearby = candidates.loc[candidates["distance_km"] <= RADIUS_KM]
    competitors = nearby.sort_values(["distance_km", "competitor_id"]).to_dict("records")
    return {
        "call_id": call_id,
        "tool": "nearby_competitors",
        "inputs": {"store_id": store_id},
        "estimate": None,
        "low": None,
        "high": None,
        "n": len(competitors),
        "window": None,
        "details": {"competitors": competitors, "radius_km": RADIUS_KM},
    }
