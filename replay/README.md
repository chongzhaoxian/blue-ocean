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
