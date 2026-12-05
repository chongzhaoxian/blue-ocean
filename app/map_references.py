"""Attach map and display metadata to matching synthetic store locations."""

import json
from pathlib import Path


def with_map_references(sales: dict) -> dict:
    """Match by store ID and original coordinates without changing the analysis data."""
    references = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
    stores = []
    for store in sales["stores"]:
        entry = references.get(store["id"])
        if entry and [store.get("lat"), store.get("lon")] == entry["store"]:
            lat, lon = entry["pin"]
            store = store | {"map_reference": {"lat": lat, "lon": lon}}
            if display_format := entry.get("display_format"):
                store["display_store_format"] = display_format
        stores.append(store)
    return sales | {"stores": stores}
