`world.sql` defines the DuckDB tables shared by the fixture and the world generator.
Calendar weeks start on Monday as DuckDB dates. Rival opening weeks use ISO week
strings. Holiday names and dates are parallel lists. An absent mega-sale is NULL.

`fixture.sql` contains the SYNTHETIC F-A sample, including placeholder rows in
the public tables. To recreate the committed fixture, run this from the repo root
with the destination absent.

```sh
uv run python - <<'PY'
from pathlib import Path

import duckdb

fixture = Path("fixtures/world_fixture.duckdb")
if fixture.exists():
    raise SystemExit(f"Destination already exists: {fixture}")

with duckdb.connect(str(fixture)) as connection:
    connection.begin()
    for name in ("world.sql", "fixture.sql"):
        connection.execute((Path("generator/schema") / name).read_text())
    connection.commit()
PY
```

Consumers should open the fixture with `duckdb.connect(path, read_only=True)`.
