"""Run deterministic B6 fallback investigations against generated worlds."""
import argparse
import asyncio
from functools import partial
from pathlib import Path

from agent_team import live
from agent_team.coordinator import run_investigation
from agent_team.reviewing import make_reviewer
from agent_team.run_log import call_logged_tool
from agent_team.summary import _fallback, validate_replay_summary
from config.constants import CATEGORIES, SCAN_WEEKS, SEEDS
from datetime import datetime, timezone
from schemas import Finding
from tools.compare_with_peers import trailing_window
from replay.paths import investigation_path
from replay.reader import read_run


async def investigate(world, seed, store, output):
    world = investigation_path(Path(world))
    output = investigation_path(Path(output))
    bound = {f.__name__:partial(f,world) for f in (
        live.channel_split,live.stock_history,live.nearby_competitors,live.before_after)}
    async def analyst(cause, writer, store_id, tools):
        name = {"competition":"nearby_competitors","online":"channel_split","stock":"stock_history"}[cause]
        evidence = call_logged_tool(writer,cause,tools[name],store_id=store_id)
        subject = {}
        if cause == "competition":
            rivals = evidence.details["competitors"]
            if not rivals:
                return None
            rival = min(rivals,key=lambda x:(x["distance_km"],x["competitor_id"]))
            subject = dict(competitor_id=rival["competitor_id"],event_week=rival["open_week"])
        if cause == "stock":
            selected = [cat for cat, values in evidence.details["categories"].items()
                        if (values["oos_change"]["low"] or 0)>0]
            subject = {"categories":selected or list(CATEGORIES)}
        finding = Finding.model_validate(dict(run_id=writer.run_id,store_id=store_id,
            finding_id=cause,cause=cause,subject=subject,claim="The recorded evidence was submitted for review.",
            effect=evidence.estimate,low=evidence.low,high=evidence.high,window=trailing_window(SCAN_WEEKS),
            evidence_for=[],evidence_against=[],call_ids=[evidence.call_id]))
        writer.append({"type":"finding",**finding.model_dump()})
        return finding
    def gap(writer):
        rows=call_logged_tool(writer,"coordinator",partial(live.scan,world)).details["stores"]
        return next(r["flagged"] for r in rows if r["store_id"]==store)
    async def summary(result,verdicts,*,log_path):
        text=_fallback(result)
        validate_replay_summary(log_path,text)
        return text
    result=await run_investigation(dict(type="run",mode="replay",world=seed,store_id=store,
        run_id=f"fallback-{seed}-{store}",started_at=datetime.now(timezone.utc).isoformat()),
        has_gap=gap,data_check=partial(live.data_check,world),build_tools=lambda _:bound,
        analyst=analyst,reviewer=make_reviewer(bound),summarize=summary,runs_dir=output,
        rank_accepted=lambda findings:findings[0].cause)
    summary_path = investigation_path(result.log_path.with_suffix(".summary.txt"))
    with summary_path.open("x", encoding="utf-8") as file:
        file.write(result.summary + "\n")
    rules=[r.root.rule for r in read_run(result.log_path) if r.root.type=="verdict"]
    print(seed, store, result.result.result, result.result.top_cause, rules, flush=True)
    return result


async def main(worlds, output):
    for seed in (SEEDS["demo"],*SEEDS["judge"],SEEDS["held_out_agent"]):
        stores = ["S05","S08","S07"] if seed==SEEDS["demo"] else ["S20"]
        if seed==SEEDS["held_out_agent"]:
            stores=[f"S{i:02}" for i in range(1,21)]
        for store in stores:
            await investigate(worlds/f"world_{seed}.duckdb",seed,store,output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worlds",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    asyncio.run(main(args.worlds,args.output))
