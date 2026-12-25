"""Prompt optimization with regression detection and rollback for VakilMitra."""

from typing import Dict, List
from core.llm_provider import GeminiProvider


class PromptOptimizer:
    """Compares static, manual, and auto-optimized prompts with rollback on regression."""

    STATIC_PROMPT = "Answer the legal question using the provided context."
    MANUAL_PROMPT = (
        "You are VakilMitra, a legal assistant. Answer ONLY from authorized context. "
        "Distinguish Confirmed Facts from Party Claims and explicitly list Missing Information."
    )

    def __init__(self, llm: GeminiProvider) -> None:
        self.llm = llm

    def propose_optimized_prompt(self, failure_note: str) -> str:
        prompt = (
            f"Improve this system instruction to fix the following failure without harming general cases:\n"
            f"Current instruction: {self.MANUAL_PROMPT}\n"
            f"Observed failure: {failure_note}\n"
            f"Return ONLY the revised 2-3 sentence system instruction."
        )
        return self.llm.generate(prompt).strip()

    @staticmethod
    def should_retain(baseline_score: float, candidate_score: float) -> bool:
        """Retain only if candidate_score >= baseline_score (no regression)."""
        return candidate_score >= baseline_score
