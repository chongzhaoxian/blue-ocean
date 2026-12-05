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
