"""
MaskBridge - mock LLM client

The MVP uses a mock client so the anonymize → LLM → remap workflow can be tested
without an external API key or cloud transmission.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class LLMResult:
    """Result object returned by an LLM provider."""

    provider: str
    model: str
    output_text: str
    mode: str


def run_mock_llm(prompt: str, masked_text: str) -> LLMResult:
    """Return a deterministic mock response for local workflow testing."""
    output = "【Mock LLM要約】\n" + masked_text
    return LLMResult(provider="mock", model="mock-local", output_text=output, mode="mock")
