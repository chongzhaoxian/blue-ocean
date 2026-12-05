"""Weekly sales evidence and a sourced briefing for the regional manager."""

from datetime import date, datetime, timedelta, timezone
from html import escape
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zoneinfo import ZoneInfo

import streamlit as st

from agent_team.run_log import RunLogWriter, call_logged_tool
from app.analyst_chat import public_url
from config.constants import SEEDS


def iso_week(day: date) -> str:
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def weekly_sales(*, sales: dict, monday: str, call_id: str) -> dict:
    """Calculate totals and like-for-like YoY from the loaded selected-world sales."""
    current_week = date.fromisoformat(monday)
    year, week, _ = current_week.isocalendar()
    try:
        prior_date = date.fromisocalendar(year - 1, week, 1).isoformat()
    except ValueError:  # The prior year can lack ISO week 53.
        prior_date = None
    total = matched_current = matched_prior = comparable = 0
    for store in sales["stores"]:
        current = store["history"].get(monday)
        if current is None:
            continue
        total += current
        previous = store["history"].get(prior_date)
        if previous and (not store["opened"] or store["opened"] <= prior_date):
            matched_current += current
            matched_prior += previous
            comparable += 1
    label = iso_week(current_week)
    return {
        "call_id": call_id, "tool": "weekly_overview_sales",
        "inputs": {"week": label, "prior_week": iso_week(date.fromisoformat(prior_date)) if prior_date else None},
        "estimate": (matched_current - matched_prior) / matched_prior if matched_prior else None,
        "low": None, "high": None, "n": comparable, "window": {"start": label, "end": label},
        "details": {"sales_rm": total / 100, "matched_current_rm": matched_current / 100,
                    "matched_prior_rm": matched_prior / 100},
    }


def logged_weekly_sales(sales: dict, monday: str, runs: Path):
    header = {"type": "run", "run_id": uuid4().hex, "world": SEEDS["demo"], "store_id": "regional",
              "mode": "replay", "started_at": datetime.now(timezone.utc).isoformat()}
    with RunLogWriter(header, runs_dir=runs) as writer:
        return call_logged_tool(writer, "coordinator", weekly_sales, sales=sales, monday=monday)


def local_event_window(today: date) -> list:
    monday = today - timedelta(days=today.weekday())
    return [
        (label, monday + timedelta(weeks=offset), monday + timedelta(weeks=offset, days=6))
        for label, offset in (("Last week", -1), ("This week", 0), ("Next week", 1))
    ]


def present_weekly_brief(sales: dict, monday: str, investigations: dict) -> dict:
    state = st.session_state
    if "weekly_brief_logs" not in state:
        state.weekly_brief_logs = TemporaryDirectory(prefix="blue-ocean-weekly-evidence-")
    metric_key = (sales["source"], monday)
    snapshots = state.setdefault("weekly_brief_facts", {})
    if metric_key not in snapshots:
        snapshots[metric_key] = logged_weekly_sales(sales, monday, Path(state.weekly_brief_logs.name))
    metric = snapshots[metric_key]
    total = metric.details["sales_rm"]
    change = metric.estimate
    comparison = (f"{change:+.1%} vs. the same week last year" if change is not None else "Year-over-year comparison unavailable")
    week_label = metric.inputs["week"]
    with st.container(key="weekly_snapshot"):
        st.html(
            f'<div class="weekly-strip"><div><span>{escape(week_label)} in-store sales</span>'
            f'<strong>RM {total / 1_000_000:.2f}M</strong></div>'
            f'<p>{escape(comparison)}</p></div>'
        )
    return {"text": f"Selected synthetic sales week {week_label}. In-store sales RM {total / 1_000_000:.2f}M. {comparison}.",
            "call_ids": [metric.call_id]}


def present_store_findings(investigations: dict) -> None:
    st.subheader("Stores to focus on")
    peer_scan = investigations.get("peer_scan") or {}
    if peer_scan.get("fixture"):
        st.caption("The labelled fixture findings are in the detailed overview.")
        return
    flagged = [row["store_id"] for row in (peer_scan.get("details") or {}).get("stores", [])
               if row.get("flagged")]
    if not flagged:
        text = "No stores were flagged in the recorded peer scan." if peer_scan else "No matching peer scan is available."
        st.caption(text)
        return
    if not investigations.get("rehearsal"):
        st.caption("Latest saved investigations for this dataset")
    items = []
    for store_id in flagged:
        review = investigations["stores"].get(store_id)
        name = f"Store {store_id.removeprefix('S')}"
        finding = review["title"].removeprefix("Likely cause: ").capitalize() if review else "Awaiting review"
        action = review["next_step"] if review else "Investigate the sales gap before deciding on a change."
        items.append(
            f'<li><strong>{escape(name)}</strong><span>{escape(finding)}</span><p>{escape(action)}</p></li>'
        )
    st.html(f'<ul class="finding-list">{"".join(items)}</ul>')


def present_key_events() -> None:
    current_window = local_event_window(datetime.now(ZoneInfo("Asia/Kuala_Lumpur")).date())[1][1]
    snapshot = json.loads(Path(__file__).with_name("public_outlook_snapshot.json").read_text(encoding="utf-8"))
    st.subheader("Key events and competitor news")
    if snapshot["reference_week"] != current_window.isoformat():
        st.caption("Ask the AI analyst for the latest Klang Valley events and retail news.")
        return
    items = []
    for item in snapshot["items"]:
        if public_url(item["source"]):
            items.append(
                f'<li><strong>{escape(item["section"])}</strong><p>{escape(item["text"])} '
                f'<a href="{escape(item["source"], quote=True)}" target="_blank" rel="noopener noreferrer">Source</a></p></li>'
            )
    st.html(f'<ul class="market-list">{"".join(items)}</ul>')
    st.caption(f"Public sources checked {snapshot['checked_on']} · Kuala Lumpur time")
