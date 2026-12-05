# Agent team

## B2 analyst entry point

`await run_analyst(cause, writer, store_id, tools, model=...)` from
`agent_team.analysts` runs one of `online`, `stock`, or `competition`.
Pass an open B1 `RunLogWriter`. The analyst logs its tool calls and appends
one validated `Finding`, which it also returns. Findings can cite only calls
made by that analyst invocation.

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
is needed for those tests. The adapters are not yet wired to Role D's tools.


## B3 coordinator entry point

Call `await run_investigation(header, has_gap=..., data_check=..., build_tools=...,
reviewer=..., summarize=...)` from `agent_team.coordinator`. Pass the scan's
holiday-aligned gap flag as `has_gap` and bind `data_check` to the chosen world.
`build_tools(quality)` receives the logged data-check envelope and returns
the tool adapters for B2. The coordinator defaults to the B2 analyst runner.

- `await reviewer(finding, writer)` returns a verdict or equivalent mapping.
  Use the writer for reviewer tool calls. The coordinator appends the verdict.
- `await summarize(result, verdicts)` runs after the store result is logged.
  The returned text is available as `investigation.summary`, not as a new
  JSONL record.
- If a flagged store has multiple accepted findings, pass a deterministic
  `rank_accepted(findings)` that returns one accepted cause. The coordinator
  does not choose a statistic or silently rank by analyst order.
