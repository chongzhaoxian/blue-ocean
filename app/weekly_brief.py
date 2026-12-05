"""Weekly sales evidence and a sourced briefing for the regional manager."""

from datetime import date, datetime, timedelta, timezone
from html import escape
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zoneinfo import ZoneInfo

from openai import OpenAIError
import streamlit as st

from agent_team.run_log import RunLogWriter, call_logged_tool
from app.analyst_chat import CHAT_MODEL, CHAT_TIER, external_answer, make_client, review_facts, web_source_html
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


def generate_performance_summary(client, sources: list) -> str:
    evidence = "\n".join(fact["text"] for fact in sources)
    response = client.responses.create(
        model=CHAT_MODEL, service_tier=CHAT_TIER, reasoning={"effort": "low"}, store=False,
        max_output_tokens=350,
        instructions=(
            "Write a short retail manager briefing using only the supplied verified facts. "
            "Describe the direction of sales, then the most actionable next step and what remains inconclusive. "
            "In-store performance and the peer scan measure different periods. The scan flags stores; only a completed independent review identifies a supported cause. Attribute causes to the review. "
            "Use no digits except store names written as Store NN; exact figures are shown separately. "
            "Return plain text in no more than three sentences."
        ),
        input=evidence,
    )
    answer = response.output_text.strip()
    without_names = re.sub(r"\bStore [0-9]{2}\b", "", answer)
    if (not answer or re.search(r"\d", without_names)
            or set(re.findall(r"\bStore [0-9]{2}\b", answer)) - set(re.findall(r"\bStore [0-9]{2}\b", evidence))):
        raise ValueError("No verified weekly summary was returned.")
    return answer


def present_weekly_brief(sales: dict, monday: str, investigations: dict) -> None:
    state = st.session_state
    if "weekly_brief_logs" not in state:
        state.weekly_brief_logs = TemporaryDirectory(prefix="blue-ocean-weekly-evidence-")
    metric_key = (sales["source"], monday)
    snapshots = state.setdefault("weekly_brief_facts", {})
    with st.expander("Weekly AI brief", expanded=True):
        if metric_key not in snapshots:
            snapshots[metric_key] = logged_weekly_sales(sales, monday, Path(state.weekly_brief_logs.name))
        metric = snapshots[metric_key]
        total = metric.details["sales_rm"]
        change = metric.estimate
        comparison = (f"{change:+.1%} vs. the same week last year" if change is not None else "Year-over-year comparison unavailable")
        st.caption(f"SYNTHETIC · {metric.inputs['week']} · RM {total / 1_000_000:.2f}M in-store sales · {comparison}")
        peer_rows = (investigations.get("peer_scan") or {}).get("details", {}).get("stores", [])
        flagged = {row["store_id"] for row in peer_rows if row.get("flagged")}
        review_stores = [row for row in sales["stores"] if row["id"] in flagged]
        facts = review_facts(investigations, review_stores, "region")
        facts["weekly_sales"] = {"text": f"Selected synthetic sales week {metric.inputs['week']}. "
            f"Total in-store sales RM {total / 1_000_000:.2f}M. {comparison}. "
            "The peer scan is a longer observation window and its flags do not change with the week selector.",
            "call_ids": [metric.call_id]}
        summaries = state.setdefault("weekly_ai_summaries", {})
        if st.button("Generate performance summary"):
            try:
                with st.spinner("Summarising performance and priorities…"):
                    sources = [facts["weekly_sales"]] + [
                        fact for fact in facts.values()
                        if ": Likely cause:" in fact["text"] or ": Cause inconclusive." in fact["text"]
                    ]
                    summaries[metric_key] = (generate_performance_summary(make_client(), sources), sources)
            except (OSError, ValueError, OpenAIError):
                st.error("A sourced summary was unavailable. Try again.")
        if metric_key in summaries:
            answer, sources = summaries[metric_key]
            st.html(f'<p style="white-space:pre-wrap">{escape(answer)}</p>')
            with st.expander("Summary evidence"):
                for fact in sources:
                    st.html(f"<p>{escape(fact['text'])}</p>")
                    if fact["call_ids"]:
                        st.caption(f"Logged calls · {', '.join(fact['call_ids'])}")

        else:
            for store_id, review in sorted(investigations["stores"].items()):
                if not review["fixture"]:
                    store_label = f"Store {store_id.removeprefix('S')}"
                    line = f"{store_label} · {review['title']}. {review['next_step']}"
                    st.html(f'<p style="margin:0;overflow-wrap:anywhere">{escape(line)}</p>')

    today = datetime.now(ZoneInfo("Asia/Kuala_Lumpur")).date()
    windows = local_event_window(today)
    current_window = windows[1][1]
    with st.expander("Klang Valley events and competitor news"):
        st.caption("Public market context · based on the current Kuala Lumpur calendar.")
        for label, start, end in windows:
            st.text(f"{label} · {start:%d %b}–{end:%d %b %Y}")
        outlook = state.setdefault("regional_web_brief", {})
        if st.button("Find local events and competitor news"):
            period_text = "; ".join(f"{label} {start.isoformat()} to {end.isoformat()}" for label, start, end in windows)
            question = (
                f"Klang Valley public brief as of {today.isoformat()}. Use these exact Monday–Sunday windows: "
                f"{period_text}. Put one major event in each window under Last week, This week and Next week. "
                "Prioritise significant concerts, sporting events, conventions and festivals that could change footfall; "
                "public holidays alone do not count. Verify each event date and venue against the organiser or venue. "
                "Add a separate brief Competitor news section for major public retail openings or promotions in the area, "
                "dated or clearly marked as upcoming. Describe real retailer moves without naming retailers. "
                "Skip anything you cannot verify and say when a section has no confirmed item. "
                "Clearly separate potential implications for local footfall from the synthetic store data. "
                "Use a separate short line for each window and cite every item."
            )
            try:
                with st.spinner("Checking organisers, venues, and retail announcements…"):
                    outlook[current_window] = external_answer(make_client(), question, [])
            except (OSError, ValueError, OpenAIError):
                st.error("A sourced local brief was unavailable. Try again.")
        if current_window in outlook:
            answer, sources = outlook[current_window]
            st.html(f'<p style="white-space:pre-wrap">{web_source_html(answer, sources)}</p>')
        else:
            snapshot_path = Path(__file__).with_name("public_outlook_snapshot.json")
            snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
            if snapshot["reference_week"] == current_window.isoformat():
                st.caption(f"Source-checked snapshot · {snapshot['checked_on']}")
                for item in snapshot["items"]:
                    st.markdown(f"**{item['section']}** · {item['text']} [Source]({item['source']})")
