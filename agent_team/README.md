# Agent team

## Demo model

Analysts, revisions, and the AI summary default to GPT-6.2 Sol with Fast
processing requested. The manager chat uses the same model and tier.
The independent reviewer still applies Role D’s deterministic rules.

## B2 analyst entry point

`await run_analyst(cause, writer, store_id, tools, model=...)` from
`agent_team.analysts` runs one of `online`, `stock`, or `competition`.
Pass an open B1 `RunLogWriter`. The analyst logs its tool calls and appends
one validated `Finding`, which it also returns. Findings can cite only calls
made by that analyst invocation.

## Live investigation and B6

Use `await run_live(world_path, store_id, seed=...)` from `agent_team.live`
to connect a DuckDB world to the agent coordinator. It returns the run log
path, store result, and validated summary. The app can configure SDK
credentials before calling it. The command-line entry point loads the API key
from the configured data directory and saves a validated summary alongside the log.

```sh
uv run python -m agent_team.live PATH_TO_WORLD STORE_ID --seed WORLD_SEED --runs-dir replay --run-id REPLAY_NAME
```

Repeat for the three demo stores, the judge store in each judge world, and
each held-out store. For the held-out batch, omit `--runs-dir` to keep logs
in the configured data folder. Use distinct run IDs for separate attempts.

The runner logs an empty rival directory and skips the competition finding
when there are no nearby openings. The frozen subject schema requires a
real rival and opening week. When multiple verdicts pass, the runner uses
coordinator order because the causes report different measures. Review
search reports unavailable until a Role D adapter is supplied as
`review_search` with the B2 tool signature.

The coordinator should bind tool adapters to the cleaned world before calling
this entry point. Supply a name-to-callable mapping. All adapters take
`store` and `call_id` as keyword arguments and return a team ToolEnvelope
or equivalent mapping. Additional arguments are:

| Tool | Additional arguments |
| --- | --- |
| `compare_with_peers` | `window` (mapping with inclusive ISO `start` and `end`), `aligned` |
| `before_after` | `event_week`, `placebo` |
| `search_reviews` | `cause` (bound by the analyst, not the model) |
| `channel_split`, `stock_history`, `nearby_competitors` | None |

Only the assigned tools are registered with the SDK. Tests use a scripted SDK
model and deterministic S05-shaped tool envelopes. No API key or world file
is needed for those tests.


## B3 coordinator entry point

Call `await run_investigation(header, has_gap=..., data_check=..., build_tools=...,
reviewer=..., summarize=...)` from `agent_team.coordinator`. Pass the scan's
holiday-aligned gap flag as `has_gap` and bind `data_check` to the chosen world.
`build_tools(quality)` receives the logged data-check envelope and returns
the tool adapters for B2. The coordinator defaults to the B2 analyst runner.

- `await reviewer(finding, writer)` returns a verdict or equivalent mapping.
  Use the writer for reviewer tool calls. The coordinator appends the verdict.
- `await summarize(result, verdicts, log_path=...)` runs after the store result is logged.
  The returned text is available as `investigation.summary`, not as a new
  JSONL record.
- If a flagged store has multiple accepted findings, pass a deterministic
  `rank_accepted(findings)` that returns one accepted cause. The coordinator
  does not choose a statistic or silently rank by analyst order.

## B4 reviewer and B5 summary

Pass `make_reviewer(review_tools, revise=...)` from `agent_team.reviewing`
as the coordinator's reviewer. Bind the D6 tool adapters to the selected
world. They receive D6's keyword arguments plus a generated `call_id`.
The rules own the result, rule name, and plain-language reason. The adapter
logs evidence and returns the final verdict for the coordinator to append.
To enable one send-back, use `make_revision_runner(analyst_tools, model=...)`.
A revision is a separate logged finding with a new ID. The final verdict
references that ID. If no nearby opening can support the competition finding,
the reviewer abstains and the coordinator continues with the other verdicts.
The nearby-competitor lookup remains in the log.

Pass `make_summary_agent(model=...)` from `agent_team.summary` as the
summarizer. It validates the logged finding claims and verdict reasons before
drafting. A bad draft gets one rewrite, then a template with no statistics.
An unsupported number in a finding or verdict fails validation. Rewriting
only the summary would leave the bad source statement in the replay.

Use `validate_replay_summary(log_path, text)` to check a summary intended for
replay. B5 returns summary text to the caller. It adds no JSONL record or
unagreed sidecar format. Model-free tests can pass a scripted draft through
`make_summarizer(draft)`.
