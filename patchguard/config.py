"""Configuration loading and path resolution for PatchGuard."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent


class SandboxConfig(BaseModel):
    """Docker sandbox execution settings."""

    image: str = Field(
        default_factory=lambda: os.getenv("PATCHGUARD_SANDBOX_IMAGE", "patchguard-sandbox:latest")
    )
    timeout_seconds: int = Field(
        default_factory=lambda: int(os.getenv("PATCHGUARD_TIMEOUT_SECONDS", "30"))
    )
    mem_limit: str = "512m"
    nano_cpus: int = 1_000_000_000
    pids_limit: int = 128
    network_mode: str = "none"


class JudgeConfig(BaseModel):
    """LLM-as-a-Judge rubric scoring configuration."""

    model: str = Field(default_factory=lambda: os.getenv("JUDGE_MODEL", "gpt-4o-mini"))
    provider: str = "openai"
    temperature: float = 0.0
    max_tokens: int = 800
    min_rubric_score: float = 4.0
    timeout_seconds: int = 45
    base_url: str | None = None


class RFTConfig(BaseModel):
    """Rejection-sampled dataset factory configuration."""

    split: str = "train"
    teacher_model: str = Field(default_factory=lambda: os.getenv("TEACHER_MODEL", "gpt-4o"))
    teacher_provider: str = "openai"
    candidates_per_task: int = 8
    max_repair_turns: int = 3
    temperature: float = 0.7
    min_rubric_score: float = 4.0
    output_jsonl: Path = ROOT_DIR / "data/rft/verified_patches.jsonl"
    trajectories_jsonl: Path = ROOT_DIR / "data/rft/all_trajectories.jsonl"
    concurrency: int = 4
    base_url: str | None = None


class BenchmarkModelConfig(BaseModel):
    """Single model endpoint entry for the 3-way held-out benchmark."""

    name: str
    provider: str
    model_id: str
    base_url: str | None = None
    gpu_hourly_usd: float | None = None
    input_cost_per_1m: float | None = None
    output_cost_per_1m: float | None = None


class BenchmarkConfig(BaseModel):
    """Held-out evaluation benchmark suite settings."""

    split: str = "eval"
    output_markdown: Path = ROOT_DIR / "data/benchmarks/results.md"
    output_json: Path = ROOT_DIR / "data/benchmarks/results.json"
    max_repair_turns: int = 1
    temperature: float = 0.0
    models: list[BenchmarkModelConfig] = Field(default_factory=list)


def load_yaml(path: Path) -> dict[str, Any]:
    """Load a YAML configuration file safely."""
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise TypeError(f"Expected mapping in YAML config: {path}")
    return data


def load_judge_config(path: Path | None = None) -> JudgeConfig:
    """Load JudgeConfig from YAML if present, falling back to defaults."""
    cfg_path = path or (ROOT_DIR / "configs/judge.yaml")
    if cfg_path.exists():
        return JudgeConfig(**load_yaml(cfg_path))
    return JudgeConfig()


def load_rft_config(path: Path | None = None) -> RFTConfig:
    """Load RFTConfig from YAML if present, falling back to defaults."""
    cfg_path = path or (ROOT_DIR / "configs/rejection_sampling.yaml")
    if cfg_path.exists():
        raw = load_yaml(cfg_path)
        for key in ("output_jsonl", "trajectories_jsonl"):
            if key in raw and not Path(raw[key]).is_absolute():
                raw[key] = ROOT_DIR / raw[key]
        return RFTConfig(**raw)
    return RFTConfig()


def load_benchmark_config(path: Path | None = None) -> BenchmarkConfig:
    """Load BenchmarkConfig from YAML if present."""
    cfg_path = path or (ROOT_DIR / "configs/benchmark.yaml")
    if cfg_path.exists():
        raw = load_yaml(cfg_path)
        for key in ("output_markdown", "output_json"):
            if key in raw and not Path(raw[key]).is_absolute():
                raw[key] = ROOT_DIR / raw[key]
        return BenchmarkConfig(**raw)
    return BenchmarkConfig()
