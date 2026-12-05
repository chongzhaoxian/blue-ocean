# Planted scenarios (design on paper, draft 3, 20 Nov 2026)

This is the answer key the synthetic generator plants on 5 Dec. It is sealed from the analyst and reviewer agents, and only the scorecard reads it.

**Freeze rule:** effect sizes, analysis rules, reviewer thresholds and scoring definitions were designed on paper by 25 Nov; their values were written down on 4 Dec and confirmed before any code. They are not changed after the first commit; changes made on 5 Dec before any code are listed in that commit. This file is part of the repository's first commit, so judges can see the exam was written before the student.

Draft 3, after independent review. Power figures are hand estimates. The values themselves are in "Frozen values" below (proposed 4 Dec; confirm before the first commit).

## World settings (all stores)
- **Place:** Greater Kuala Lumpur. Fictional stores sit at real mall-type OpenStreetMap points; competitors are fictional names at real retail points.
- **Time:**
  - ISO weeks from 2024-W01 (week starting 1 Jan 2024) to **2026-W44** (week starting 26 Oct 2026). 2026-W44 is the "as of" week the app reports from.
  - The slowdown story starts at W16, about two quarters before the as-of week.
- **Grain:** store x week x category. Six neutral general-merchandise categories, A to F.
- **Calendar (2026 dates have passed; confirm each against the official federal list):**

  | Holiday | 2024 | 2025 | 2026 |
  |---|---|---|---|
  | Chinese New Year | 10 Feb | 29 Jan | 17 Feb |
  | Hari Raya Aidilfitri | 10 Apr | 31 Mar | 21 Mar |
  | Deepavali | 31 Oct (W44) | 20 Oct (W43) | 8 Nov (W45) |

  Also school holidays. Month-end payday is an assumption, labelled as such.
- **Baseline demand:** catchment population times a district income index.
- **Catchment radius:** one constant, `RADIUS_KM = 5`, used by the generator, catchment, nearby_competitors and the map ring.
- **Online:**
  - The base online share is 15% in Jan 2024 and rises 2 points a year everywhere, reaching about 19.5% by W16 2026.
  - Mega-sale days spike online orders only.
  - Online orders are generated per grid cell. **The generator spreads each store's online demand over cells with distance decay, while the tools credit each cell to its nearest store.** The two rules deliberately differ, so the detector does not share the generator's exact assumption.
- **Market:** the whole city softens by about 3% in 2026.
- **Background realism**, so no analyst can find its answer by lookup:
  - every store has occasional out-of-stock days (about 0.3 days a week per category);
  - two extra competitors open in 2026 near clean stores, with no effect;
  - every store gets some ordinary complaint reviews, including a few mentioning stock or rivals.
- **Noise:**
  - About 8% independent weekly noise per store-category.
  - A store-level drift of about 4% (AR(1), rho about 0.7).
  - One world file per seed. Every table and screen is labelled SYNTHETIC.

## Analysis rules (frozen with the scenarios)
- **Gap:** the store's year-on-year growth (each week against the same ISO week a year earlier) minus the median year-on-year growth of its peers. Using growth makes store size irrelevant.
- **Holiday-aligned gap:** the same calculation, but festive weeks are matched by their distance to the holiday date instead of by ISO week.
- **Peers:** all other stores of the same area type (city centre or suburban, about 10 each). Using the median limits the pull from planted stores (about 1 point; accepted and stated).
- **Scan:**
  - Trailing **26 weeks** (two quarters), up to the as-of week.
  - Flag when the holiday-aligned gap is below the frozen threshold, which targets at most 1 false flag in 100 clean stores.
  - Clean causes are planted at **-12%** or larger so they clear it.
- **Intervals:** Newey-West (HAC) standard errors with 8 lags. Naive standard errors are too narrow under drift.
- **Before-and-after checks** (local step, pre-event level, placebo) use the holiday-aligned gap, because S03's six weeks before its opening contain Hari Raya in both years.
- **Result types:**

  | Result | Decided by |
  |---|---|
  | No gap | The scan rule: the holiday-aligned gap is within the threshold |
  | Gap found, cause inconclusive | A gap exists, but no finding survives the reviewer |
  | Cause accepted | At least one finding is accepted |

## Reviewer rules (numeric; the reviewer calls its own tools; the model explains)
| Cause | Accept when | Reject when |
|---|---|---|
| Shift to online | The store's catchment online growth exceeds its peers' (interval above zero), and the combined in-store-plus-credited-online gap has an interval containing zero | Online growth interval crosses zero, or the combined gap is still significantly negative |
| Stock problem | Out-of-stock days in the named categories rise against their own baseline and peers (interval above zero), and the remaining categories show no gap | No rise in out-of-stock days, or the drop is spread across all categories |
| Competition | A local step at the opening: the 6 weeks after minus the 6 weeks before, against peers, has an interval below zero; and the 6 weeks before the opening are not already below baseline | (a) The 6 weeks before the opening are already significantly below baseline; (b) the local step's interval contains zero; or (c) peers with no opening show the same step (placebo) |

- The reviewer may send a finding back to its analyst once, with the reason, before giving a final verdict.
- Every verdict records the rule that decided it, including for acceptances.
- **Rule names (frozen) and order.** Each cause's rules are checked in the order listed; the first that fails is recorded. If none fails, the rule is `accept.all_rules_passed`.

  | Cause | Rules, in checking order |
  |---|---|
  | Shift to online | `online.online_growth`, `online.combined_gap` |
  | Stock problem | `stock.no_stock_rise`, `stock.spread_drop` |
  | Competition | `competition.pre_event_level` (a), `competition.local_step` (b), `competition.placebo` (c) |

- The reviewer reads what a finding is about from its `subject` field: the named categories for stock; the competitor and its opening week for competition.

## The stores
| Store | Role | Planted cause | Start (2026) | Size | Signal | Correct result |
|---|---|---|---|---|---|---|
| S01 | Clean | Shift to online | W16 | In-store -12% vs peers; catchment online about +50%, so the combined total is flat | Credited online orders rise as in-store sales fall | Shift to online accepted |
| S02 | Clean | Stock problem in 2 categories | W20 | Those categories -35%; others normal | Out-of-stock days jump in those 2 categories; reviews mention empty shelves | Stock problem accepted |
| S03 | Clean | Competitor opens 1.5 km away | W18 | -12%, as a step at the opening | Local step at W18; peers show none; some reviews mention the rival | Competition accepted |
| S04 | Weak signal | Same competitor, 4 km away | W18 | -3% (about 1.4 sigma) | Small dip within the drift | Usually no gap or inconclusive. Accepting competition is also correct (a planted cause) |
| S05 | **Demo hero** | Shift to online (true); competitor (timing decoy); duplicated week | Online ramp W16 to W22, then flat at -12%; competitor opens 3 km away W28; W30 duplicated | -12% | Already 12 points down before the opening; no extra step at W28 | Data check removes W30. Competition analyst claims W28. **Reviewer rejects with `competition.pre_event_level` (rule a, checked first): already down before the opening. Rule (b), no local step, would also fail.** Shift to online accepted |
| S06 | Calendar decoy | None; this store's Deepavali uplift is about +60% for 2 weeks, against about +20% at peers | n/a | The naive "last 4 weeks against the same weeks last year" view (W41-44) includes 2025's Deepavali (W43) but not 2026's (W45). Hand estimate: S06 about -23%, peers about -9%, a naive gap of about -14% | The weekly-report view shows a large drop; the 26-week holiday-aligned scan does not | No gap. Screen 1 shows the naive 4-week column next to the scan result, so the decoy is visible and the agent visibly declines it |
| S07 | No-problem store | None | n/a | Noise only | Nothing | No gap |
| S08 | **Unknown cause** | A -12% step with no online, stock or competitor signal | W20 | -12% | A gap that none of the three causes explains | **Gap found, cause inconclusive**: the clearest proof of the title |
| S09 | Reviews decoy | None in sales; a burst of angry reviews about parking | W22 | 0% | Reviews only | No gap. The review burst alone creates no flag and no cause |
| S10-S20 | Peers | None, plus the background realism | n/a | Noise, trend and calendar | Comparison group | Not flagged |

Kept out (cut list): the two-cause store and the own-store cannibalisation case.

## Next step as a small test
After the manager clicks approve, a plain function fills the card from a fixed mapping. Tools choose the control peers. Nothing is executed.

| Accepted cause | Action | Treated | Control | Metric | Duration |
|---|---|---|---|---|---|
| Shift to online | Click-and-collect promotion in the catchment; credit online sales to the store's target | The store | 3 matched peers | Combined in-store and catchment-online sales | 6 weeks |
| Stock problem | Raise the reorder point and minimum display quantity in the affected categories | Affected categories at the store | Same categories at 3 peers | Category sales and out-of-stock days | 4 weeks |
| Competition | Price and range check, plus an offer only in the cells nearest the rival | The store | 3 matched peers | In-store sales | 6 weeks |

## Judge "plant a cause"
- About 6 pre-generated cells:
  - shift to online, strong;
  - stock problem, strong;
  - competitor, strong;
  - competitor, weak;
  - nothing;
  - unknown cause.
- Each cell is its own world file, generated from a held-out seed. The judge store takes peer slot S20.
- **On stage:** the judge picks a cell at 0:00. That world starts a live run in the background, and the screen shows its run id and start time. The reveal comes at about 4:10 (the timed script in demo-and-qa.md is the source). If the live run has not finished or has failed, we play the pre-recorded replay of the same world and say that it is a replay. We never wait for a run on stage.

## Scorecard
1. **Statistics-only path over 30 seeds.** Every store in every seed is scored: 30 x 20 = 600 store-runs (proposed 4 Dec, replacing an unexplained "about 240"). No language model runs on this path; say so when quoting it.
   - recovery per scenario, as a table (the seeds vary the noise, not the effect size, so there is no curve);
   - the false-acceptance rate: [k] confidently wrong of [m] store-runs. With none, report the 95% upper bound, 3/[m] (rule of three): at most 0.5% for 600. Report the same for the S05-type trap alone: 30 cases, so at most 10%.
2. **Stretch:** a second seed set where online demand follows a different spatial rule. Report how much recovery degrades.
3. **Full agent run on one held-out seed:**

| Outcome | Definition |
|---|---|
| Correct find | The accepted cause matches the planted cause |
| Honest inconclusive | Inconclusive or no gap where the planted effect is weak, absent or outside the three causes |
| Confidently wrong | An accepted cause that matches no planted cause. **Headline number; target 0** |
| Missed | Inconclusive where a strong in-menu cause was planted |
| Scan false alarms | Clean, decoy or no-problem stores flagged by the scan |

## Frozen values (proposed 4 Dec; the owner and the statistics role confirm before the first commit)
The 25 Nov freeze named these values but this file did not record them. They go into `config/constants` unchanged. If a planted effect is not detected with these values on the day, we report that; we do not change the values.

| Name | Value | Used by |
|---|---|---|
| SCAN_GAP_MIN | The 26-week holiday-aligned gap must be -5% or lower | Scan |
| SCAN_CONF | 98% two-sided HAC interval; flag only if its upper end is below zero (a one-sided 1% test, matching "at most 1 false flag in 100 clean stores") | Scan |
| REVIEW_CONF | 95% two-sided HAC interval for every "interval above, below or containing zero" in the reviewer rules, including "significantly below baseline" | Reviewer |
| PLACEBO_PCT | Rule (c) fails if the store's local step is not below the 5th percentile of the peers' placebo steps | Reviewer |
| NOISE_SD | 8% weekly noise per store-category (log scale) | Generator |
| DRIFT | Store-level AR(1), rho 0.7, long-run standard deviation 4% (weekly step about 2.9%) | Generator |
| FESTIVE_UPLIFT | +20% in the holiday week and the week before, for Chinese New Year, Hari Raya Aidilfitri and Deepavali; S06 +60% for Deepavali | Generator |
| CITY_TREND_2026 | -3% for every store from 2026-W01 | Generator |
| ONLINE_SHARE | 15% at 2024-W01, rising 2 points a year | Generator |
| EFFECT_MAIN | -12% (S01, S03, S05, S08 and the strong judge cells) | Generator |
| EFFECT_WEAK | -3% (S04 and the weak-competitor judge cell) | Generator |
| ONLINE_RISE_S01 | +50% catchment online orders from W16 | Generator |
| STOCK_S02 | Categories C and D, -35%; out-of-stock days rise from about 0.3 to about 2.5 a week | Generator |
| SEEDS | Demo 1; scorecard 101-130; held-out agent run 131; judge 201-206 | Generator, scorecard |

## Checks the statistics role runs on the generated demo world (report the result; do not tune)
- Confirm the 26-week scan threshold and detection at -12% under the drift.
- Confirm the local-step power for S03: about 3 sigma at -12% over 6+6 weeks.
- Confirm the S05 ramp gives rule (a) a clear margin.
