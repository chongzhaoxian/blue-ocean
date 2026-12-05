"""Typed dictionary for the envelope fields documented in the freeze brief."""

from typing import Any, TypedDict


class Window(TypedDict):
    start: str
    end: str


class ToolEnvelope(TypedDict):
    call_id: str
    tool: str
    inputs: dict[str, Any]
    estimate: float | None
    low: float | None
    high: float | None
    n: int
    window: Window | None
    details: dict[str, Any]
