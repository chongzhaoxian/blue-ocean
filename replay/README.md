# Saved run playback

Role B owns this directory. The B1 reader can be used without an API key:

```python
from replay.reader import read_run

for line in read_run("replay/sample-b1.jsonl"):
    record = line.model_dump(mode="json")
    print(record["type"], record["run_id"])
```

Records appear in file order. `ReplayError` identifies the file and line for
an invalid record, misplaced header, or mismatched run ID. The sample is
synthetic fixture data, not a live or judge replay.

To write runs, use `agent_team.run_log.RunLogWriter` as a context manager
with a run header. Its default location is `DATA_DIR / "runs"`. Use
`call_logged_tool(writer, agent, tool, **kwargs)` for synchronous tools
that accept a `call_id` keyword and return a tool envelope.

## Synthetic fixture replay and summaries

`s05-demo-seed-fixture.jsonl` replays the saved analyst findings and tool
evidence from the generator mini run. The coordinator reran the fixture's
data check and store scan, and the reviewer reran its checks against the
mini DuckDB fixture. The competition verdict is
`rejected` with `competition.pre_event_level`. This fixture replay uses
saved analyst findings and a locally drafted summary. The full demo-world
run is pending.

| Summary | Run log, relative to the repository root |
| --- | --- |
| `sample-b1.summary.txt` | `replay/sample-b1.jsonl` |
| `s05-b2-mini.summary.txt` | `artifacts-b2-5aa9e611/mini.jsonl` |
| `s05-generator-b1-b2-mini.summary.txt` | `runs/generator-b1-b2-79c3b706/mini.jsonl` |
| `s05-demo-seed-fixture.summary.txt` | `replay/s05-demo-seed-fixture.jsonl` |

Each summary was checked with `validate_replay_summary` against its paired
log. The historical mini logs are local inputs.


## Verify B1–B6 without an API key

From a clean checkout, install the locked dependencies and run the Role B
suite. The SDK-facing tests use scripted responses, and the B6 smoke test
runs the deterministic fallback against the checked-in DuckDB fixture. The
suite also validates the saved demo and judge replay summaries.

```powershell
uv sync --locked --python 3.11
uv run --locked python -m pytest --import-mode=importlib tests/agent_team
```

### Regenerate the full B6 fallback batch

From the repository root, choose a fresh output directory under the ignored
`runs/` folder. These commands do not load credentials or call an API.

```powershell
uv run python -m generator.build_planted --output runs/b6/worlds
uv run python -m replay.fallback runs/b6/worlds runs/b6/replays
```

The fallback uses deterministic evidence selection, D6 verdict rules, and a
validated template summary. It writes schema-validated JSONL and a paired
`.summary.txt` for the demo stores, six judge worlds, and the held-out stores.
It does not exercise live model reasoning or certify playback in the app.
Do not overwrite an existing run directory when regenerating the bundle.

The nine demo and judge fallback pairs are saved in `replay/b6-fallback/`.
The same commands regenerate the twenty held-out pairs for scoring. Those
held-out outputs are local artifacts, not part of the demo replay bundle.
