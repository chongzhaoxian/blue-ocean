Public-data loaders and the synthetic world generator. Role A owns this directory.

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
python3 -m generator.build_in_store_sales \
  --first-week 2024-W01 --as-of-week 2026-W44 --seed 1 \
  --output "$HOME/blue-ocean-data/worlds/syn_sales_daily.csv" \
  --detail-output "$HOME/blue-ocean-data/worlds/syn_sales_daily_detail.csv"
```

Use the [assortment catalog](in_store_assortment.csv) to split daily A–F sales into marketed audience, subcategory and collection. The detailed export contains one row per sold combination of store, date, category, audience, subcategory and collection. Zero-activity rows are available in the A–F export. `Raya` is stocked during the seasonal window in the sales plan, based on the published first day of Hari Raya Aidilfitri. The audience describes the product range. Units and RM sales sum back exactly to the A–F export by store, date and category.

## Calendar and holidays

The [calendar source dates](calendar/calendar_events.csv) and [builder](calendar/build_calendar.py) follow the [data dictionary](../docs/data-dictionary.md) and the [Role A brief](../docs/briefs/A-data.md#a1-load-public-data-1100). The daily exports cover 1 Jan 2024 through 1 Nov 2026 in Malaysia local time. The weekly exports cover ISO weeks 2024-W01 through 2026-W44. Join daily data on `date` and weekly data on `week_start`. `holidays` and `holiday_dates` are JSON arrays. Load `mega_sale` as text so `10.10` and `11.11` keep their original labels.

- `pub_calendar_daily.csv` and `pub_calendar.csv` use published federal holiday dates applicable across the Klang Valley and Ministry of Education Group B term breaks. The public calendar uses the festival dates themselves and includes the gazetted one-off holidays listed in the source CSV. State-only holidays, substitute days and school-specific closures are outside this shared calendar. The `school_holiday` flag represents scheduled term breaks.
- `asm_calendar_daily.csv` and `asm_calendar.csv` contain assumptions. Payday is the last calendar day of each month, including weekends. The recurring online mega-sale schedule comes from [`mega_sale_dates.csv`](calendar/mega_sale_dates.csv). Each row supplies a month, day and exact text label for every year in the export.
- `calendar_events.csv` preserves the dates beyond the sales cutoff. Holiday alignment needs the 8 Nov 2026 Deepavali date in 2026-W45 to recognize that its holiday week is outside the scan window. Use the source events for alignment lookahead and the 148-week rollup for joining observations.

Generate the four CSVs in a temporary folder from the repository root. Use that folder to inspect the data or load it into a DuckDB world.

```sh
calendar_output_dir=$(mktemp -d "${TMPDIR:-/tmp}/blue-ocean-calendar.XXXXXX")
python3 generator/calendar/build_calendar.py \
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
