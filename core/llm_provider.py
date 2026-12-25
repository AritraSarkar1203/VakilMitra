"""Isolated LLM provider interface for VAIDH."""

import time
from dataclasses import dataclass, field
from typing import Optional
from google import genai
from google.genai import types

import config


@dataclass
class LLMUsage:
    model_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    elapsed_seconds: float = 0.0
    model: str = config.GEMINI_MODEL

    def add(self, inp: int, out: int, elapsed: float) -> None:
        self.model_calls += 1
        self.input_tokens += inp
        self.output_tokens += out
        self.elapsed_seconds += elapsed


class GeminiProvider:
    """Wrapper around google-genai with usage tracking."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.2,
    ) -> None:
        self.api_key = api_key or config.GEMINI_API_KEY
        if not self.api_key:
            raise ValueError(
                "GEMINI_API_KEY is not set. Please add it to .env or pass it explicitly."
            )
        self.model = model or config.GEMINI_MODEL
        self.temperature = temperature
        self.client = genai.Client(api_key=self.api_key)
        self.usage = LLMUsage(model=self.model)

    def generate(self, prompt: str, system_instruction: Optional[str] = None) -> str:
        """Generate a text response and record token/latency usage."""
        t0 = time.perf_counter()
        cfg = types.GenerateContentConfig(temperature=self.temperature)
        if system_instruction:
            cfg.system_instruction = system_instruction

        response = None
        for attempt in range(3):
            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=cfg,
                )
                break
            except Exception as exc:
                msg = str(exc)
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                    if attempt < 2:
                        time.sleep(55)
                        continue
                elif "503" in msg or "UNAVAILABLE" in msg:
                    if attempt < 2:
                        time.sleep(10)
                        continue
                raise
        elapsed = time.perf_counter() - t0

        inp_tokens = 0
        out_tokens = 0
        if response.usage_metadata:
            inp_tokens = response.usage_metadata.prompt_token_count or 0
            out_tokens = response.usage_metadata.candidates_token_count or 0

        self.usage.add(inp_tokens, out_tokens, elapsed)
        return response.text or ""
