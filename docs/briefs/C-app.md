# Role C briefs: screens, map and demo

## For the agent: the role's goal and acceptance criteria
Read this section before every task in this file. Your person owns role C, leads the demo on stage and owns the demo laptop.

**Goal.** Build the five screens a regional manager and a judge see: scan, store with map, causes, next step, and scorecard with the judge reveal. The app also needs a trace panel, a SYNTHETIC banner, and a demo that cannot fail on stage. Show only what the run log and world files contain; never invent text or numbers.

**What others wait for (deliver on time, even if rough)**
| By | Deliver | To |
|---|---|---|
| 10:20 | The labels, the pinned Team board issue and issues F-A to F-D (F-C) | Everyone |
| 11:00 | One issue per brief; the app shell running on the fixture and canned log (F-C) | Everyone; B, D, to see their output |
| 1:00 | Scan, store map and cause cards working on the canned log; switched to B's real S05 run by 1:30pm (C1-C3) | The thin slice |
| 2:30pm | Next step, test card, scorecard and judge reveal (C4, C5) | The demo |
| 2:30-3:00pm | First dry run of the 6-minute script with the owner; report anything broken to its owner at once | The team |
| 3:30pm | The backup video, saved in two places, and the demo laptop tested with Wi-Fi off (C6) | The demo, the submission |
| 4:15pm | Submit the form (deadline 4:30pm) | Organisers |

**Acceptance criteria (the role is done when every box is ticked)**
- [ ] Every page carries the SYNTHETIC banner and the map credits "© OpenStreetMap contributors".
- [ ] Scan: all 20 stores, with the naive 4-week column next to the 26-week holiday-aligned gap; S06 shows a large naive drop and no flag.
- [ ] Store: the map shows the credited online cells; the static fallback appears when the map fails (test); the data-check log is visible.
- [ ] Causes: cards built only from Finding and Verdict fields (test); the S05 competition card is struck through with `competition.pre_event_level`, and the online card is accepted.
- [ ] Every number on the Store, Causes and Next step pages opens its tool call in the trace panel; every number on the Scan and Scorecard pages names the saved scan or scorecard output it came from.
- [ ] S08 shows "Gap found, cause inconclusive".
- [ ] Every screen shows LIVE or REPLAY, with the run id and recording time (test); at the reveal, the judge world's trace comes from its own run log.
- [ ] Approve produces a complete test card; nothing appears before approval (test).
- [ ] Scorecard: the outcome table, the recovery table and the confidently-wrong bound, labelled "statistics path, no language model".
- [ ] Judge reveal: nothing from the answer key shows before the button (test); the app's own code never opens `sealed/` (test); a live run reveals correctly and each of the 6 fallback replays does too.
- [ ] The full 6-minute path in demo-and-qa.md runs from replays with Wi-Fi off on the demo laptop.

**Never**
- Show a number or sentence that is not in a Finding, Verdict, run log or world file.
- Read `sealed/` from app code; only the scorecard module does.
- Leave the demo laptop on an untested version after 4:00pm.

**Planned cut:** the trace panel is a plain list of log lines (no polish), so that building stops at 2:30pm. **If behind at 2:15pm (agree with B first):** keep one pre-generated judge world.

**Stop and ask your person when** a task needs a sign-in, a new dependency, a change to `schemas/` or `config/` (open an `interface-change` issue and ask your person to get the whole team's agreement in chat), or a change in another role's folder.

**If the team has three people,** the "Three-person variant" in day-plan.md overrides this section's tasks, deadlines and folders.

Every brief may edit only `app/`, `tests/app/`, `fixtures/run_canned.jsonl` and `codex-log/<brief>.md`. Every brief reads world files read-only and run logs through B's replay reader. Build on the fixture and canned log first; switch to real files when they merge.

## C1. Scan page (11:00)
- **Goal:** a table of all stores with these columns:
  - store;
  - area type;
  - the naive "last 4 weeks against the same weeks last year" figure;
  - the 26-week holiday-aligned gap with its interval;
  - flag.

  The result type shows only for stores that have a run log. Clicking a store opens its Store page. The figures come from D's scan function; use the fixture values until it merges.
- **Tests first:** the page renders the fixture; a store without a run shows no result type.
- **Done when:** S06 in the demo world shows a large naive drop and no flag.

## C2. Store page and map (11:00)
- **Goal:**
  - **pydeck map:** the store; the 5 km ring; the 1 km cells credited to the store, shaded by online orders; competitors labelled with their opening week. Add "© OpenStreetMap contributors".
  - **A static image fallback** if the map fails to load. Pre-render the S05 map as an image once the demo world exists, so the demo needs no map tiles from the internet.
  - **Chart:** the store against the peer median, with markers for competitor openings and the estimated onset.
  - **The data-check log.**
- **Tests first:** the map builds from the fixture without network access; the fallback image is used when the map raises an error.
- **Done when:** the S05 page shows the credited cells growing over 2026.

## C3. Causes page (on the canned log from 11:00; switch to B's real run at 1:15pm)
- **Goal:**
  - One card per Finding, ranked: accepted first, by effect relative to its interval width.
  - Each card shows the claim, effect with interval, evidence for and against, the verdict, the rule and the reason.
  - Rejected cards stay visible and struck through.
  - Each number links to its tool call in the trace panel.
  - Cards are built only from Finding and Verdict fields.
- **Tests first:** a card cannot render text that is not in its Finding or Verdict; rejected cards are struck through.
- **Done when:** the S05 replay shows the competition card rejected with `competition.pre_event_level` and the online card accepted.

## C4. Next step and test card (1:00-2:30pm)
- **Goal:** for the top accepted cause, show the action from the fixed mapping. An "Approve" button produces the test card (treated, controls from D's choose_controls, metric, weeks) and writes it to the run log. Nothing else happens.
- **Tests first:** no test card appears before approval; each cause maps to exactly one action.
- **Done when:** approving on the S05 replay shows a complete card.

## C5. Scorecard and judge reveal (1:00-2:30pm)
- **Goal:**
  - **The table** from D's scorecard: correct finds, honest inconclusive, confidently wrong, missed, scan false alarms.
  - **The recovery table** per scenario and the "at most x% confidently wrong" upper bound, labelled "statistics path, no language model".
  - **The judge reveal:** the judge's choice starts a live run of that world in the background, and the screen shows its run id and start time. At the reveal, show the finished run, then the sealed answer, read only through the scorecard module. If the live run has not finished or has failed, play the pre-recorded replay of the same world, labelled as a replay.
- **Tests first:** the reveal shows nothing from the answer key until the button is pressed; the app's own code never opens `sealed/` (the scorecard module does).
- **Done when:** a live judge run reveals correctly, and each of the 6 fallback replays does too.

## C6. Backup video and demo laptop (3:00-3:30pm)
- **Goal:**
  - Screen-record the full 6-minute demo path from replays.
  - Install the app on the demo laptop with all world files, replays and the video, and test it with Wi-Fi off.
- **Done when:** the video is saved in two places and the offline run works.
