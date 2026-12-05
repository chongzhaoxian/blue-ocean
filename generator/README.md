Public-data loaders and the synthetic world generator. Role A owns this directory.

## Rebuild the datasets locally

From the repository root, run `uv sync --python 3.11` once, then use the commands below. Use seed 1 for the seeded builds. Run in-store sales before stockouts, since stockouts use the daily sales keys. Build reviews after stockouts, online sales, and competitor openings. Keep generated CSVs in the local data folder or a temporary folder.

## Store master

[`syn_stores.csv`](syn_stores.csv) is the **SYNTHETIC** 30-store Klang Valley roster. `store_id` is the stable join key for sales and stockouts. `area_name` identifies the neighbourhood or township. `area_type` is the demo's peer-group label. `store_format` identifies a major mall, tier 2 mall, tier 3 mall, retail park or standalone store. The mall tiers are scenario assumptions.

The WGS84 coordinates are approximate neighbourhood pins for fictional storefronts. The real area names are based on Greater KL geography. [InvestKL regional map](https://www.investkl.gov.my/clients/asset_28B5D799-69B3-4BCB-B61B-D284619547A3/uploads/%5BINVESTKL%20PR2023%5D%20FULL_WEBSITE%20USE-UJaofi.pdf#page=6) · [Klang Valley retail areas](https://www.visitselangor.com/information/shopping-malls-in-klang-valley/)

Stores S01–S20 are the mall candidates for the documented demo. The generator's mall-point and planted-scenario placement rules apply when building a world. Stores S21–S30 cover retail parks and standalone sites for the full network.

## Daily in-store sales

Generate the seed 1 full-network exports through 1 November 2026 in the local data folder using the command below. Use `syn_sales_daily.csv` for A–F reporting and `syn_sales_daily_detail.csv` for audience, subcategory and collection analysis. Choose one grain per analysis to avoid counting the same sales twice.

The **SYNTHETIC** full-network sales export uses all 30 stores from the master. It has one row per store, open date and category, with `units` and `value_rm`. Join on `store_id`. Categories A–F map to womenswear, menswear, sportswear and kidswear in the [sales plan](in_store_sales_plan.json). The plan holds synthetic price, assortment and demand assumptions. The builder uses each store's opening date, size and format with the published holiday and school-break inputs and the month-end payday assumption.

The assumed full-year in-store targets for 2024, 2025 and 2026 are RM56 million, RM62 million and RM68 million. With indicative online shares of 15%, 17% and 19%, the corresponding full-company revenue is about RM65.9 million, RM74.7 million and RM84.0 million. The 2026 export ends on 1 November and therefore contains only year-to-date sales. Annual targets govern the simulated full years, with the export limited to the selected weeks.

Generate the clean full-network exports from the repository root. No sales are recorded before opening. Omit `--detail-output` to generate only the A–F file.

```sh
uv run python -m generator.build_in_store_sales \
  --first-week 2024-W01 --as-of-week 2026-W44 --seed 1 \
  --output "${BO_DATA_DIR:-$HOME/blue-ocean-data}/worlds/syn_sales_daily.csv" \
  --detail-output "${BO_DATA_DIR:-$HOME/blue-ocean-data}/worlds/syn_sales_daily_detail.csv"
```

Use the [assortment catalog](in_store_assortment.csv) to split daily A–F sales into marketed audience, subcategory and collection. The detailed export contains one row per sold combination of store, date, category, audience, subcategory and collection. Zero-activity rows are available in the A–F export. `Raya` is stocked during the seasonal window in the sales plan, based on the published first day of Hari Raya Aidilfitri. The audience describes the product range. Units and RM sales sum back exactly to the A–F export by store, date and category.

## Daily online sales

The **SYNTHETIC** online export uses the same date window, store openings and revenue assumptions as the full-network in-store sales. The annual online targets use the shared 15%, 17% and 19% channel shares and the in-store targets. The 2026 export ends on 1 November, so its sales cover part of the year. The [online sales plan](online_sales_plan.json) boosts demand on the last calendar day of each month and on the 9.9, 10.10, 11.11 and 12.12 campaigns from the calendar. These online-only weights redistribute annual revenue across dates.

- `syn_delivery_cells.csv` maps cell IDs to latitude and longitude. These are the centres of synthetic 1 km UTM cells within 6 km of a store pin. The grid contains only geometry and IDs. Population, district income and delivery addresses are outside this export.
- `syn_online_daily.csv` has one row for each cell and date, with `orders` and `value_rm`. Stores contribute demand only after opening, and their contribution decreases with distance from the cell.
- `syn_online.csv` sums daily orders and sales by cell and ISO week for the existing weekly schema. The channel-split tool expects matching `cell_id` values in the world's `pub_cells` table. Use the delivery-cell lookup for standalone attribution to the nearest store within the shared 5 km radius.

Generate the three CSVs from the repository root.

```sh
uv run python -m generator.build_online_sales \
  --seed 1 --output "${BO_DATA_DIR:-$HOME/blue-ocean-data}/worlds/online"
```

## Daily stockouts

The **SYNTHETIC** stockout export uses each `store_id`, `date` and A–F `category` from the daily in-store sales CSV. The sales keys determine the opening-date coverage. `syn_stock_daily.csv` records `out_of_stock` for each key, including `false` on ordinary days. A true flag means at least one tracked item in the category ran out during the day, so the category can still record sales.

The baseline samples roughly 0.3 stockout days per full store-category week, independently of sales. `syn_stock.csv` counts flagged days by store, Monday `week_start` and category. These exports describe background stockouts. Testing a stockout-driven decline requires a matched sales scenario.

```sh
uv run python -m generator.build_stockouts \
  --sales "${BO_DATA_DIR:-$HOME/blue-ocean-data}/worlds/syn_sales_daily.csv" --seed 1 \
  --output "${BO_DATA_DIR:-$HOME/blue-ocean-data}/worlds/stock"
```

## Competitor openings

`syn_competitors.csv` contains **18 SYNTHETIC** openings near stores in the 30-store network. There is one row per fictional rival, with `competitor_id`, `name`, `lat`, `lon`, `opening_date` (ISO date) and `category` (retailer assortment). General fashion rivals carry a broad range of clothing across audiences. Specialists focus on menswear, womenswear, kidswear, sportswear, modestwear, traditional wear, or denim and casualwear. The [opening plan](competitor_openings_plan.csv) supplies the synthetic dates, categories and target distances. The original W18 and W28 scenario events fall on 2 May and 11 July 2026.

The exported pins are synthetic positions calculated from the store locations in UTM zone 47N. They preserve the planned scenario distances. A separate local `competitor_retail_verification.csv` can record OpenStreetMap candidate points and their measured distances for review. Any associated change in sales is generated separately.

```sh
uv run python -m generator.build_competitors \
  --output "${BO_DATA_DIR:-$HOME/blue-ocean-data}/worlds/competitors/syn_competitors.csv"
```

The opening plan marks `C05` (Rival E, W18, near S03 and S04) and `C07` (Rival G, W28, near S05) as the fixed scenario openings. `C06` and `C08` are their two background events. For the fixed evaluation, export just those four openings. The `event_set` labels stay in the plan and are omitted from both CSV exports.

```sh
uv run python -m generator.build_competitors --evaluation-only \
  --output "${BO_DATA_DIR:-$HOME/blue-ocean-data}/worlds/competitors/syn_competitors_evaluation.csv"
```

For the weekly DuckDB tools, derive `open_week` from the date when loading the existing world table. Replace `path/to/syn_competitors.csv` with the generated path.

```sql
INSERT INTO syn_competitors (competitor_id, name, lat, lon, open_week)
SELECT competitor_id, name, lat, lon, strftime(opening_date::DATE, '%G-W%V')
FROM read_csv('path/to/syn_competitors.csv');
```

## Customer reviews

`syn_reviews.csv` contains **SYNTHETIC** reviews with `review_id`, `store_id`, `review_date`, `rating`, `language` and `text`. It uses the same opening dates and sales cutoff as the store roster. The [review templates](review_templates.json) are prewritten for deterministic generation, with 16 English and 4 Malay reviews per store and a mix of positive, mixed and negative ratings.

Stock complaints use dates with matching stockout flags. Rival mentions follow nearby openings, and campaign shopping mentions use campaign dates with online orders in nearby cells. S02 uses stockout dates for its affected categories, S03 mentions Rival E, and S09 has parking complaints across weeks W22–W26. The reviews are supporting evidence. Run the builder against the same sales world you intend to analyse, since it uses the stockout, online and competitor exports supplied for that world.

```sh
uv run python -m generator.build_reviews --seed 1 \
  --output "${BO_DATA_DIR:-$HOME/blue-ocean-data}/worlds/reviews/syn_reviews.csv"
```

## Calendar and holidays

The [calendar source dates](calendar/calendar_events.csv) and [builder](calendar/build_calendar.py) follow the [data dictionary](../docs/data-dictionary.md) and the [Role A brief](../docs/briefs/A-data.md#a1-load-public-data-1100). The daily exports cover 1 Jan 2024 through 1 Nov 2026 in Malaysia local time. The weekly exports cover ISO weeks 2024-W01 through 2026-W44. Join daily data on `date` and weekly data on `week_start`. `holidays` and `holiday_dates` are JSON arrays. Load `mega_sale` as text so `10.10` and `11.11` keep their original labels.

- `pub_calendar_daily.csv` and `pub_calendar.csv` use published federal holiday dates applicable across the Klang Valley and Ministry of Education Group B term breaks. The public calendar uses the festival dates themselves and includes the gazetted one-off holidays listed in the source CSV. State-only holidays, substitute days and school-specific closures are outside this shared calendar. The `school_holiday` flag represents scheduled term breaks.
- `asm_calendar_daily.csv` and `asm_calendar.csv` contain assumptions. Payday is the last calendar day of each month, including weekends. The recurring online mega-sale schedule comes from [`mega_sale_dates.csv`](calendar/mega_sale_dates.csv). Each row supplies a month, day and exact text label for every year in the export.
- `calendar_events.csv` preserves the dates beyond the sales cutoff. Holiday alignment needs the 8 Nov 2026 Deepavali date in 2026-W45 to recognize that its holiday week is outside the scan window. Use the source events for alignment lookahead and the 148-week rollup for joining observations.

Generate the four CSVs in a temporary folder from the repository root. Use that folder to inspect the data or load it into a DuckDB world.

```sh
calendar_output_dir=$(mktemp -d "${TMPDIR:-/tmp}/blue-ocean-calendar.XXXXXX")
uv run python -m generator.calendar.build_calendar \
  --first-week 2024-W01 --as-of-week 2026-W44 --output "$calendar_output_dir"
```

| Source key | Published schedule |
|---|---|
| `bkpp_2024` | [2024 federal holidays](https://www.kabinet.gov.my/wp-content/uploads/2024/11/hka_2024.pdf) |
| `bkpp_2025` | [2025 federal holidays](https://www.kabinet.gov.my/storage/2024/11/hka_2025.pdf) |
| `bkpp_2026` | [2026 federal holidays](https://www.kabinet.gov.my/storage/2025/08/HKA-2026.pdf) |
| `bkpp_gazettes` | [Federal gazette index, 15 Sep 2025 additional holiday](https://www.kabinet.gov.my/akta-dan-warta/) |
| `bkpp_raya_2026` | [Federal gazette, 20 Mar 2026 additional Hari Raya holiday](https://www.kabinet.gov.my/storage/2026/03/PUB-111_2026.pdf) |
| `moe_2023_24` | [2023/24 Ministry of Education academic calendar](https://www.moe.gov.my/storage/files/shares/pekeliling_dan_garis_panduan/surat_siaran/Kalendar_Akademik_Sesi_2023_2024.pdf) |
| `moe_2024_25` | [2024/25 Ministry of Education academic calendar](https://www.moe.gov.my/storage/files/shares/Takwim/Takwim%20Persekolahan/Kalendar%20Akademik%20Tahun%202024%202025.pdf) |
| `moe_2025_26` | [Revised 2025/26 Ministry of Education academic calendar](https://www.moe.gov.my/storage/files/shares/Takwim/Takwim%20Persekolahan/Kalendar%20Akademik%202025_2026%20%28Pindaan%29.pdf) |
| `moe_2026` | [2026 Ministry of Education academic calendar](https://www.moe.gov.my/storage/files/shares/Takwim/Takwim%20Persekolahan/Kalendar%20Akademik%202026.pdf) |

## Planted worlds and the offline run

Run `uv run python -m generator.build_planted` to generate the demo, six judge
worlds, and held-out world in the configured data folder. The builder reuses
the synthetic review corpus across seeds. The delivery grid uses synthetic
locations and placeholder demographic fields. These worlds are SYNTHETIC.

Run `uv run python -m replay.fallback WORLD_DIRECTORY EMPTY_REPLAY_DIRECTORY`
to generate the three demo replays, all judge-store replays, and the held-out
store replays without an API. The fallback uses fixed tool selection, frozen
review rules and a validated template summary. Each JSONL header records replay
mode. Use a fresh output directory for a new batch.
