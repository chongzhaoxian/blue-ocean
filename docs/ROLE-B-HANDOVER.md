# Role B handover

The F-B contracts are on `codex/f-b` in [draft PR #35](https://github.com/chongzhaoxian/blue-ocean/pull/35). Use the [schema README](../schemas/README.md) and [schema tests](../tests/agent_team/test_schemas.py) as the contract reference. The earlier data-workspace draft uses a different API and is not the implementation to copy into B1.

From the repository root, set up and run the tests with the commands in [AGENTS.md](../AGENTS.md):

```powershell
uv sync --python 3.11
uv run python -m pytest --import-mode=importlib
```

F-B imports the reviewer rule names from `config.constants`, supplied by [F-D PR #2](https://github.com/chongzhaoxian/blue-ocean/pull/2). A checkout without that module cannot collect the schema tests. Live agent calls and end-to-end replay still need verification.

## Next task — B1 run log and replay

Follow [the Role B brief](briefs/B-agents.md#b1-run-log-and-replay-1100). Start with tests for a log round-trip, invalid-record rejection, and isolation between concurrent runs. Use temporary directories in tests.

1. Add the writer in `agent_team/`. Validate each record with `schemas.RunLogLine` before appending one flat JSON object per line to `runs/<run_id>.jsonl`. Write the run header first and keep runs in separate files.
2. Add the reader in `replay/`. Validate each line with `RunLogLine.model_validate_json`, preserve order, and report malformed records with file and line number. Check that the header comes first and each record has its run ID.
3. Add the tool wrapper. Assign a `call_id`, use the tool-call record's `run_id`, `agent`, and `at` fields, and return the logged evidence to the caller. Use a synthetic data-check fixture.
4. Run the tests and give Role C a sample JSONL log and the reader entry point for the trace panel.

B1 can run with fixtures and file I/O. It does not need live API calls or finished statistics tools. Leave deferred decisions about summary storage and revised findings out of B1 unless an interface change is agreed. The Role B brief covers analysts, coordination, review, and demo replays after B1.
