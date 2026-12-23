"""vLLM OpenAI-compatible server launcher for Base 7B and PatchGuard-7B."""

from __future__ import annotations

import argparse
import subprocess
import sys


def build_vllm_command(
    *,
    model: str,
    port: int = 8000,
    host: str = "0.0.0.0",
    max_model_len: int = 4096,
    gpu_memory_utilization: float = 0.90,
    served_model_name: str | None = None,
) -> list[str]:
    """Construct the vLLM OpenAI API server command with continuous batching enabled."""
    cmd = [
        sys.executable,
        "-m",
        "vllm.entrypoints.openai.api_server",
        "--model",
        model,
        "--host",
        host,
        "--port",
        str(port),
        "--max-model-len",
        str(max_model_len),
        "--gpu-memory-utilization",
        str(gpu_memory_utilization),
        "--enable-prefix-caching",
    ]
    if served_model_name:
        cmd.extend(["--served-model-name", served_model_name])
    return cmd


def launch_vllm_server(
    *,
    model: str,
    port: int = 8000,
    host: str = "0.0.0.0",
    max_model_len: int = 4096,
    gpu_memory_utilization: float = 0.90,
    served_model_name: str | None = None,
) -> int:
    """Run vLLM API server in foreground."""
    cmd = build_vllm_command(
        model=model,
        port=port,
        host=host,
        max_model_len=max_model_len,
        gpu_memory_utilization=gpu_memory_utilization,
        served_model_name=served_model_name,
    )
    print("Launching vLLM:", " ".join(cmd))
    return subprocess.call(cmd)


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch vLLM server for PatchGuard")
    parser.add_argument("--model", required=True)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--max-model-len", type=int, default=4096)
    parser.add_argument("--gpu-memory-utilization", type=float, default=0.90)
    parser.add_argument("--served-model-name", default=None)
    args = parser.parse_args()
    raise SystemExit(
        launch_vllm_server(
            model=args.model,
            port=args.port,
            host=args.host,
            max_model_len=args.max_model_len,
            gpu_memory_utilization=args.gpu_memory_utilization,
            served_model_name=args.served_model_name,
        )
    )


if __name__ == "__main__":
    main()
