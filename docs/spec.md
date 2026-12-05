# Spec: AI analyst that tells you when it is wrong (draft 2, 20 Nov 2026)

Team Blue Ocean. This is a written plan with no code; everything is built from scratch on 5 Dec. The answer key, analysis rules and reviewer rules are in planted-scenarios.md; the tables are in data-dictionary.md. Draft 2, after independent review.

## Flow
1. The weekly scan (as of 2026-W44) flags stores falling behind their peers.
2. The manager opens a flagged store.
3. The data check repairs or sets aside bad weeks.
4. The analyst agents each test one cause.
5. The reviewer accepts or rejects each finding, sending any finding back to its analyst at most once.
6. The manager approves one next step, and a test card is produced.

## Screens (Streamlit; SYNTHETIC banner on every screen)
| Screen | Shows |
|---|---|
| 1. Scan | All 20 stores with three columns: the naive "last 4 weeks against last year" figure a weekly report would show; the 26-week holiday-aligned gap; the flag. The result type appears only for stores that have been investigated |
| 2. Store | Catchment map (pydeck): the store, the 5 km ring, online orders per 1 km cell credited to the store, competitors with their opening week. A static image is the fallback. Chart of the store against the peer median with event markers and the estimated onset. Data-check log |
| 3. Causes | One card per cause, ranked by evidence: claim, effect with interval, evidence for and against, the reviewer's verdict and the rule that decided it. Rejected cards stay visible, struck through. Cards render only from Finding fields |
| 4. Next step | One action for the top accepted cause; "Approve" fills the test card |
| 5. Scorecard | Recovery per scenario over 30 seeds (a table) with the false-acceptance upper bound; the held-out seed table; the judge's store revealed against its sealed answer |
| Trace (side panel) | Every agent step and tool call with inputs and outputs, read from the run log |

## Agents (OpenAI Agents SDK)
| Agent | Does | Cannot |
|---|---|---|
| Coordinator (fixed sequence, not a model) | Runs the data check, then the three analysts, then the reviewer; assembles the report | Decide anything; compute numbers |
| Online-shift analyst | Chooses windows and comparisons, calls its tools, writes a Finding | Use other analysts' tools |
| Stock analyst | As above, for stock problems | As above |
| Competition analyst | As above, for competitor openings | As above |
| Reviewer | Calls its own checks (placebo, local step, pre-event level), applies the frozen rules, sends a finding back once with a reason, explains the verdict | Edit findings; read the answer key |
| Summary writer | Writes the plain-language summary | Use any number that is not in a tool output (checked by a validator) |

**Why agents.** Autonomy sits where judgement helps: which comparisons to run, how to word a claim, and the reviewer's challenge-and-reply. Numbers and verdicts are deterministic by design, and we say so plainly.

## Tools (deterministic Python)
Every tool returns the same envelope: call_id, tool, inputs, estimate, low, high, n, window, plus a details payload. Every call is appended to the run log.

**Minimum set (7):**

| Tool | Returns |
|---|---|
| data_check | Duplicated or missing weeks; what was repaired or set aside |
| compare_with_peers | The gap to the peer median, as naive or holiday-aligned (a flag), for a given window |
| before_after | The local step around a week (6 weeks either side, by default), against peers; with a placebo flag, the same step at peers without the event |
| channel_split | Catchment online growth against peer catchments; the combined in-store-plus-online gap; cell totals for the map |
| stock_history | Out-of-stock days by category against own baseline and peers; category gaps |
| nearby_competitors | Competitors within the radius, with distance and opening week |
| search_reviews | Matching snippets with dates and counts, using a frozen English and Malay term list |

Plain functions, not tools: the onset estimate (for the chart only), the test card, and the scan.

## Records
The JSON schemas are frozen in the first hour.
- **Finding:**
  - finding_id, run_id, store_id, cause, claim;
  - subject: what the finding names (categories for stock; competitor_id and event_week for competition; empty for online);
  - effect, low, high, window;
  - evidence_for, evidence_against;
  - call_ids.
- **Verdict:**
  - finding_id, run_id;
  - result (accepted or rejected);
  - rule: one of the frozen names in planted-scenarios.md. Rules are checked in order and the first that fails is recorded; `accept.all_rules_passed` if none fails;
  - reason, call_ids, sent_back (true/false).
- **Store result:** no gap, gap found but cause inconclusive, or cause accepted. The rules are in planted-scenarios.md.

## Promises in the submission, mapped
| Promise | Where |
|---|---|
| Weekly comparison with similar stores; investigate those falling behind | Screen 1; scan; compare_with_peers |
| Online orders credited back to each store's area | Screen 2; channel_split |
| Catchment map | Screen 2 |
| Causes ranked by evidence, with what argues against | Screen 3 |
| One next step, set up as a test after approval | Screen 4 |
| "Inconclusive" when evidence is weak | Result types; S04 and S08; Screens 1 and 3 |
| Sales figures and customer reviews read | Analysts; search_reviews |
| Statistics in code: similar stores, holiday weeks | compare_with_peers (holiday-aligned); before_after |
| Reviewer can throw findings out | Reviewer; Screen 3 |
| One city; public map and population data; about 20 labelled synthetic stores | Data layer; banner |
| How often right, how often confidently wrong | Screen 5 |
| Judges plant their own cause | Pre-generated cells; Screen 5 reveal |
| Codex: parallel tasks, tests first, Codex review requested on every pull request; reviewed [n] of [m], counts in codex-log/ | Repo history; write-up |

## Checks (automated, so the rules hold without anyone remembering them)
- The summary validator fails if the summary contains a number not found in that run's tool outputs.
- Cause cards can only be built from Finding fields.
- A test runs the statistics path on the fixture world and checks S05's competition finding is rejected with `competition.pre_event_level`.
- A test fails if any agent tool can open the sealed folder.

## Freeze in hour one (before parallel Codex tasks start)
- The world-file table definitions.
- The Finding and Verdict schemas.
- The tool envelope.
- The constants: radius, windows, thresholds, HAC lags.
- A small hand-made fixture world and one canned run log, so the front end and the agents can start before the generator exists.
- Directory ownership per role.

## Reliability
- The app runs live by default if the 3:00pm timed live run finished in under 90 seconds; otherwise it plays a replay of a logged real run. Every screen shows LIVE or REPLAY, with the run id and recording time.
- Structured outputs, fixed seeds.
- World files are read-only; run logs are JSONL files, one per run, so a background judge run never locks the app.

## Out of scope
- Real retailer data, sign-in, live feeds.
- Executing the test; causes beyond the three; drive-time routing; mobile layout.

## Decisions (recommended by the review; the team confirms at the kickoff)
- The coordinator is a fixed sequence. Replay and the 30-seed path need it.
- The next step comes from a fixed mapping, because it is a promise and must be complete every time.
- The map uses pydeck, with a static fallback.
