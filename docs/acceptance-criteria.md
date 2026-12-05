# What the product does, in plain words (team Blue Ocean, draft 1, 4 Dec 2026)

A one-page summary for the team and the write-up. The detail is in spec.md, planted-scenarios.md and data-dictionary.md; if this page and those files disagree, those files win.

## In one sentence
Every week, the product compares each store with similar stores, picks out the ones falling behind, and has AI agents test three possible causes. A reviewer throws out any cause the evidence does not support. The product then says which cause holds up, or says honestly that it cannot tell.

## What data goes in
On the day, all store data is synthetic and labelled as such. A real retailer would supply the same tables from its own systems.

**About the stores (a retailer would supply these)**
| Data | Detail | Why it is needed |
|---|---|---|
| Store list | Location, size, city centre or suburban | Find similar stores to compare with, and draw the map |
| Weekly in-store sales | Per store, per week, per product category | The main signal: is the store falling behind? |
| Weekly online orders | Per 1 km square of the city, per week | See whether customers moved online, and credit those orders to the nearest store |
| Out-of-stock days | Per store, per category, per week | See whether empty shelves explain the drop |
| Competitor list | Location and opening week | See whether a new rival explains the drop |
| Customer reviews | Date, rating, text in English or Malay | Supporting evidence only, never proof on its own |

**About the city (public, free)**
| Data | Source |
|---|---|
| Malls, shops and district boundaries | OpenStreetMap |
| Population per area | Meta population grid (via HDX) |
| District household income | OpenDOSM |
| Public and school holidays | Official federal and Ministry of Education calendars |
| Paydays and mega-sale days (9.9, 10.10, 11.11, 12.12) | Our assumption, labelled on screen |

**How much history:** at least about a year and a half of weekly data, because each week is compared with the same week a year earlier over a 26-week window. The demo world has 148 weeks (Jan 2024 to Oct 2026).

## What it can catch
| Cause | How it knows, in plain words | Demo store |
|---|---|---|
| Customers moved online | In-store sales fell, but online orders from the same neighbourhood rose by about as much, so the total is roughly flat | S01, and S05 |
| Stock problem | Sales fell only in some categories, and those same categories had many more empty-shelf days | S02 |
| New competitor | Sales dropped sharply right when a rival opened nearby, and similar stores with no new rival did not drop at that time | S03 |

## What it correctly refuses to blame
| Trap | What a quick look would say | What the product says | Demo store |
|---|---|---|---|
| A rival that opened after the decline started | "The competitor did it" | Rejected: sales were already down before the opening, with no extra drop after it | S05 |
| Holiday falling in a different week this year | "Sales collapsed this month" | No problem: compared holiday to holiday, the store is normal | S06 |
| A burst of angry reviews | "Customers are unhappy, sales must be falling" | No problem: sales did not move | S09 |
| Normal ups and downs | "Something is wrong" | No problem: within normal variation | S07 |
| A week recorded twice | Wrong totals | Data check removes the copy and says so | S05 |

## What it admits it cannot explain
| Situation | What the product says | Demo store |
|---|---|---|
| A real drop with a cause outside the three it knows | "Gap found, cause inconclusive" | S08 |
| A very small drop, hard to tell from normal variation | "No gap" or "inconclusive" (naming the true cause is also fine) | S04 |

## What it can do
1. **Weekly scan:** list all 20 stores and flag the ones falling behind similar stores, next to the figure a normal weekly report would show.
2. **Data check:** find and fix duplicated or missing weeks before any analysis.
3. **Investigate:** three AI analysts each test one cause, choosing their own checks.
4. **Challenge:** a reviewer accepts or rejects each finding using fixed rules, can send a finding back once for another try, and names the rule that decided it.
5. **Explain:** causes ranked by evidence, with what argues against each, a map of the store's neighbourhood and a plain-language summary.
6. **Recommend:** one next step for the accepted cause, set up after the manager approves it as a fair test against 3 similar stores. The product does not run the test.
7. **Show its working:** clicking any number opens the calculation that produced it.
8. **Prove its accuracy:** a scorecard over 30 test worlds shows how often it is right and how often it is confidently wrong. These 30 worlds run the statistics and reviewer rules without the AI. The full agent run is scored on one held-out world.
9. **Let judges test it:** a judge picks a hidden cause, and the product's answer is revealed against it.

## Acceptance criteria: we call it done when
**The story works**
- [ ] The scan flags S01, S02, S03, S05 and S08, and does not flag S06, S07, S09 or the peer stores. S04 may go either way.
- [ ] S05: the duplicated week is removed, the competitor is rejected with the rule named, and the online shift is accepted.
- [ ] S08 returns "gap found, cause inconclusive".
- [ ] S06 shows a large drop in the weekly-report column but no flag.
- [ ] Approving the next step produces a filled test card.

**It can be trusted**
- [ ] Every number on screen links to a logged calculation.
- [ ] A summary containing a number not found in the log is rejected (tested).
- [ ] No agent can open the answer key (tested).
- [ ] Every verdict names the rule that decided it.
- [ ] Every screen carries the SYNTHETIC banner.

**It is proven**
- [ ] The scorecard shows the confidently-wrong count over 600 store tests (statistics path, no language model). The target is 0, and the result is reported honestly whatever it is.
- [ ] A live judge run reveals correctly against its sealed answer, and so do all 6 fallback replays.

**It survives the stage**
- [ ] The S05, S08 and S07 replays and the judge replays play end to end with Wi-Fi off.
- [ ] The backup video is recorded by 3:30pm.

## What it does not do (say so if asked)
- It knows three causes only: online shift, stock problems and competitors. Anything else comes back as "inconclusive".
- It works on weekly data, not daily, and it does not forecast.
- It recommends a test but does not run it.
- Income is at district level, not neighbourhood level.
- It flags most drops of about 12% or more against similar stores, but names the right cause less often than it flags; the scorecard gives the measured rates. Smaller drops usually come back as "inconclusive".
- It needs a group of similar stores to compare with: about 10 per area type in the demo.
- All store data in the demo is synthetic. No real retailer's data is used.
