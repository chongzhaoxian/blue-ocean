# AGENTS.md

## What this project is
An AI analyst for regional managers of multi-store retailers. It investigates why a store's sales have gone flat, tests three causes (shift to online, stock problems, competition), and lets an independent reviewer reject weak findings. When the evidence is weak it says "inconclusive".

All store data is synthetic and labelled SYNTHETIC. Map and population data are public.

Each person on the team runs Codex on their own laptop. Your role's goal, deadlines and acceptance criteria are at the top of your role's brief in `docs/briefs/`; read them before every task.

## Live testing and demo
- The demo uses GPT-6.2 Sol (`gpt-6.2-sol`) with Fast processing requested (`service_tier=priority`) for model calls. The independent reviewer applies the deterministic rules.
- The owner starts live investigations from their authenticated terminal. Use a fresh run ID and a labelled synthetic DuckDB. Treat saved runs as recordings.

## Hard rules
- Never use or invent real company data, real retailer names, or internal business vocabulary. Stores are "Store 01" and so on; competitors are "Rival A" and so on.
- Language models plan, choose and explain. **Every number shown to a user comes from a deterministic tool call** that is logged with a call_id.
- Tools are pure Python. They read world files read-only and return the shared envelope from `schemas/`.
- No code outside `generator/` and `scorecard/` may open anything in `sealed/`. A test enforces this.
- Codex never opens `sealed/` or the `.env` file itself, and never prints the API key.
- Prompts, tool code and reviewer rules never name a store id (S01 to S20) or a planted week. A test searches `agent_team/`, `tools/` and `review/` for them.
- Constants come only from `config/constants.py`, as UPPER_CASE names; weeks are written 'YYYY-Www' (for example '2026-W44'). Never hard-code a threshold, window, radius or date.
- Write tests first. Run the full test command before opening a pull request. Keep pull requests small and inside your own folder.
- Do not change `schemas/` or `config/` without the whole team agreeing in chat.
- Do not add a dependency without asking the integrator (role B).
- Never commit secrets. The API key lives only in the `.env` file in the data folder; code reads it from there.
- Never commit lists of real company names. Tests check that only "Store NN" and "Rival X" names appear.
- Never create a top-level folder or package named `agents`: it would hide the openai-agents SDK, which imports as `agents`.

## The data folder (outside the repo)
`raw/`, `worlds/`, `sealed/`, `runs/` and `.env` are not in the repository. They live in one folder on each laptop, `~/blue-ocean-data/`, and code finds it through `DATA_DIR` in `config/constants`. This is because a Codex worktree only contains committed files; with a fixed data folder, every worktree sees the same data. In a new worktree, run the set-up command before anything else.
- `DATA_DIR` can be overridden by the environment variable `BO_DATA_DIR`.
- Tests never write to the data folder; they use a temporary folder.
- Codex's sandbox may block writes outside the worktree, so world builds and live runs are started by the person in their own terminal, using the commands in the Commands section.

## Working with the team through GitHub
GitHub is how every agent knows what the others are doing and why. Use the `gh` command; it needs network access, so ask your person to approve it when Codex asks.
- **The Team board** is one pinned issue titled "Team board". It is the shared noticeboard for all agents.
  - Before starting a task, read it: `gh issue view <board number> --comments`.
  - Post one short comment when you start a task, finish one, make an assumption others depend on, or take a decision others must follow. Format: `[brief] started | finished | assumption | DECISION: <one line>. Why: <one line>.`
- **Before starting a task, also:**
  - read your issue (`gh issue view <n>`);
  - list open pull requests (`gh pr list`) and read any that touch `schemas/`, `config/`, `fixtures/` or a folder you import from;
  - update your worktree from main: `git fetch origin`, then `git merge origin/main` (a worktree cannot check out `main` itself).
- **One issue per brief.** Work only on the issue you were given.
- **Pull request description:** fill in every heading of the template: Issue (`Closes #n`), What, Why, Interfaces touched, Depends on, Tests. Explain why, not only what, so other agents and reviewers can follow your reasoning. `gh pr create --body` does not fill the template for you; write the headings yourself.
- **Need a change in someone else's folder?** Do not edit it. Open an issue assigned to the folder's owner saying what you need and why, and tell your person to mention it in the team chat. Use a stub until it merges.
- **Need a change to `schemas/` or `config/`?** Open an issue labelled `interface-change`. Make no change until the whole team agrees in chat; record the outcome as a DECISION on the Team board.
- **Blocked?** Add the `blocked` label to your issue, with a comment saying what you are waiting for.

## Workflow
- One brief per Codex task, in its own worktree based on `main`, on a branch starting `codex/`.
- Keep pull requests small. Commit messages say what changed and why.
- Before merging:
  1. Update from main (`git fetch origin`, then `git merge origin/main`) and rerun the full test command.
  2. Wait for Codex review (comment `@codex review`) and fix or answer every comment. If no review arrives within 10 minutes, merge on passing tests. After 3:00pm, fixes may merge on passing tests without review.
  3. Add `codex-log/<brief>.md` to the same pull request: the pull request link and the number of review comments acted on.
- Never merge with failing tests.

## Code Review Rules
When reviewing a pull request, flag:
- a threshold, window, radius, date or effect size typed into code instead of read from `config/constants`;
- any code outside `generator/` and `scorecard/` that opens `sealed/`;
- a number shown to the user or written in a summary that does not come from a logged tool call;
- a screen without the SYNTHETIC banner;
- a real company or retailer name, or any secret or key;
- edits outside the folders that the pull request's role owns (see the table below);
- a change to `schemas/` or `config/` without a linked `interface-change` issue;
- a missing or empty "Why" in the description, or new code without tests.

## Layout and ownership
| Folder or file | Owner |
|---|---|
| `schemas/` | B; frozen at 11:00 |
| `config/` | D; frozen at 11:00 |
| `generator/`; `raw/`, `worlds/` and `sealed/` in the data folder | A |
| `agent_team/`, `replay/`; `runs/` in the data folder | B |
| `app/` | C |
| `tools/`, `review/`, `scorecard/` | D |
| `tests/<area>/` | Owner of that area |
| `fixtures/world_fixture.duckdb` | A |
| `fixtures/run_canned.jsonl` | C |
| `.github/`, `docs/briefs/`, `pyproject.toml`, `.gitignore`, this file | B |
| `docs/planted-scenarios.md` | D |
| `codex-log/<brief>.md` | The owner of that brief, one file each |

## Commands
- Set up: `uv sync --python 3.11`
- Test: `uv run python -m pytest --import-mode=importlib` (before the first tests land, pytest reports `no tests ran` and exits with status 5).
- App: `uv run streamlit run app/main.py` once the F-C app shell lands. F-C owns the `app/main.py` entry point.

## Conventions
- Python 3.11 with type hints. pandas and DuckDB for data; statsmodels for regression and Newey-West errors; geopandas and shapely for geometry; pydeck for maps.
- Weeks are ISO weeks with a Monday `week_start`. Coordinates are WGS84; distances are computed in EPSG:32647.
- World files are never committed. They are built by the generator from `raw/` in the data folder and a seed. Credit "© OpenStreetMap contributors" on every map.
- Each tool docstring states its inputs, outputs and which test covers it.
