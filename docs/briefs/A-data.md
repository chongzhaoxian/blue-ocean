# Role A briefs: data and generator

## For the agent: the role's goal and acceptance criteria
Read this section before every task in this file. Your person owns role A. You help them deliver it.

**Goal.** Build the world the whole product runs on: public Kuala Lumpur data plus a synthetic, clearly labelled retail world in which the causes in planted-scenarios.md are planted exactly, with a sealed answer key nobody else's code can open.

**What others wait for (deliver on time, even if rough)**
| By | Deliver | To |
|---|---|---|
| 10:45 | The fixture world (F-A) that opens read-only | B, C, D |
| 12:30 | The pub tables from real data, or the labelled synthetic fallback | Your own A2 and A3 |
| 1:00 | The demo world (seed 1) with S05 planted correctly | B3, C, D, for the thin slice |
| About 2:15pm | Seeds 101-130 and the held-out seed 131, with their sealed answers | D7 (scorecard), B6 (held-out run) |
| 2:30pm | The 6 judge worlds and their sealed answers | B6, C5 |
| 2:00pm | Reviews in every world (A4) | D5 |
| 3:30pm | Codex counts from `codex-log/` | D, for the submission doc |
| 3:30pm on | Driver and backup presenter in the rehearsals (day-plan.md, "Presentation roles") | C |

**Acceptance criteria (the role is done when every box is ticked)**
- [ ] One command builds any world from the raw files and a seed; the same seed gives identical tables (test).
- [ ] The demo world has all 20 stores, 148 weeks (2024-W01 to 2026-W44) and the tables in data-dictionary.md.
- [ ] S01 to S09 match planted-scenarios.md, with every value read from `config/constants`, not typed in (recovery tests pass).
- [ ] In clean worlds, the scan flags at most 2% of stores over 20 seeds (once D1 merges).
- [ ] S05 has its W30 rows duplicated, its online ramp from W16 to W22, and its competitor opening at W28.
- [ ] 37 worlds build from one command: seeds 101-130, held-out seed 131 and judge seeds 201-206, each with a sealed answer and a manifest.
- [ ] No world file contains the answer; only `generator/` writes `sealed/` (test).
- [ ] Reviews: 15 to 25 per store, about 20% in Malay, only "Store NN" and "Rival X" names (test).
- [ ] Generated tables use the `syn_` prefix and assumption tables `asm_`; the manifest marks every world SYNTHETIC and credits each public source.
- [ ] S09 has a burst of parking complaints in W22-W26; S02's reviews mention empty shelves; S03's mention the rival.
- [ ] Each source file's checksum and licence are recorded.

**Never**
- Change `config/constants`, or add an adjustment not described in planted-scenarios.md, to make a recovery or false-flag test pass. If such a test fails, report it on the Team board and ask your person.
- Put a real company or retailer name anywhere.
- Let any code outside `generator/` and `scorecard/` read `sealed/`.

**If behind (agree with B first):** cut Malay reviews, then use template reviews. Use the synthetic population fallback at 12:30. Build fewer seeds only if D agrees.

**Stop and ask your person when** a task needs a sign-in, a download, a change to `schemas/` or `config/` (open an `interface-change` issue and ask your person to get the whole team's agreement in chat), or a change in another role's folder.

**If the team has three people,** the "Three-person variant" in day-plan.md overrides this section's tasks, deadlines and folders.

Every brief may edit only `generator/`, `tests/generator/`, `fixtures/world_fixture.duckdb`, `codex-log/<brief>.md`, and `raw/`, `worlds/` and `sealed/` in the data folder (`~/blue-ocean-data/`, outside the repository). Every brief relies on the frozen table definitions (F-A) and `config/constants` (F-D).

## A1. Load public data (11:00)
- **Goal:**
  - Build `pub_places`, `pub_cells` and `pub_calendar` from the raw files in `raw/` in the data folder:
    - pub_places: mall and retail points from the OSM extract, inside the Greater KL bounding box.
    - pub_cells: a 1 km grid within 6 km of any candidate mall point. Population is summed from the 30 m grid. District comes from OSM admin level 6. income_index is the district median household income divided by the Greater KL median.
    - pub_calendar: weekly rows from FIRST_WEEK to AS_OF_WEEK with holiday names and dates and the school-holiday flag.
  - Build `asm_calendar` (payday and mega-sale weeks), labelled as assumptions.
- **Tests first:**
  - every cell has a district and a population of zero or more;
  - pub_calendar has 148 weeks;
  - Deepavali falls in 2025-W43 and 2026-W45;
  - Hari Raya Aidilfitri falls in 2026-W12.
- **Done when:** the loader runs from raw files alone and records each source file's checksum.
- **Fallback:** if A1 is not done by 12:30, use a labelled synthetic population per cell instead, say so on screen, and move on.

## A2. Generator core (11:00, in parallel with A1 using the fixture's pub tables)
- **Goal:** given a seed and the pub tables, generate syn_stores, syn_competitors, syn_sales, syn_online and syn_stock for 20 stores with no planted causes:
  - 20 stores at mall points, at least 2 km apart, 10 city centre and 10 suburban;
  - baseline demand from catchment population times income_index;
  - six categories;
  - calendar effects: festive uplift per store from the generator settings, school holidays, payday;
  - the city softening in 2026;
  - noise of about 8% per store-category, plus AR(1) store drift (frozen values);
  - an online share starting at 15% and rising 2 points a year;
  - online orders spread over cells with distance decay;
  - background out-of-stock days.
- **Tests first:**
  - same seed gives identical tables;
  - in clean worlds, the spread of store year-on-year growth matches the frozen noise and drift settings;
  - once D1 merges, the scan flags at most 2% of stores across 20 clean seeds;
  - online totals rise about 2 points of share a year.
- **Done when:** a clean world file builds in under 30 seconds.

## A3. Planted stores (after A2; target 1:00pm)
- **Goal:** apply the S01-S09 scenarios exactly as frozen in planted-scenarios.md, then write `sealed/answer_<seed>.json` and `sealed/generator_<seed>.json`. In particular:
  - the S05 online ramp from W16 to W22, then flat;
  - S05's competitor opening at W28;
  - S05's W30 rows duplicated;
  - S06's festive uplift about 3 times its peers';
  - S08's step at W20 with no other signal;
  - two extra competitor openings near clean stores, with no effect.
- **Tests first** (these are recovery tests, using the frozen effect sizes):
  - S01's in-store gap is about -12% while combined in-store-plus-online is about flat;
  - S05's decline is complete before W28;
  - S06's naive 4-week gap is beyond the threshold, while its holiday-aligned 26-week gap is within it;
  - the answer key lists every planted store.
- **Done when:** the demo world (seed 1) builds and its tests pass.

## A4. Review text (after A3)
- **Goal:** about 20 reviews per store written by the language model from a short scenario description per store, including background complaints for every store.
  - About 20% in Malay.
  - S02 mentions empty shelves.
  - S03 mentions the rival.
  - S09 has a burst of parking complaints.
  - Generate the text once per scenario type and reuse it across seeds, so the 37 worlds need no further model calls.
- **Tests first:** every store has 15 to 25 reviews; no review names a real company (in the repo, a test checks that only "Store NN" and "Rival X" names appear; any list of real names stays outside the public repo); S09 has a burst of complaints in W22-W26.
- **Done when:** reviews load into syn_reviews in every world file.

## A5. Seeds and judge cells (1:00-2:30pm)
- **Goal:**
  - Build 30 scorecard worlds (seeds 101-130) and one held-out world (seed 131) for B's full agent run, by about 2:15pm.
  - Build 6 judge worlds (seeds 201-206) by 2:30pm. In each, store S20 is replaced by the menu cell: online strong, stock strong, competitor strong, competitor weak, nothing, or unknown cause.
  - Keep a manifest of world files and their sealed answers.
- **Tests first:** each judge world has the planted store in slot S20 and a matching sealed answer; no world file contains the answer.
- **Done when:** all 37 worlds build from one command.
