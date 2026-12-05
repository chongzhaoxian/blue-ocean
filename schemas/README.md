Shared schemas for tool calls, findings, verdicts, store results, test cards, and run logs. Role B owns this directory.

Import `ToolEnvelope`, `Finding`, `Verdict`, `StoreResult`, `TestCard`, and
`RunLogLine` from `schemas`. Use `model_validate` for a dictionary and
`model_validate_json` for JSON. `model_dump(mode="json")` yields a dictionary
ready for existing tools and reviewer functions.

- Windows have inclusive `start` and `end` ISO weeks. Tool calls without a
  window use `null`. Unavailable estimates and interval bounds use `null`.
- A Finding has a subject object: empty for online, `categories` for stock,
  or `competitor_id` and `event_week` for competition. Evidence fields are
  lists of statements. Findings and verdicts link to tools through `call_ids`.
- `top_cause` is `null` for “no gap” and “gap found but inconclusive”.
- A Test card's `treated` object has `store_id`, plus `categories` for
  stock actions. `weeks` is the duration and `metric` is the display text.
- JSONL uses one flat record per line with `type` and `run_id`. Call
  `RunLogLine.model_validate_json(line)` and access the selected model on
  `.root` or call `model_dump()` for the flat record.

Verdict rule names come from `config.constants`. The reviewer evaluates the
rules in order. The run writer and coordinator manage record order and
references between records.
