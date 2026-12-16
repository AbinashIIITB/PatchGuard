"""Unified OpenAI / vLLM / Anthropic chat completion client with latency and cost tracking."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass

import httpx


@dataclass(frozen=True)
class LLMResponse:
    """Normalized LLM completion response with token usage, latency, and cost."""

    text: str
    latency_ms: float
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float


class LLMClient:
    """Lightweight HTTP client supporting OpenAI, OpenAI-compatible vLLM, and Anthropic."""

    def __init__(
        self,
        *,
        provider: str = "openai",
        model: str = "gpt-4o",
        base_url: str | None = None,
        api_key: str | None = None,
        timeout_seconds: float = 90.0,
        input_cost_per_1m: float | None = None,
        output_cost_per_1m: float | None = None,
        gpu_hourly_usd: float | None = None,
    ) -> None:
        self.provider = provider.lower()
        self.model = model
        self.base_url = base_url
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.input_cost_per_1m = input_cost_per_1m
        self.output_cost_per_1m = output_cost_per_1m
        self.gpu_hourly_usd = gpu_hourly_usd

    def _estimate_cost(self, prompt_tokens: int, completion_tokens: int, latency_ms: float) -> float:
        if self.input_cost_per_1m is not None or self.output_cost_per_1m is not None:
            in_cost = (prompt_tokens / 1_000_000.0) * (self.input_cost_per_1m or 0.0)
            out_cost = (completion_tokens / 1_000_000.0) * (self.output_cost_per_1m or 0.0)
            return round(in_cost + out_cost, 8)
        if self.gpu_hourly_usd is not None:
            return round((latency_ms / 3_600_000.0) * self.gpu_hourly_usd, 8)
        return 0.0

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.0,
        max_tokens: int = 1600,
    ) -> LLMResponse:
        start = time.perf_counter()
        if self.provider == "anthropic":
            key = self.api_key or os.getenv("ANTHROPIC_API_KEY", "")
            if not key:
                raise RuntimeError("ANTHROPIC_API_KEY is not set")
            url = (self.base_url or "https://api.anthropic.com").rstrip("/")
            sys_prompt = "\n".join(m["content"] for m in messages if m["role"] == "system")
            conv = [m for m in messages if m["role"] != "system"]
            resp = httpx.post(
                f"{url}/v1/messages",
                headers={
                    "x-api-key": key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": self.model,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                    "system": sys_prompt,
                    "messages": conv,
                },
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
            data = resp.json()
            latency_ms = (time.perf_counter() - start) * 1000.0
            text = "".join(b.get("text", "") for b in data.get("content", []))
            usage = data.get("usage", {})
            pt = int(usage.get("input_tokens", 0))
            ct = int(usage.get("output_tokens", 0))
            return LLMResponse(
                text=text,
                latency_ms=round(latency_ms, 2),
                prompt_tokens=pt,
                completion_tokens=ct,
                estimated_cost_usd=self._estimate_cost(pt, ct, latency_ms),
            )

        base = (
            self.base_url
            or os.getenv("OPENAI_BASE_URL")
            or "https://api.openai.com/v1"
        ).rstrip("/")
        key = self.api_key or os.getenv("OPENAI_API_KEY", "")
        if not key and "openai.com" in base:
            raise RuntimeError("OPENAI_API_KEY is not set")
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        elif self.provider == "openai_compat":
            headers["Authorization"] = "Bearer EMPTY"

        resp = httpx.post(
            f"{base}/chat/completions",
            headers=headers,
            json={
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=self.timeout_seconds,
        )
        resp.raise_for_status()
        data = resp.json()
        latency_ms = (time.perf_counter() - start) * 1000.0
        text = data["choices"][0]["message"]["content"] or ""
        usage = data.get("usage") or {}
        pt = int(usage.get("prompt_tokens", 0))
        ct = int(usage.get("completion_tokens", 0))
        return LLMResponse(
            text=text,
            latency_ms=round(latency_ms, 2),
            prompt_tokens=pt,
            completion_tokens=ct,
            estimated_cost_usd=self._estimate_cost(pt, ct, latency_ms),
        )
