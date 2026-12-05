# Role D briefs: tools, reviewer rules and scorecard

## For the agent: the role's goal and acceptance criteria
Read this section before every task in this file. Your person owns role D: the statistics, the reviewer rules and the scorecard. From 3:00pm they also own the submission doc.

**Goal.** Build the deterministic core that makes the product trustworthy: the tools that calculate every number, the fixed rules that accept or reject each cause, and the scorecard that proves how often the product is confidently wrong. Statistics follow planted-scenarios.md exactly; nothing is tuned to get a nicer result.

**What others wait for (deliver on time, even if rough)**
| By | Deliver | To |
|---|---|---|
| 10:05 | The confirmed planted-scenarios.md, handed to B for the skeleton commit (F-D) | B |
| 10:45 | `config/constants.py` with every frozen value (F-D) | Everyone |
| About 1:00pm | data_check, compare_with_peers, scan, before_after, nearby_competitors and the competition rule (D2, D1, D3, part of D4, D6) | B2, B4, the thin slice's rejected card |
| 1:00pm | channel_split and the online rule (part of D4, D6) | B4, the thin slice's accepted online card |
| After D1 | The scan function | C1 |
| About 2:15pm | stock_history, search_reviews and the stock rule (rest of D4, D5, D6) | B2, B4 |
| 3:00pm | The scorecard tables (D7) | C5, the write-up |
| 3:20pm | The held-out table from B's seed-131 run (data, not a feature, so allowed after 3:00pm) | C5, the write-up |
| 4:00pm | The submission doc, final | The team |

**Acceptance criteria (the role is done when every box is ticked)**
- [ ] Every tool reads world files read-only, returns the frozen envelope, and takes every window and threshold from `config/constants` (test).
- [ ] data_check finds and repairs the duplicated week; a clean world reports nothing (test).
- [ ] The scan flags S01, S02, S03, S05 and S08 in the demo world, and not S06, S07, S09 or the peer stores (S04 may go either way).
- [ ] The S06 naive gap is beyond the threshold while S06 is not flagged.
- [ ] channel_split returns cell totals for C2's map (test).
- [ ] An accepted Finding records `accept.all_rules_passed`.
- [ ] The three checks in planted-scenarios.md ("Checks the statistics role runs") are run on the demo world and their results posted on the Team board as found.
- [ ] D7 scores B's seed-131 agent run against its sealed answer and saves that table.
- [ ] The rules are checked in the frozen order and record the first failure by its frozen name; mini S05's competition Finding fails `competition.pre_event_level` (test).
- [ ] S03-like competition is accepted; an online Finding with a still-negative combined gap is rejected; stock spread over all categories is rejected (tests).
- [ ] The scorecard scores all 20 stores in each of seeds 101-130 (600 store-runs) and outputs the outcome table, the recovery table, and the confidently-wrong count with its 95% upper bound (overall, and for the S05-type trap alone).
- [ ] Only `scorecard/` and `generator/` open `sealed/` (test).
- [ ] The scorecard result is reported as it is, even if it is not 0.
- [ ] The submission doc is filled from submission-draft.md, with every number taken from the saved tables.

**Never**
- Change a frozen value, threshold or rule at any time to improve a result. Report surprising results on the Team board and to your person.
- Let a tool return a number that is not logged with a call_id.

**If behind (agree with B first):** finish the competition rule first, because the slice needs it. Run 10 seeds instead of 30 if time is short, and say so on the scorecard.

**Stop and ask your person when** a task would change a frozen value or another role's folder, needs a change to `schemas/` or `config/` (open an `interface-change` issue and ask your person to get the whole team's agreement in chat), or when a test result contradicts planted-scenarios.md.

**If the team has three people,** the "Three-person variant" in day-plan.md overrides this section's tasks, deadlines and folders.

**Order matters for the 1:30pm thin slice** (S05 needs a rejected competition card and an accepted online card):
1. D2 and D1.
2. D3 and nearby_competitors (from D4).
3. D6's competition rule.
4. channel_split (from D4) and D6's online rule.
5. Then stock_history, D5, and D6's stock rule.

Steps 1 to 4 are merged by 1:00pm.

Every brief may edit only `tools/`, `review/`, `scorecard/`, `tests/stats/` and `codex-log/<brief>.md`. Every tool reads a world file read-only, returns the frozen envelope and takes its windows and thresholds from `config/constants`. Gaps use year-on-year growth against the peer median; intervals use Newey-West (HAC) errors with HAC_LAGS lags.

## D1. Peers, gap and scan (11:00)
- **Goal:**
  - **peers(store):** all other stores of the same area_type.
  - **compare_with_peers(store, window, aligned):**
    - The gap is the store's weekly year-on-year growth minus the peers' median growth, averaged over the window, with a HAC interval.
    - When aligned is on, festive weeks are matched by their distance to the holiday date rather than by ISO week.
    - Festive weeks of last year whose matching week this year falls after AS_OF_WEEK are excluded.
  - **scan():** every store's naive NAIVE_WEEKS figure, its aligned SCAN_WEEKS gap and its flag.
  - **choose_controls(store):** the 3 unflagged peers whose 2025 weekly sales are closest to the store's (the team confirms this rule at 11:00). C4's test card uses it.
  - The scan is a plain function, not an agent tool.
- **Tests first:**
  - on a world with no plants, about 1 store in 100 is flagged (checked over seeds later);
  - a store with a -12% step from W16 is flagged;
  - on a festive-heavy store, the naive gap is large while the aligned gap is within the threshold.
- **Done when:** all three pass on the fixture and the demo world.

## D2. data_check (11:00)
- **Goal:**
  - Find duplicated or missing store-weeks.
  - Repair duplicates by keeping one copy.
  - Mark missing weeks as set aside.
  - Return what was changed in the envelope's details.
  - Every other tool uses the cleaned view.
- **Tests first:** the fixture's duplicated week is found and repaired; a clean world reports nothing.

## D3. before_after with placebo (11:00)
- **Goal:** before_after(store, event_week, placebo flag).
  - The local step is the mean gap in the STEP_WEEKS after the event minus the STEP_WEEKS before it, with a HAC interval.
  - The pre-event level is the mean gap in the STEP_WEEKS before the event, against the 2025 baseline.
  - With placebo on, it runs the same step at peers with no event and returns its distribution.
  - All three use the holiday-aligned gap, because S03's six weeks before its opening contain Hari Raya in both years.
- **Tests first:**
  - a store with a step at the event has a local-step interval below zero;
  - a store already down 12% before the event, with no extra step, has a pre-event level significantly below zero and a local-step interval containing zero.

## D4. channel_split, stock_history, nearby_competitors (after D1)
- **channel_split(store):**
  - Credit each cell to its nearest store within RADIUS_KM.
  - Return the store's catchment online growth against the peers' catchment growth, plus the combined in-store-plus-online gap, each with intervals.
  - Return cell totals for the map.
- **stock_history(store):** out-of-stock days by category against the store's own 2025 baseline and its peers; category-level gaps.
- **nearby_competitors(store):** competitors within RADIUS_KM, with distance and opening week.
- **Tests first:**
  - S01-like data gives online growth above peers and a combined gap containing zero;
  - S02-like data shows out-of-stock days rising in only the planted categories;
  - competitors outside the radius are excluded.

## D5. search_reviews (after A4 merges; use fixture reviews before)
- **Goal:** keyword search over syn_reviews using a frozen English and Malay term list per cause (for example stock: "out of stock", "empty shelf", "habis stok"). Return counts by week and up to 5 snippets with dates.
- **Tests first:** the Malay terms match; counts are by ISO week; snippets include the review date.

## D6. Reviewer rules (after D3 and D4)
- **Goal:** pure functions, one per cause, that take a Finding and return result, rule and reason, using their own tool calls (placebo, local step, pre-event level, combined gap), made through B1's logging wrapper so each verdict carries call_ids. The rules are exactly as frozen in planted-scenarios.md, including acceptance rules. Check each cause's rules in the frozen order and record the first that fails, by its frozen name. Read the named categories or the event week from the Finding's subject. B's reviewer agent calls these functions.
- **Tests first:**
  - mini S05's competition Finding is rejected with `competition.pre_event_level`, the first rule checked;
  - an S03-like competition Finding is accepted;
  - an online Finding whose combined gap is still significantly negative is rejected;
  - a stock Finding with the drop spread across all categories is rejected.

## D7. Scorecard (1:30-3:00pm)
- **Goal:**
  - Run the statistics-only path (scan, the three analyses with default windows, the reviewer rules) on seeds 101-130, scoring all 20 stores in each seed.
  - Compare the results with the sealed answers, using the outcome definitions in planted-scenarios.md.
  - Output the outcome table, recovery per scenario (a table), and the confidently-wrong count with its 95% upper bound (3 divided by the number of scored store-runs when there are none; also for the S05-type trap alone, 3/30 = 10%).
  - Also score B's full agent run of seed 131 (the held-out world) against its sealed answer, as a separate table.
  - This module is the only reader of `sealed/` besides the generator.
- **Tests first:**
  - a hand-made answer key and result set produce the expected table;
  - a store with an accepted cause that matches no plant is counted as confidently wrong;
  - S04 accepting competition is counted correct, not wrong.
- **Done when:** the tables are saved for C's scorecard page and the write-up.
