# Day plan: who does what on 5 Dec (team Blue Ocean, draft 1, 3 Dec 2026)

This plan builds on spec.md, data-dictionary.md and planted-scenarios.md. Hacking begins at 10:00am and working lunch is at 12:00. Plan for the **4:30pm submission cutoff** and be ready for judging at 4:35pm (round one) and 7:00pm (top-five final). The official form confirms the submission cutoff. See the [organiser briefing summary](organiser-briefing.md) for the form checklist, judging time differences and confirmed pitch format.

## Roles
| Role | Owns | Suggested fit |
|---|---|---|
| A. Data and generator | Raw data loading, the synthetic world generator, world files, judge cells, the sealed answer keys | Mapping and simulation |
| B. Agents and integration | Agents SDK code, the coordinator, run logs, replay mode, integration checks of main | Strongest software engineer |
| C. Front end, demo and pitch | Streamlit screens, map, backup video, demo script, leading the demo | Retail operations: makes the story real for judges |
| D. Statistics and reviewer | The 7 tools, reviewer rules, the 30-seed scorecard, the statistical tests; the submission doc from 3:00pm | Statistics and hypothesis testing |

**Three-person variant** (proposed 4 Dec; confirm by 9:00am). The statistics work is on the path to the 1:30pm slice, so it is never the part that gets dropped.
- **Whoever takes statistics** keeps F-D, D1, D2, D3, nearby_competitors, channel_split and D6's competition and online rules (the slice needs them), then D7.
- **B** keeps F-B and B1 to B4, and takes stock_history and D6's stock rule after the slice.
- **A** builds F-A, A2 and A3 with synthetic population (no A1) and template reviews (no A4), then F-C and the screens from 1:30pm. The 1:30pm slice is checked from the run log instead of on screen.
- **Cut in advance:** 10 seeds instead of 30; template reviews, English only; no summary writer (template summary); 2 judge cells instead of 6. D5 runs on the template reviews.
- The submission doc and the rehearsal follow the 3:00pm rows below, with A in C's place.

**Presentation roles** (agreed 4 Dec)
| Job | Who | When |
|---|---|---|
| Presenter: speaks the 6-minute script and leads the Q&A | C | First dry run 2:30pm; rehearsals 3:30-4:10pm and once more before judging at 4:35pm |
| Driver and backup presenter: clicks through the app, switches to the replay or video if anything breaks, takes over if needed | A | Rehearses with C from 3:30pm |
| Presentation keeper: puts the day's real numbers into the script, times the dry run and rehearsals, drills everyone's Q&A answers | Owner | Checks at 1:30pm and 3:00pm; leads the 2:30pm dry run |
| Q&A answers | As assigned in demo-and-qa.md (B, C, D) | Learned the night before |

**One person is the decision-maker for scope** (suggest B, as integrator): when the team disagrees, that person decides within two minutes.

## Directory ownership
Only the owner's Codex tasks edit a folder. The full table is in briefs/AGENTS-draft.md ("Layout and ownership"), which becomes the repository's AGENTS.md. In short: A owns `generator/`; B owns `agent_team/` and `replay/`; C owns `app/`; D owns `tools/`, `review/` and `scorecard/`. `schemas/` and `config/` are frozen at 11:00. Raw data, world files, sealed answers, run logs and the API key live in the data folder `~/blue-ocean-data/` on each laptop, not in the repository.

## Timeline
| Time | A | B | C | D |
|---|---|---|---|---|
| 7:45-10:00 | Register; at 8:15, join the Wi-Fi, activate Codex and rerun the setup check; 9:00 opening ceremony. Between 8:15 and 8:45, the owner and D decide the statistics proposals. By 9:00, record names against roles A-D and who is the owner, confirm three or four people and the demo laptop, and ask the organisers the judging-format questions in demo-and-qa.md. If the organisers announce new data or a problem statement, take 15 minutes to decide whether it changes anything | | | |
| 10:00-11:00 **Freeze hour** | Table definitions; a small hand-made fixture world (5 stores, 96 weeks) | Skeleton pushed by 10:10 (AGENTS.md, folders, template, briefs); Codex review turned on; the six schemas | The Team board, labels and one issue per brief; Streamlit shell that reads the fixture world and one canned run log | Hands B the confirmed planted-scenarios.md for the skeleton commit; `config/constants.py` |
| 11:00-1:30pm (working lunch at 12:00) | Generator: world settings, the 9 planted and decoy stores (S01-S09), background realism, LLM-written reviews | Analyst agents and reviewer on fixture tools; structured outputs; JSONL run log | Screens 1-3: scan table with the naive 4-week column, store map, cause cards | The 7 tools, then the reviewer rules, until the tests pass on the fixture |
| **1:30pm checkpoint** | **Thin slice: S05 from a generated world to a rejected competitor card and an accepted online-shift card on screen.** If it fails, everyone helps until it works | | | |
| 1:30-3:00pm | 30 scorecard seeds and seed 131 by 2:15, 6 judge cells by 2:30, sealed answers | Reviewer send-back; summary validator; replay mode; record real runs for the demo | Screens 4-5 (test card, scorecard, judge reveal) finished by 2:30pm; the trace panel stays a plain list of log lines. 2:30-3:00pm: first dry run of the 6-minute script with the owner; anything broken goes to its owner at once | Scorecard over the seeds; recovery table; checks that S04, S06 and S08 come out right |
| **3:00pm feature freeze** | No new features after this. Only fixes | | | |
| 3:00-3:30pm | Bug fixes, including what the dry run found | Bug fixes, including what the dry run found; final replay files | Record the backup video by 3:30 | Fill the scorecard numbers into the write-up |
| 3:30-4:10pm | Codex counts for the write-up by 3:30, then timed rehearsal with C, twice | Fixes; repo README | Timed rehearsal with A, twice; reads the doc once | Owns the submission doc, final by 4:00pm: prepares the Google Doc and the form write-up (maximum 1,500 characters), and confirms the group number and team contact details |
| **3:45pm owner check** | The owner scans the repository for the employer's name. The owner gives an explicit yes before the repository is made public and before C submits | | | |
| **4:00pm submission freeze** | C submits by 4:15pm, after the owner's yes (deadline 4:30pm). Everyone checks the doc and the repo link opens | | | |
| 4:15-4:35pm | One last run-through; the replay ready on one laptop and the video on another | | | |
| 4:30pm | Tag the submitted commit; present from that tag. Push nothing to main after 4:30pm unless the organisers allow it | | | |
| Judging (ready by 4:35pm) | Round one is in an assigned breakout room: 6-minute demo and 2-minute Q&A. If we reach the top 5: test on the stage display, enlarge fonts, and rehearse a 6-minute demo plus 4-minute Q&A. Be ready by 7:00pm for the final and follow the on-site schedule | | | |

## How each person uses Codex
- Run 2 or 3 Codex tasks in parallel, each in its own worktree (choose Worktree in the Codex app). Start each from a short written brief that names its files, interface and tests.
- **Tests first:** the first task in each area writes the failing tests.
- Every change goes through a pull request with Codex review. Owners merge their own pull requests into main; at 12:00, 1:30 and 2:30, B clones main into a fresh folder on B's laptop, builds the demo world and checks the app runs end to end.
- Keep the tally as one file per brief in `codex-log/`, added in the same pull request before merging, so pull requests never conflict.
- Agents coordinate through the pinned "Team board" issue and one issue per brief (see AGENTS.md).

## Codex task briefs to prepare (plain text; one per row)
| Area | Briefs |
|---|---|
| A | Load raw OSM and DOSM data into pub_ tables; generator core (demand, noise, drift, calendar); planted stores; background realism; review text; seed and judge-cell runner |
| B | Agent definitions and tool wiring; coordinator sequence; run log writer and replay reader; reviewer send-back; summary validator |
| C | Scan screen; store screen with pydeck map and static fallback; cause cards; next-step and test card; scorecard and reveal; trace panel |
| D | compare_with_peers (naive and holiday-aligned); before_after with placebo; channel_split; stock_history; nearby_competitors; search_reviews; reviewer rules; scorecard runner |

## If behind schedule, cut in this order
1. The mis-specified seed set (stretch). Cut in advance: the day is an hour shorter than planned.
2. Malay reviews.
3. Summary writer: use a template summary built from the logged numbers.
4. The trace panel polish: already cut in advance; C keeps a plain list of log lines, which still shows the agents' choices.
5. Reviewer send-back. It is cut late because it answers "why agents?".
6. Judge menu: keep one pre-generated cell.

If the 1:30pm slice is still not working at 2:15pm, demo the statistics path plus a labelled replay.

**If hacking starts late:** after 10:15, cut item 2 at once and keep every other time as written. After 10:45, also run 10 seeds instead of 30 and build 2 judge cells instead of 6.

**Never cut:** the S05 rejection; the unknown-cause store returning "gap found, cause inconclusive"; the map with credited online orders; the test card after approval; the scorecard's "confidently wrong" count. These are promises in the submission.

## Before the day (3-4 Dec)
Step-by-step instructions for every item below are in team-setup.md.
- [ ] Record team members against roles A-D, and who is the owner, in HANDOFF.md (by 9:00am on the day).
- [x] Codex briefs drafted in briefs/ (one file per role; one brief per Codex task). Each owner reads theirs before the day.
- [ ] Each person: Codex and GitHub signed in on their own laptop; Python 3.11 and the full stack in AGENTS-draft.md installed and tested once.
- [ ] Test Codex review once on a throwaway repo; if it does not run, use the Codex CLI review command instead.
- [ ] Copy the raw downloads (with sources) to every laptop, in CSV or GeoJSON where the source offers it.
- [ ] Owner and statistics role confirm the "Frozen values" table in planted-scenarios.md.
- [ ] Create the submission Google Doc from submission-draft.md, with link sharing on; read demo-and-qa.md as a team.
- [ ] Charge everything; bring a hotspot.
