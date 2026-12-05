# Codex briefs for 5 Dec (team Blue Ocean, draft 1, 3 Dec 2026)

These are plain-text task briefs with no code. On the day, paste one brief into one Codex task. Each brief names:
- the folders it may edit;
- the frozen interfaces it relies on;
- the tests to write first;
- when it is done.

| File | What it holds |
|---|---|
| AGENTS-draft.md | Text for the repo's AGENTS.md, committed in the first minutes |
| 0-freeze-hour.md | The four hour-one tasks that create the shared interfaces (10:00-11:00) |
| A-data.md | Role A briefs: data loading and the generator |
| B-agents.md | Role B briefs: agents, run logs, replay |
| C-app.md | Role C briefs: screens and map |
| D-stats.md | Role D briefs: tools, reviewer rules, scorecard |

## How to use one brief
1. Read your role's goal and acceptance criteria at the top of your role file, your issue (`gh issue view <n>`), the Team board, and the open pull requests.
2. In the Codex app, choose **Worktree** based on `main`, then paste the brief and the issue number. Click **Create branch here** before pushing.
3. Ask Codex to write the listed tests first and show them failing.
4. Let it implement until the tests pass and the project's test command is green.
5. Open a pull request using the template (it closes the issue and says why), then comment `@codex review`. Fix or answer every comment.
6. Add `codex-log/<brief>.md` to the same pull request (pull request link, review comments acted on), update from main (`git fetch origin`, then `git merge origin/main`), rerun the tests, then merge your own pull request.
7. Post "finished" on the Team board. At 12:00, 1:30 and 2:30, B checks a fresh clone of main runs end to end.

## Values that come from the frozen paper
Briefs say "frozen value" where the number comes from the "Frozen values" table in planted-scenarios.md, committed first on the day. Codex must read them from `config/constants`, never type them into code.
