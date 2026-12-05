"""Build SYNTHETIC planted worlds from a generator-export baseline DuckDB."""
import argparse
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import numpy as np
import pandas as pd
from generator import build_in_store_sales, build_online_sales, build_reviews, build_stockouts
from generator.build_online_sales import delivery_grid
from generator.calendar.build_calendar import build as build_calendar
from generator.build_competitors import build as build_competitors

from config import constants as cfg


def review_export(directory: Path) -> Path:
    """Generate the common synthetic review corpus reused across seeds."""
    seed = cfg.SEEDS["demo"]
    sales = directory / "sales.csv"
    build_in_store_sales.build(cfg.FIRST_WEEK, cfg.AS_OF_WEEK, seed, sales)
    build_stockouts.build(sales, seed, directory / "stock")
    build_online_sales.build(cfg.FIRST_WEEK, cfg.AS_OF_WEEK, seed, directory / "online")
    build_competitors(directory / "competitors/syn_competitors.csv", evaluation_only=True)
    output = directory / "reviews.csv"
    build_reviews.build(directory, seed, output)
    return output


def build(output: Path, seed: int, baseline: Path | None = None, *, reviews_csv: Path | None = None) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    path = output / f"world_{seed}.duckdb"
    judge_cells = dict(zip(cfg.SEEDS["judge"], ("online", "stock", "competition", "weak", "none", "unknown")))
    roles = {"S01": "online", "S02": "stock", "S03": "competition", "S04": "weak",
             "S05": "ramp", "S08": "unknown", "S20": judge_cells.get(seed, "none")}
    rng = np.random.default_rng(seed)
    with TemporaryDirectory(dir=output) as staging:
        candidate = Path(staging) / path.name
        with duckdb.connect(str(candidate)) as db:
            db.execute((Path(__file__).parent / "schema/world.sql").read_text())
            inputs = Path(__file__).parent
            stores = pd.read_csv(inputs / "syn_stores.csv").query("store_id <= 'S20'")
            db.execute("INSERT INTO syn_stores SELECT store_id,name,lat,lon,size_band,area_type,opened FROM stores")
            build_calendar(cfg.FIRST_WEEK,cfg.AS_OF_WEEK,Path(staging))
            for table in ("pub_calendar","asm_calendar"):
                db.execute(f"INSERT INTO {table} SELECT * FROM read_csv_auto(?)",[str(Path(staging)/f"{table}.csv")])
            rival_file = Path(staging)/"competitors.csv"
            build_competitors(rival_file,evaluation_only=True)
            db.execute("INSERT INTO syn_competitors SELECT competitor_id,name,lat,lon,strftime(opening_date,'%G-W%V') FROM read_csv_auto(?)",[str(rival_file)])
            plan = json.loads((inputs/"online_sales_plan.json").read_text())
            grid, raw_weights = delivery_grid(stores.to_dict("records"),plan)
            cells = pd.DataFrame(grid,columns=["cell_id","lat","lon"])
            db.execute("INSERT INTO pub_cells SELECT cell_id,lat,lon,0,'SYNTHETIC fallback',1 FROM cells")
            if baseline is not None:
                with duckdb.connect(str(baseline),read_only=True) as source:
                    reviews = source.execute("SELECT * FROM syn_reviews WHERE store_id <= 'S20'").fetchdf()
                    db.execute("INSERT INTO syn_reviews SELECT * FROM reviews")
            else:
                reviews_path = reviews_csv or review_export(Path(staging))
                db.execute("INSERT INTO syn_reviews SELECT * FROM read_csv_auto(?) WHERE store_id <= 'S20'", [str(reviews_path)])
            weights = raw_weights.T.copy()
            weights /= weights.sum(axis=1,keepdims=True)
            weeks = pd.date_range(
                pd.Timestamp.fromisocalendar(*map(int,cfg.FIRST_WEEK.split("-W")),1),
                pd.Timestamp.fromisocalendar(*map(int,cfg.AS_OF_WEEK.split("-W")),1),freq="W-MON")
            sales, stock, online = [], [], []
            drift = np.zeros(len(stores))
            rho = cfg.DRIFT["rho"]
            if roles["S20"] in ("competition","weak"):
                db.execute("INSERT INTO syn_competitors SELECT 'CJ','Rival J',lat,lon,(SELECT open_week FROM syn_competitors WHERE competitor_id='C05') FROM syn_stores WHERE store_id='S20'")
            # The freeze stores these scenario dates in the scenario table and
            # opening plan. Read them there until the shared constants expose them.
            design = (inputs.parent / "docs/planted-scenarios.md").read_text(encoding="utf-8")
            hero = next(line for line in design.splitlines() if line.startswith("| S05 |"))
            ramp_end = int(re.search(r"ramp W\d+ to W(\d+)", hero).group(1))
            duplicate_week = int(re.search(r"W(\d+) duplicated", hero).group(1))
            ramp_start = int(cfg.ONLINE_RISE_START_WEEK.split("-W")[1])
            scenario_year = cfg.ONLINE_RISE_START_WEEK[:4]
            stock_start = json.loads((inputs / "review_templates.json").read_text())["stock_focus"]["first_week"]
            opening_week = db.execute("SELECT open_week FROM syn_competitors WHERE competitor_id='C05'").fetchone()[0]
            for monday in weeks:
                iso = monday.strftime("%G-W%V")
                drift = rho*drift + rng.normal(0,cfg.DRIFT["long_run_sd"]*np.sqrt(1-rho*rho),len(stores))
                channel = []
                orders = []
                for i,s in enumerate(stores.store_id):
                    role = roles.get(s)
                    base = np.exp(drift[i]+rng.normal(0,cfg.NOISE_SD,len(cfg.CATEGORIES))) * 10000
                    if iso >= cfg.CITY_TREND_START_WEEK:
                        base *= 1+cfg.CITY_TREND_2026
                    for festival, dates in cfg.HOLIDAY_DATES.items():
                        if any(0 <= (d-monday.date()).days//7 <= cfg.FESTIVE_UPLIFT["weeks_before"] for d in dates):
                            base *= 1+cfg.FESTIVE_UPLIFT["overrides"].get((s,festival),cfg.FESTIVE_UPLIFT["default"])
                    effect = np.zeros(len(base))
                    oos = np.full(len(base),cfg.STOCK_S02["baseline_oos_days"])
                    if role in ("online","ramp") and iso >= cfg.ONLINE_RISE_START_WEEK:
                        progress = min(1,(monday.isocalendar().week-ramp_start)/(ramp_end-ramp_start)) if role=="ramp" else 1
                        effect[:] = cfg.EFFECT_MAIN*progress
                    if role in ("competition","weak") and iso >= opening_week:
                        effect[:] = cfg.EFFECT_WEAK if role=="weak" else cfg.EFFECT_MAIN
                    if iso >= stock_start:
                        if role=="unknown":
                            effect[:] = cfg.EFFECT_MAIN
                        if role=="stock":
                            selected = np.isin(cfg.CATEGORIES,cfg.STOCK_S02["categories"])
                            effect[selected] = cfg.STOCK_S02["sales_effect"]
                            oos[selected] = cfg.STOCK_S02["planted_oos_days"]
                    amounts = base*(1+effect)
                    share = cfg.ONLINE_SHARE["initial_share"]+cfg.ONLINE_SHARE["annual_increase"]*(monday.year-weeks[0].year)
                    normal = base.sum()*share/(1-share)
                    shifted = (base-amounts).sum() if role in ("online","ramp") else 0
                    channel.append(normal+shifted)
                    orders.append(normal/100*(1+cfg.ONLINE_RISE_S01*(effect[0]/cfg.EFFECT_MAIN) if role in ("online","ramp") else 1))
                    for cat,value,days in zip(cfg.CATEGORIES,amounts,rng.binomial(7,oos/7)):
                        row=(s,monday,cat,round(value/100),value)
                        sales.append(row)
                        if s=="S05" and iso==f"{scenario_year}-W{duplicate_week:02}":
                            sales.append(row)
                        stock.append((s,monday,cat,days))
                online.append(pd.DataFrame(dict(cell=cells.cell_id,week=monday,orders=np.rint(np.einsum("i,ij->j",orders,weights)).astype(int),value=np.einsum("i,ij->j",channel,weights))))
            for table,frame in (("syn_sales",pd.DataFrame(sales)),("syn_stock",pd.DataFrame(stock)),("syn_online",pd.concat(online))):
                db.execute(f"INSERT INTO {table} SELECT * FROM frame")
        candidate.rename(path)
    return path


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",type=Path)
    parser.add_argument("--output",type=Path,default=cfg.DATA_DIR/"worlds")
    args=parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output) as staging:
        reviews_csv = None if args.baseline else review_export(Path(staging))
        for seed in (cfg.SEEDS["demo"], *cfg.SEEDS["judge"], cfg.SEEDS["held_out_agent"]):
            print(build(args.output, seed, args.baseline, reviews_csv=reviews_csv), flush=True)
