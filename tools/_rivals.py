"""Read and project competitors relative to a store in Greater Kuala Lumpur."""

import duckdb
import numpy as np
import pandas as pd
from pyproj import Transformer


def rival_distances(
    connection: duckdb.DuckDBPyConnection, store_id: str
) -> pd.DataFrame:
    """Return the competitors' identities, opening weeks, and distances in km."""
    store = connection.execute(
        "SELECT lon, lat FROM syn_stores WHERE store_id = ?", [store_id]
    ).fetchone()
    if store is None:
        raise ValueError(f"Unknown store: {store_id}")

    rivals = connection.execute(
        "SELECT competitor_id, name, lon, lat, open_week "
        "FROM syn_competitors ORDER BY competitor_id"
    ).fetchdf()
    # Convert WGS84 coordinates to metres in the local UTM grid.
    project = Transformer.from_crs("EPSG:4326", "EPSG:32647", always_xy=True)
    store_easting, store_northing = project.transform(*store)
    easting, northing = project.transform(
        rivals.pop("lon").to_numpy(), rivals.pop("lat").to_numpy()
    )
    rivals["distance_km"] = np.hypot(
        easting - store_easting, northing - store_northing
    ) / 1000
    return rivals
