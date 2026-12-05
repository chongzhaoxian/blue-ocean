import asyncio
import json

import pytest
from agents import Model, ModelResponse, Usage
from agents.exceptions import ModelBehaviorError
from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)

from agent_team.analysts import run_analyst
from agent_team.run_log import RunLogWriter
from replay.reader import read_run
from schemas import Finding


WINDOW = {"start": "2026-W16", "end": "2026-W22"}
CASES = [
    ("online", "channel_split", {}, "Online growth offset part of the store decline.",
     {"online_growth": 0.16, "combined_gap": -0.02}),
    ("stock", "stock_history", {"categories": ["Pantry"]}, "Pantry showed stock gaps.",
     {"categories": ["Pantry"]}),
    ("competition", "nearby_competitors",
     {"competitor_id": "rival-a", "event_week": "2026-W28"},
     "A nearby rival opened during the investigation.",
     {"competitors": [{"competitor_id": "rival-a", "event_week": "2026-W28"}]}),
]
ALLOWLISTS = {
    "online": {"compare_with_peers", "channel_split", "search_reviews"},
    "stock": {"compare_with_peers", "stock_history", "search_reviews"},
    "competition": {"compare_with_peers", "nearby_competitors", "before_after", "search_reviews"},
}


def header(run_id="mini"):
    return {
        "type": "run", "run_id": run_id, "store_id": "S05",
        "world": 1, "mode": "replay", "started_at": "2026-12-05T00:00:00Z",
    }


class ScriptedModel(Model):
    """Exercise the actual SDK dispatch and output parsing without a network."""

    def __init__(self, cause, tool_name, subject, claim, overrides=None):
        self.cause = cause
        self.tool_name = tool_name
        self.subject = subject
        self.claim = claim
        self.overrides = overrides or {}

    async def get_response(self, *args, **kwargs):
        input_items = kwargs["input"]
        assert {tool.name for tool in kwargs["tools"]} == ALLOWLISTS[self.cause]
        outputs = [
            item for item in input_items
            if isinstance(item, dict) and item.get("type") == "function_call_output"
        ]
        if not outputs:
            output = ResponseFunctionToolCall(
                type="function_call", call_id="sdk-call", name=self.tool_name,
                arguments=json.dumps({"window": WINDOW, "aligned": True}
                                     if self.tool_name == "compare_with_peers" else {}),
            )
        else:
            evidence = json.loads(outputs[-1]["output"])
            finding = {
                "finding_id": self.cause + "-finding", "run_id": "mini", "store_id": "S05",
                "cause": self.cause, "subject": self.subject, "claim": self.claim,
                "effect": evidence["estimate"], "low": evidence["low"], "high": evidence["high"],
                "window": WINDOW, "evidence_for": [self.claim], "evidence_against": [],
                "call_ids": [evidence["call_id"]], **self.overrides,
            }
            output = ResponseOutputMessage(
                id="message", role="assistant", status="completed", type="message",
                content=[ResponseOutputText(type="output_text", text=json.dumps(finding),
                                            annotations=[])],
            )
        return ModelResponse(output=[output], usage=Usage(), response_id=None)

    async def stream_response(self, *args, **kwargs):
        raise NotImplementedError


def fixture_tools():
    details = {tool: values for _, tool, _, _, values in CASES}

    def make_stub(name):
        def stub(*, call_id, store, **kwargs):
            assert store == "S05"
            return {
                "call_id": call_id, "tool": name, "inputs": {"store": store, **kwargs},
                "estimate": None, "low": None, "high": None, "n": 0, "window": None,
                "details": details.get(name, {}),
            }
        return stub

    return {name: make_stub(name) for names in ALLOWLISTS.values() for name in names}


def test_all_analysts_run_through_sdk_on_s05(tmp_path):
    with RunLogWriter(header(), runs_dir=tmp_path) as writer:
        for cause, tool, subject, claim, _ in CASES:
            model = ScriptedModel(cause, tool, subject, claim)
            finding = asyncio.run(run_analyst(cause, writer, "S05", fixture_tools(), model=model))
            assert isinstance(finding, Finding)
            assert finding.subject.model_dump() == subject

    records = [line.root for line in read_run(writer.path)]
    assert [line.type for line in records] == ["run", *("tool_call", "finding") * 3]
    for tool_call, finding in zip(records[1::2], records[2::2]):
        assert finding.call_ids == [tool_call.call_id]
        assert finding.run_id == tool_call.run_id == "mini"


@pytest.mark.parametrize("overrides", [
    {"call_ids": ["missing"]}, {"call_ids": []}, {"call_ids": ["foreign"]},
    {"store_id": "wrong"}, {"run_id": "other"}, {"cause": "stock",
                                              "subject": {"categories": ["Pantry"]}},
])
def test_invalid_finding_is_not_appended(tmp_path, overrides):
    with RunLogWriter(header("other"), runs_dir=tmp_path) as other:
        other.append({
            **fixture_tools()["channel_split"](call_id="foreign", store="S05"),
            "type": "tool_call", "run_id": "other", "agent": "online", "at": "now",
        })
    with RunLogWriter(header(), runs_dir=tmp_path) as writer:
        model = ScriptedModel("online", "channel_split", {}, "Online growth rose.", overrides)
        with pytest.raises(ValueError):
            asyncio.run(run_analyst("online", writer, "S05", fixture_tools(), model=model))
    assert [line.root.type for line in read_run(writer.path)] == ["run", "tool_call"]


@pytest.mark.parametrize("tool", ["stock_history", "read_file"])
def test_unregistered_tools_cannot_execute(tmp_path, tool):
    tools = fixture_tools()

    def must_not_run(**kwargs):
        pytest.fail("unauthorized tool executed")

    tools[tool] = must_not_run
    with RunLogWriter(header(), runs_dir=tmp_path) as writer:
        model = ScriptedModel("online", tool, {}, "No evidence.")
        with pytest.raises(ModelBehaviorError):
            asyncio.run(run_analyst("online", writer, "S05", tools, model=model))
    assert len(read_run(writer.path)) == 1


def test_model_can_choose_peer_window(tmp_path):
    tools = fixture_tools()
    seen = []

    def compare(**kwargs):
        seen.append(kwargs)
        return fixture_tools()["compare_with_peers"](**kwargs)

    tools["compare_with_peers"] = compare
    with RunLogWriter(header(), runs_dir=tmp_path) as writer:
        model = ScriptedModel("online", "compare_with_peers", {}, "Sales diverged from peers.")
        finding = asyncio.run(run_analyst("online", writer, "S05", tools, model=model))
    assert seen == [{
        "call_id": finding.call_ids[0], "store": "S05", "window": WINDOW, "aligned": True,
    }]


def check_analysts_on_duckdb_fixture(fixture, tmp_path):
    """Smoke-test B2 with read-only fixture adapters, not production statistics."""


    import duckdb


    tools = fixture_tools()
    with duckdb.connect(str(fixture), read_only=True) as db:
        def envelope(tool, call_id, store, rows, details):
            return {
                "call_id": call_id, "tool": tool, "inputs": {"store": store},
                "estimate": None, "low": None, "high": None, "n": len(rows),
                "window": None, "details": details,
            }

        def channel_split(*, call_id, store):
            rows = db.execute("""
                SELECT isoyear(week_start), sum(value_rm)
                FROM syn_online
                WHERE starts_with(cell_id, ? || '-')
                  AND week(week_start) <= (SELECT min(last_week) FROM (
                      SELECT max(week(week_start)) AS last_week
                      FROM syn_online GROUP BY isoyear(week_start)
                  ))
                GROUP BY 1 ORDER BY 1
            """, [store]).fetchall()
            return envelope("channel_split", call_id, store, rows, {
                "annual_online_sales": [
                    {"year": year, "value_rm": value} for year, value in rows
                ],
            })

        def stock_history(*, call_id, store):
            rows = db.execute("""
                SELECT category, min(out_of_stock_days), max(out_of_stock_days)
                FROM syn_stock WHERE store_id = ? GROUP BY 1 ORDER BY 1
            """, [store]).fetchall()
            return envelope("stock_history", call_id, store, rows, {
                "categories": [
                    {"name": name, "minimum": low, "maximum": high} for name, low, high in rows
                ],
            })

        def nearby_competitors(*, call_id, store):
            # The fixture contains one rival. This stub reads it without applying
            # Role D's production radius and distance rules.
            rows = db.execute("""
                SELECT competitor_id, open_week FROM syn_competitors ORDER BY competitor_id
            """).fetchall()
            return envelope("nearby_competitors", call_id, store, rows, {
                "competitors": [
                    {"competitor_id": rival, "event_week": week} for rival, week in rows
                ],
            })

        tools.update(channel_split=channel_split, stock_history=stock_history,
                     nearby_competitors=nearby_competitors)
        with RunLogWriter(header(), runs_dir=tmp_path) as writer:
            for cause, tool, subject, claim in [
                ("online", "channel_split", {}, "Fixture online sales did not grow."),
                ("stock", "stock_history", {"categories": ["A", "B"]},
                 "The recorded stock shortage rate did not vary by category."),
                ("competition", "nearby_competitors",
                 {"competitor_id": "C01", "event_week": "2026-W28"},
                 "The fixture records a rival opening."),
            ]:
                model = ScriptedModel(cause, tool, subject, claim)
                finding = asyncio.run(run_analyst(cause, writer, "S05", tools, model=model))
                assert finding.subject.model_dump() == subject

    records = [line.root for line in read_run(writer.path)]
    assert [line.type for line in records] == ["run", *("tool_call", "finding") * 3]
    online, stock, rival = records[1::2]
    annual = online.details["annual_online_sales"]
    assert len(annual) == 2 and annual[0]["value_rm"] == annual[1]["value_rm"]
    assert {item["name"] for item in stock.details["categories"]} == {"A", "B"}
    assert rival.details["competitors"] == [{"competitor_id": "C01", "event_week": "2026-W28"}]
    for evidence, finding in zip(records[1::2], records[2::2]):
        assert finding.call_ids == [evidence.call_id]

def test_all_analysts_use_shared_duckdb_fixture(tmp_path):
    from pathlib import Path

    fixture = Path(__file__).resolve().parents[2] / "fixtures/world_fixture.duckdb"
    check_analysts_on_duckdb_fixture(fixture, tmp_path)


def test_default_analyst_uses_sol_fast(tmp_path, monkeypatch):
    async def check_request(agent, *_args, **_kwargs):
        assert agent.model == "gpt-6.2-sol"
        assert agent.model_settings.extra_args["service_tier"] == "priority"
        raise RuntimeError("request captured")

    monkeypatch.setattr("agent_team.analysts.Runner.run", check_request)
    tools = dict.fromkeys(ALLOWLISTS["online"], lambda **kwargs: {})
    with RunLogWriter(header(), runs_dir=tmp_path) as writer:
        with pytest.raises(RuntimeError, match="request captured"):
            asyncio.run(run_analyst("online", writer, "S05", tools))
