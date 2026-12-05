# Data dictionary (draft 2, 20 Nov 2026)

Team Blue Ocean. This is a written plan; every table is generated or loaded on 5 Dec. Read it with spec.md (tools and records) and planted-scenarios.md (answer key and analysis rules). Draft 2, after independent review.

## Conventions
- **World files:**
  - One read-only DuckDB file per seed: `worlds/world_<seed>.duckdb`.
  - The demo world, the 30 scorecard seeds and the 6 judge cells are each their own file. In a judge file, the judge store takes slot S20.
  - Agents' tools open world files read-only.
- **Run logs:** JSONL files, one per run: `runs/<run_id>.jsonl`. They are never written inside a world file.
- **Sealed:** `sealed/` holds the answer keys and generator settings. A test fails if any agent tool can open it.
- **Time:**
  - ISO weeks from 2024-W01 (week starting Mon 1 Jan 2024) to 2026-W44 (week starting Mon 26 Oct 2026), 148 weeks.
  - `week_start` is the Monday date, Malaysia time.
  - The app reports as of 2026-W44.
- **Space:**
  - Coordinates in WGS84 (EPSG:4326).
  - Distances and buffers in UTM zone 47N (EPSG:32647), which covers Greater KL.
  - Distances in km. One constant, `RADIUS_KM = 5`.
- **Money:** ringgit (RM); all sales values are synthetic.
- **Names:**
  - Synthetic tables start with `syn_`, public tables with `pub_`, assumption tables with `asm_`.
  - Store ids S01 to S20; competitors C01 onward; categories A to F.
- **No primary key on syn_sales,** so the planted S05 duplicate can load. data_check finds it.

## Public tables (built from raw downloads)
| Table | Grain | Columns |
|---|---|---|
| pub_places | One OSM point | osm_id, kind (mall or retail), lat, lon |
| pub_cells | One 1 km cell within 6 km of any store | cell_id, lat, lon (centroid), population (summed from the 30 m grid), district (from OSM district boundaries), income_index (district median household income divided by the Greater KL median; district-level only, and the screen says so) |
| pub_calendar | One week | week_start, iso_year, iso_week, holidays (names), holiday_dates, school_holiday (true/false) |

## Assumption table (not from a public source; labelled on screen)
| Table | Grain | Columns |
|---|---|---|
| asm_calendar | One week | week_start, payday_in_week (true/false), mega_sale (9.9, 10.10, 11.11 or 12.12; empty if none) |

## Synthetic tables (fixed seed per world file)
| Table | Grain | Columns | Used by |
|---|---|---|---|
| syn_stores | One store | store_id, name ("Store 01"), lat, lon (from a pub_places mall point), size_band (S, M or L), area_type (city centre or suburban), opened | Scan, peers, map |
| syn_competitors | One competitor | competitor_id, name ("Rival A"), lat, lon, open_week. Includes two openings near clean stores with no effect | nearby_competitors, map |
| syn_sales | Store x week x category | store_id, week_start, category, units, value_rm. In-store only | compare_with_peers, before_after, scan |
| syn_online | Cell x week | cell_id, week_start, orders, value_rm. Generated with distance decay from all stores | channel_split |
| syn_stock | Store x week x category | store_id, week_start, category, out_of_stock_days (0 to 7). Background of about 0.3 days a week everywhere | stock_history |
| syn_reviews | One review | review_id, store_id, review_date, rating (1 to 5), language (en or ms), text. Written by the LLM to match each store's scenario plus background complaints; about 20% Malay | search_reviews |

**Planted fault:** S05's 2026-W30 rows appear twice in syn_sales. Any other fault is a bug.

## Derived at run time (not stored)
- **Peers:** all other stores of the same area_type. Their median is the baseline.
- **Cell assignment:** each cell goes to its nearest store within RADIUS_KM. This differs on purpose from the generator's distance decay.

## Run log lines (`runs/<run_id>.jsonl`)
| type | Fields |
|---|---|
| run | run_id, world (seed), store_id, mode (live or replay), started_at |
| tool_call | call_id, agent, tool, inputs, estimate, low, high, n, window, details, at |
| finding | finding_id, store_id, cause, subject, claim, effect, low, high, window, evidence_for, evidence_against, call_ids |
| verdict | finding_id, result, rule, reason, call_ids, sent_back |
| store_result | store_id, result (no gap, gap found but inconclusive, or cause accepted), top_cause |
| test_card | card_id, action, treated, control_ids, metric, weeks, approved_at |

Every line also carries run_id, so a line can be traced to its run on its own.

## Sealed (generator and scorecard only)
| File | Holds |
|---|---|
| sealed/answer_<seed>.json | store_id, planted cause, start week, size, decoys |
| sealed/generator_<seed>.json | Noise levels, drift, festive uplift per store, city trend, online share and growth, distance-decay setting |

## Sizes per world file (rough)
| Table | Rows |
|---|---|
| syn_sales | About 17,800 (20 stores x 148 weeks x 6 categories) |
| syn_online | About 120,000 (about 800 cells x 148 weeks) |
| syn_reviews | About 400 |

## Raw downloads (before the day; untouched; owner: data and generator)
| Source | Use | Licence (check before the repo is public) |
|---|---|---|
| Geofabrik Malaysia-Singapore-Brunei OSM extract | Mall and retail points; district boundaries (admin level 6) | ODbL: credit "© OpenStreetMap contributors". World files are derived databases, so **commit the build script, not the world files**, or licence the data folder under ODbL |
| OpenDOSM population_district, hies_district | District population and income | Believed CC BY 4.0; confirm on the page |
| HDX Malaysia population grid (Meta, 2020, 30 m) | Cell population, aggregated to 1 km | Believed CC BY 4.0; confirm |
| Official federal public holiday list, 2024 to 2026 | pub_calendar | Public notice; confirm each date |
| Ministry of Education school calendar, 2024 to 2026 | school_holiday | Public notice |

Record for each file: URL, download date, file name and checksum.

## Decisions (recommended by the review; the team confirms at the kickoff)
- 1 km cells; 500 m would be false precision at four times the rows.
- Malay reviews at about 20%, with a frozen English and Malay term list.
- income_index stays at district level, stated on screen.
