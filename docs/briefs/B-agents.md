# Role B briefs: agents, run logs and replay

## For the agent: the role's goal and acceptance criteria
Read this section before every task in this file. Your person owns role B and is the team's integrator: they keep main working and decide scope disputes.

**Goal.** Build the AI part. Three analyst agents each test one cause, and a reviewer agent challenges them using D's fixed rules. A fixed coordinator runs them in order. Every step is written to a run log that the app can replay. The AI plans, chooses checks and explains; it never calculates a number itself.

**What others wait for (deliver on time, even if rough)**
| By | Deliver | To |
|---|---|---|
| 10:10 | The skeleton pushed to main (F-B) | Everyone, before their first task |
| 10:45 | The schemas (F-B) | A, C, D |
| 12:00 | The run-log writer, replay reader and logging wrapper (B1) | C's trace panel, D6 |
| 1:15 | A real run of S05 on the demo world, end to end (B3, B4) | C3, the thin slice |
| 3:15pm | A full agent run of all 20 stores on seed 131 (the held-out world), started in the background when A delivers it (about 2:15pm) | D7 |
| 3:00pm | Replays for S05, S08 and S07 (B6) | C6, the backup video |
| 3:00pm | Replays for the 6 judge worlds (B6) | C5 |
| 12:00, 1:30, 2:30 | A fresh clone of main that runs end to end | The team |

**Acceptance criteria (the role is done when every box is ticked)**
- [ ] The coordinator runs a fixed order: data check, three analysts, reviewer for each Finding, store result, summary (test).
- [ ] Each analyst returns a schema-valid Finding with its subject as the schema requires (empty for online); every call_id in it exists in the run log (test).
- [ ] The S05 run log shows data_check removing the duplicated W30.
- [ ] An analyst cannot call another analyst's tools, and no agent can open `sealed/` (tests).
- [ ] The reviewer's verdict always equals the rule result, and a Finding is sent back at most once (tests).
- [ ] On the demo world, S05's competition Finding is rejected with `competition.pre_event_level` and its online Finding is accepted.
- [ ] S08 returns "gap found, cause inconclusive"; S07 returns "no gap".
- [ ] A summary containing a number not in the run log is rejected (test); every saved replay's summary passes.
- [ ] A run on the demo world finishes in under 90 seconds.
- [ ] Each replay plays end to end with Wi-Fi off; the app's live mode works with the API key.
- [ ] Main runs from a fresh clone using only the commands in AGENTS.md.

**Never**
- Let a model decide a verdict or produce a number; numbers come from tools and verdicts from D's rules.
- Put the API key anywhere except the `.env` file in the data folder.
- Merge a pull request with failing tests.

**If behind (decide as integrator, then tell the team on the Team board):** follow the cut order in day-plan.md. The summary writer goes before the send-back. If the slice is not working at 2:15pm, demo the statistics path plus a labelled replay.

**Stop and ask your person when** a task needs an API key, a new dependency, a change to `schemas/` or `config/` (open an `interface-change` issue and ask your person to get the whole team's agreement in chat) (any time for `config/`, after 11:00 for `schemas/`), or a change in another role's folder.

**If the team has three people,** the "Three-person variant" in day-plan.md overrides this section's tasks, deadlines and folders.

Every brief may edit only `agent_team/`, `replay/`, `tests/agent_team/` and `codex-log/<brief>.md`, plus `runs/` in the data folder (`~/blue-ocean-data/`). Every brief relies on the frozen schemas (F-B) and the tool envelope. Until D's tools merge, use stub tools that return fixed envelopes read from the fixture.

## B1. Run log and replay (11:00)
- **Goal:**
  - A run-log writer that appends schema-valid lines to `runs/<run_id>.jsonl`.
  - A replay reader that returns the run's records in order.
  - A tool wrapper that gives every tool call a call_id and logs it.
- **Tests first:**
  - a written log round-trips through the reader;
  - an invalid record is refused;
  - two runs writing at the same time do not corrupt each other.
- **Done when:** C's trace panel can read any run log.

## B2. Analyst agents (11:00)
- **Goal:** three analyst agents with the OpenAI Agents SDK.
  - Online shift may use compare_with_peers, channel_split and search_reviews.
  - Stock may use compare_with_peers, stock_history and search_reviews.
  - Competition may use compare_with_peers, nearby_competitors, before_after and search_reviews.
  - Each agent chooses its own windows and comparisons and returns one Finding through structured output.
  - Each Finding fills its subject: the named categories (stock), or the competitor and its opening week (competition).
  - Instructions forbid stating any number that did not come from a tool.
- **Tests first** (with stubs):
  - each analyst returns a schema-valid Finding;
  - every Finding's call_ids exist in the run log;
  - an analyst cannot call another analyst's tools.
- **Done when:** all three run on the fixture mini S05 store.

## B3. Coordinator (after B1 and B2)
- **Goal:** a fixed sequence, not a model.
  1. data_check.
  2. The three analysts.
  3. The reviewer, for each Finding.
  4. The store result.
  5. The summary writer.

  Then write the whole run to the log, including the world seed and mode (live or replay).
- **Tests first:**
  - the order of the log lines is fixed;
  - the store result follows the rules (no gap, inconclusive or accepted);
  - a run on the fixture finishes in under 90 seconds.
- **Done when:** the 1:30pm thin slice runs on the generated demo world.

## B4. Reviewer agent and send-back (start with a stub rule; switch when D6's competition rule merges, about 1:00pm)
- **Goal:**
  - A reviewer agent that calls D's reviewer checks.
  - It applies the frozen rules (the decision itself comes from the rule result, not the model) and writes the reason in plain words.
  - It may send a Finding back to its analyst once, with the reason, and then decides.
  - It cannot edit Findings or open `sealed/`.
- **Tests first:**
  - the verdict always matches the rule result;
  - sent_back is true at most once per Finding;
  - the mini S05 competition Finding is rejected with `competition.pre_event_level` (rules are checked in order; the first failure is recorded).
- **Done when:** the demo world's S05 run shows the rejection, with the rule named.

## B5. Summary writer and validator (1:30-3:00pm)
- **Goal:**
  - A summary agent writes 3 to 5 plain sentences from the store result and the verdicts.
  - A validator extracts every number from the summary, and from each Finding's claim and each Verdict's reason, and checks that each appears in that run's tool outputs, allowing rounding to one decimal place. If any number fails, it asks the agent to rewrite once, and otherwise falls back to a template summary.
- **Tests first:** a summary with an invented number fails validation; a summary with only logged numbers passes.
- **Done when:** every replay file's summary passes.

## B6. Demo replays and the held-out run (from 2:30pm; S05, S08, S07 and the 6 judge worlds by 3:00pm)
- **Goal:**
  - Run live on the demo world for S05, S08 and S07, and on all 6 judge worlds. The judge replays are fallbacks: on stage, the judge's world runs live in the background (C5).
  - Run all 20 stores of seed 131 through the full agent path for D7's held-out score.
  - Save each run log under `replay/` with a readable name.
  - The app has a live/replay switch. At 3:00pm, time one live run on the demo laptop; if it finishes in under 90 seconds, the demo runs live with replays as fallback.
- **Done when:** C confirms that each replay plays end to end on the demo laptop with Wi-Fi off.
