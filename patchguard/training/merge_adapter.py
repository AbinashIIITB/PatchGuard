"""Merge trained LoRA adapter weights into the base model for vLLM serving."""

from __future__ import annotations

import argparse
from pathlib import Path

from patchguard.training.train_qlora import load_qlora_config


def merge_lora_adapter(
    *,
    base_model: str,
    adapter_dir: Path,
    merged_dir: Path,
) -> None:
    """Load base model in bfloat16, merge PEFT LoRA weights, and save to `merged_dir`."""
    try:
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError(
            "Merging adapters requires `[train]` dependencies: pip install -e '.[train]'"
        ) from exc

    if not adapter_dir.exists():
        raise FileNotFoundError(f"Adapter directory not found: {adapter_dir}")

    tokenizer = AutoTokenizer.from_pretrained(base_model, trust_remote_code=True)
    base = AutoModelForCausalLM.from_pretrained(
        base_model,
        torch_dtype=torch.bfloat16,
        device_map="auto",
        trust_remote_code=True,
    )
    peft_model = PeftModel.from_pretrained(base, str(adapter_dir))
    merged = peft_model.merge_and_unload()

    merged_dir.mkdir(parents=True, exist_ok=True)
    merged.save_pretrained(str(merged_dir), safe_serialization=True)
    tokenizer.save_pretrained(str(merged_dir))
    print(f"Merged model saved to {merged_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge QLoRA adapter into base weights")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--adapter-dir", type=Path, default=None)
    parser.add_argument("--merged-dir", type=Path, default=None)
    args = parser.parse_args()

    cfg = load_qlora_config(args.config)
    merge_lora_adapter(
        base_model=cfg.base_model,
        adapter_dir=args.adapter_dir or cfg.output_dir,
        merged_dir=args.merged_dir or cfg.merged_dir,
    )


if __name__ == "__main__":
    main()
