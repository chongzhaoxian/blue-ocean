# Demo script and Q&A answers (team Blue Ocean, draft 1, 4 Dec 2026)

The [organiser briefing](organiser-briefing.md) gives each round a 6-minute demo or pitch. Round one is in assigned breakout rooms with 2 minutes of Q&A. The final is on the main stage with 4 minutes of Q&A. Confirm the assigned room, screen and adapter, whether judges may click, and whether pushes after 4:30pm are allowed. If the organisers shorten the slot, use the 3-minute version below. Every number below is a placeholder: use the figures from the day's real runs. C presents and leads the Q&A. A drives the laptop and is the backup presenter. The owner keeps the script's numbers up to date and times every run. First dry run at 2:30pm on whatever works. Rehearse twice with a timer between 3:30pm and 4:10pm, and once more after submitting. Be ready for round one by 4:35pm and, if we advance, for the final by 7:00pm while the team confirms the judging schedule.

## Before the judges arrive
- The app is open on the judge menu, with replays loaded as fallback and Wi-Fi not required. Live mode is on if the 3:00pm timed live run finished in under 90 seconds. Every screen shows LIVE or REPLAY, with the run id and recording time.
- The video is ready on a second laptop.
- Everyone knows which questions are theirs (see the last section).

## The 6-minute script
| Time | Screen | Say (short) | Show |
|---|---|---|---|
| 0:00 | Judge menu | "Pick a hidden cause. We plant it in one store you cannot see, and reveal it at the end." | The judge clicks a cause. The run id and start time appear. |
| 0:20 | 1. Scan | "This is what a manager sees each Monday. S06 looks terrible in the normal weekly report, but that is only Deepavali falling in a different week this year. Compared holiday to holiday, it is fine. S05 is really falling behind." | Point at the two columns for S06, then S05's flag. |
| 1:00 | 2. Store S05 | "First, a data check: one week was recorded twice, so it was removed. These blue squares are online orders from this store's neighbourhood, credited back to it." | The data-check line, then the map. About 10 seconds on the data check. |
| 1:30 | 3. Causes | "Statistics measure, agents investigate, rules decide. Here the competition analyst chose what to check: it picked the rival that opened in week 28, 3 km away, and the six weeks either side. The reviewer is the sceptic, and rejected it: sales were already down 12 points before the opening, with no extra drop after it. Without the reviewer, the manager would respond to a rival that did not cause the drop." | First the trace panel line where the analyst picked the rival and the week (about 10 seconds), then the struck-through card and its rule name, then the chart with both markers. Slow down here. |
| 2:30 | 3. Causes | "The cause that survived: customers moved online. In-store is down 12%, but in-store plus online together is flat." | The accepted card. Click one number to show its logged calculation. |
| 3:10 | 4. Next step | "The manager approves one action, and it becomes a fair test against 3 similar stores, not a guess." | Click Approve; the test card appears. Under 20 seconds. |
| 3:30 | S08 | "This store also dropped 12%, but none of our three causes explain it. The system says so instead of inventing an answer." | "Gap found, cause inconclusive". |
| 4:10 | 5. Scorecard | "Your store: you planted [cause]; the system found [result]." | The reveal: the finished live run, or the replay if labelled so. |
| 4:40 | 5. Scorecard | "Across 30 test worlds and [600] store tests on the statistics path, it was confidently wrong [k] times." If k is 0, add: "That means at most 0.5%, by the rule of three." | The table and the bound. |
| 5:10 | Repo | "Codex built this today: [n] parallel tasks, tests first, every change through a pull request, Codex reviewing [n] of [m]. The answer key was committed before any code." | The commit history, then codex-log/. |
| 5:40 | Close | "An AI analyst that tells you when it is wrong." If time remains: "Pick any store and we will investigate it live." | Stop, or click Investigate on the judge's chosen store. |

## The 3-minute version (if the slot is shorter)
| Time | Screen | Say and show |
|---|---|---|
| 0:00 | Judge menu | The judge picks a hidden cause; its live run starts. |
| 0:15 | S05 Causes | The competition card rejected with its rule, then the accepted online card. Statistics measure, agents investigate, rules decide. |
| 1:30 | S08 | "Gap found, cause inconclusive": it says so instead of inventing an answer. |
| 2:00 | Scorecard | The judge's store revealed against its sealed answer, then the confidently-wrong count. |
| 2:45 | Close | "An AI analyst that tells you when it is wrong." |

**If something fails:** say "let me show the recorded run", switch to the replay or the video, and carry on. Do not debug in front of the judges.

## Q&A: two-line answers
| Question | Answer | Who |
|---|---|---|
| Is this real company data? | No. Public Kuala Lumpur map and population data, with clearly labelled synthetic stores. No real retailer's data is used. | C |
| You planted the answers yourselves, so of course it finds them. | The answer key and rules were committed before any code; the timestamps are in the repo. The analysts never see the key, and the judges' own cause is the independent test. [If the demo-seed rule is accepted:] The demo world was chosen by a rule committed before any run; the scorecard and judge worlds were not chosen. | D |
| How do you know the AI is not making numbers up? | The AI never calculates. Every number comes from a logged calculation, and a checker rejects any summary containing a number that is not in the log. | B |
| Is the scorecard the agents or just statistics? | The 600-store scorecard is the statistics path without a language model, so it can run many times. The full agent run is scored on a held-out world and on the judge's store. | D |
| What if nothing is wrong with the store? | It says "no gap", as with S07 and S06. That is counted as correct, not as a miss. | D |
| How do you know the ranking is right? | Causes are ranked by effect size relative to its uncertainty, and only causes the reviewer accepts can rank first. The scorecard checks the top cause against the answer key. | D |
| Why agents, not a dashboard? | A dashboard shows that sales fell. Agents decide what to check, argue for a cause, and get challenged and sent back; the fixed rules keep the verdict trustworthy. | B |
| What would a real retailer plug in? | Weekly store sales by category, online orders by delivery area, out-of-stock days, competitor openings and reviews. The tables are in the data dictionary. | C |
| How is this different from existing "explain the drop" tools? | Business-intelligence tools with driver analysis rank likely drivers. Ours tries to falsify each cause and says "inconclusive" when none survives. The closest research is POPPER (ICML 2025), which also falsifies hypotheses with agents. | D |
| Why should Sea care? | The same engine fits marketplace sellers: a shop falling behind similar shops, with the causes being stock, competition or traffic moving elsewhere. | C |
| What does it not do? | It knows three causes, works weekly, and recommends a test without running it. Anything else comes back "inconclusive". | C |
| What did Codex do versus the team? | The team wrote the plan, rules and briefs; Codex wrote the code and tests in parallel tasks, and Codex reviewed [n] of [m] pull requests. The counts are in codex-log/. | B |
| Does it get better the more it runs? | The rules do not learn, on purpose: a reviewer that tunes itself on its own results can talk itself into wrong answers. What adapts is the investigation, through the send-back loop, and in use every approved test adds a measured outcome. | B |
| If you deleted the language models, would any verdict change? | No, by design: verdicts come from fixed rules, which is why we can test them 600 times. The agents decide what to check (which rival, which weeks, which comparison) and explain it; without them a person does that by hand. | B |
| Zero in 600 does not prove it is never wrong. | Agreed. Zero in 600 means at most 0.5% at 95% confidence. For the hardest trap, the S05 decoy, there are only 30 cases, so the bound there is 10%. | D |
| You wrote the generator and the statistics, so they share your assumptions. | Yes, and that is the main limit. The test shows the pipeline finds what it should and refuses what it should not; it does not prove our model of the world. The next step is worlds built on different assumptions, then real data. | D |
