"""Shared OpenAI model and service tier for model-powered product features."""

from agents import ModelSettings
from openai.types.shared import Reasoning


SOL_MODEL = "gpt-6.2-sol"
SOL_FAST_TIER = "priority"


def sol_fast_settings() -> ModelSettings:
    return ModelSettings(reasoning=Reasoning(effort="low"),
                         extra_args={"service_tier": SOL_FAST_TIER})
