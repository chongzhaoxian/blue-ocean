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
