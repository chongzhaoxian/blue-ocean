# Freeze hour (10:00-11:00): four tasks, one per role, run in parallel

At 11:00 these interfaces are frozen. Every later brief depends on them.

## F-B. Repo, schemas and tool envelope (owner B)
- **Edits:** repo root, `AGENTS.md`, `schemas/`, `.github/`, `docs/briefs/`, `pyproject.toml`, `.gitignore`.
- **Skeleton first (by 10:10; the only direct push to main all day).** Push:
  - `.gitignore`, which must include `.env` and `.venv`;
  - `pyproject.toml` with the package list from team-setup.md;
  - the empty folders from the AGENTS.md layout, each with a one-line README;
  - AGENTS.md, with the Commands section filled in;
  - `.github/pull_request_template.md` with these headings: Issue (`Closes #n`), What, Why, Interfaces touched, Depends on, Tests;
  - the briefs in `docs/briefs/`;
  - `docs/planted-scenarios.md`, the confirmed version D hands over by 10:05, so the answer key and rules are in the first commit, before any code.

  Then post in the team chat; everyone clones. Turn on Codex code review for the repository (chatgpt.com/settings/code-review) and test `@codex review` once.
- **Goal:** a new **private** repo (made public only after the owner's 3:45pm yes) with the AGENTS.md text, the folder layout, and these schemas:
  - **Tool envelope:** call_id, tool, inputs, estimate, low, high, n, window, details.
  - **Finding:** finding_id, run_id, store_id, cause (online, stock or competition), subject (categories for stock; competitor_id and event_week for competition; empty for online), claim, effect, low, high, window, evidence_for, evidence_against, call_ids.
  - **Verdict:** finding_id, run_id, result (accepted or rejected), rule (one of the frozen names in planted-scenarios.md; the first rule that fails, in order), reason, call_ids, sent_back.
  - **Store result:** run_id, store_id, result (no gap, gap found but inconclusive, or cause accepted), top_cause.
  - **Test card:** card_id, run_id, action, treated, control_ids, metric, weeks, approved_at.
  - **Run log line:** a type field (run, tool_call, finding, verdict, store_result or test_card) plus that record. Every line carries run_id.
- **Tests first:** each schema accepts a valid example and rejects one with a missing field or a wrong enum value.
- **Done when:** the test command passes and the schemas import cleanly from every folder.

## F-D. Constants and the frozen paper (owner D)
- **Edits:** `config/constants.py`, `docs/planted-scenarios.md`.
- **Goal:**
  - Hand B the confirmed planted-scenarios.md by 10:05 for the skeleton commit. Later changes to it go through an `interface-change` issue.
  - Write `config/constants.py` holding (UPPER_CASE names; weeks as 'YYYY-Www', for example '2026-W44'):
    - DATA_DIR = `~/blue-ocean-data/`;
    - RADIUS_KM = 5, AS_OF_WEEK = 2026-W44, FIRST_WEEK = 2024-W01;
    - SCAN_WEEKS = 26, NAIVE_WEEKS = 4, STEP_WEEKS = 6, HAC_LAGS = 8;
    - every value in the "Frozen values" table of planted-scenarios.md, and the frozen rule names;
    - the category names;
    - the holiday dates.
- **Tests first:** the constants load; AS_OF_WEEK minus SCAN_WEEKS stays after FIRST_WEEK plus 52 weeks.
- **Done when:** merged before 11:00.

## F-A. Table definitions and fixture world (owner A)
- **Edits:** `generator/schema`, `fixtures/world_fixture.duckdb`.
- **Goal:**
  - Create the table definitions from the data dictionary: pub_places, pub_cells, pub_calendar, asm_calendar, syn_stores, syn_competitors, syn_sales, syn_online, syn_stock, syn_reviews. No primary key on syn_sales.
  - Hand-make `fixtures/world_fixture.duckdb`: 5 stores, 96 weeks (2025-W01 to 2026-W44, so year-on-year gaps cover the 26-week scan), 2 categories, about 50 cells, a few reviews. It contains:
    - one store with a clear online shift;
    - one with a competitor opening after an earlier decline (a mini S05);
    - one duplicated week.
- **Tests first:** every table exists with the right columns; the fixture has exactly one duplicated store-week.
- **Done when:** B, C and D can open the fixture read-only.

## F-C. App shell on fixtures (owner C)
- **Edits:** `app/`, `fixtures/run_canned.jsonl`, and the GitHub issues and labels.
- **Coordination setup first (Codex needs network access for `gh`).** By 10:20: the labels `blocked` and `interface-change`, the pinned "Team board" issue, and the four issues F-A to F-D. Then, by 11:00: have Codex read `docs/briefs/` and create one issue per brief with `gh issue create`. Each issue is titled with the brief code (for example "A2. Generator core"), assigned to its owner, and links to its brief.
- **Goal:**
  - A Streamlit app with five empty pages (Scan, Store, Causes, Next step, Scorecard) plus a trace side panel and a SYNTHETIC banner.
  - Write a hand-made canned run log for the mini S05 store: two findings, one rejected and one accepted, and a test card.
  - The Scan page lists the fixture stores; the trace panel prints the canned log.
- **Tests first:**
  - the app starts without error (smoke test);
  - once F-B's schemas merge (target 10:45), the canned log validates against them.
- **Done when:** the app runs on the fixture and canned log with no other code present.
