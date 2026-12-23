"""Concurrent throughput, P50/P95 latency, and $/1k patch generation cost benchmark."""

from __future__ import annotations

import asyncio
import math
import time
from dataclasses import dataclass

import httpx

from patchguard.harness import load_tasks
from patchguard.rft.generator import build_initial_prompt


@dataclass(frozen=True)
class LoadTestSummary:
    """Serving throughput and latency summary from concurrent vLLM requests."""

    model: str
    total_requests: int
    concurrency: int
    wall_seconds: float
    requests_per_sec: float
    tokens_per_sec: float
    p50_latency_ms: float
    p95_latency_ms: float
    est_cost_per_1k_usd: float


def percentile(values: list[float], pct: float) -> float:
    """Compute linear-interpolated percentile (0..100) for a non-empty list."""
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = (pct / 100.0) * (len(ordered) - 1)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return round(ordered[lo], 2)
    frac = idx - lo
    return round(ordered[lo] * (1.0 - frac) + ordered[hi] * frac, 2)


async def _single_request(
    client: httpx.AsyncClient,
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
) -> tuple[float, int]:
    t0 = time.perf_counter()
    resp = await client.post(
        f"{base_url.rstrip('/')}/chat/completions",
        json={"model": model, "messages": messages, "temperature": 0.0, "max_tokens": 800},
    )
    resp.raise_for_status()
    data = resp.json()
    latency_ms = (time.perf_counter() - t0) * 1000.0
    comp_tokens = int((data.get("usage") or {}).get("completion_tokens", 0))
    return latency_ms, comp_tokens


async def run_load_test(
    *,
    base_url: str,
    model: str,
    num_requests: int = 20,
    concurrency: int = 4,
    gpu_hourly_usd: float = 0.79,
) -> LoadTestSummary:
    """Run concurrent patch requests against vLLM and compute P50/P95 latency and $/1k runs."""
    tasks = load_tasks(split="eval")
    prompts: list[list[dict[str, str]]] = []
    for i in range(num_requests):
        t = tasks[i % len(tasks)]
        assert t.task_dir is not None
        src = (t.task_dir / "app.py").read_text(encoding="utf-8")
        prompts.append(build_initial_prompt(t, src))

    sem = asyncio.Semaphore(concurrency)
    latencies: list[float] = []
    total_tokens = 0

    async with httpx.AsyncClient(timeout=120.0) as client:
        async def worker(msgs: list[dict[str, str]]) -> tuple[float, int]:
            async with sem:
                return await _single_request(client, base_url, model, msgs)

        t_start = time.perf_counter()
        results = await asyncio.gather(*(worker(m) for m in prompts))
        wall = max(time.perf_counter() - t_start, 1e-6)

    for lat, toks in results:
        latencies.append(lat)
        total_tokens += toks

    rps = num_requests / wall
    tps = total_tokens / wall
    # Cost per 1,000 requests based on GPU hourly price and sustained throughput
    cost_per_1k = (1000.0 / max(rps, 1e-6)) / 3600.0 * gpu_hourly_usd

    return LoadTestSummary(
        model=model,
        total_requests=num_requests,
        concurrency=concurrency,
        wall_seconds=round(wall, 3),
        requests_per_sec=round(rps, 2),
        tokens_per_sec=round(tps, 2),
        p50_latency_ms=percentile(latencies, 50),
        p95_latency_ms=percentile(latencies, 95),
        est_cost_per_1k_usd=round(cost_per_1k, 4),
    )
