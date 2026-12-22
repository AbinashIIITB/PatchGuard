"""4-bit QLoRA fine-tuning pipeline using PyTorch, PEFT, bitsandbytes, and TRL SFTTrainer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pydantic import BaseModel, Field

from patchguard.config import ROOT_DIR, load_yaml


class QLoRATrainConfig(BaseModel):
    """Configuration for 4-bit QLoRA SFT post-training."""

    base_model: str = "Qwen/Qwen2.5-Coder-7B-Instruct"
    dataset_path: Path = ROOT_DIR / "data/rft/verified_patches.jsonl"
    output_dir: Path = ROOT_DIR / "checkpoints/patchguard-qwen25-coder-7b-qlora"
    merged_dir: Path = ROOT_DIR / "merged_model/patchguard-qwen25-coder-7b"
    load_in_4bit: bool = True
    bnb_4bit_quant_type: str = "nf4"
    bnb_4bit_compute_dtype: str = "bfloat16"
    bnb_4bit_use_double_quant: bool = True
    lora_r: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    target_modules: list[str] = Field(
        default_factory=lambda: [
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
        ]
    )
    num_train_epochs: int = 3
    per_device_train_batch_size: int = 2
    gradient_accumulation_steps: int = 8
    learning_rate: float = 2e-4
    lr_scheduler_type: str = "cosine"
    warmup_ratio: float = 0.05
    max_seq_length: int = 4096
    logging_steps: int = 5
    save_steps: int = 50
    bf16: bool = True
    gradient_checkpointing: bool = True
    seed: int = 42


def load_qlora_config(path: Path | None = None) -> QLoRATrainConfig:
    """Load QLoRATrainConfig from YAML file."""
    cfg_path = path or (ROOT_DIR / "configs/qlora_qwen25_7b.yaml")
    if not cfg_path.exists():
        return QLoRATrainConfig()
    raw = load_yaml(cfg_path)
    for key in ("dataset_path", "output_dir", "merged_dir"):
        if key in raw and not Path(raw[key]).is_absolute():
            raw[key] = ROOT_DIR / raw[key]
    return QLoRATrainConfig(**raw)


def validate_sft_jsonl(dataset_path: Path) -> int:
    """Verify the RFT JSONL file exists and every row contains valid ChatML `messages`."""
    if not dataset_path.exists():
        raise FileNotFoundError(f"Training dataset not found: {dataset_path}")
    count = 0
    with dataset_path.open("r", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            msgs = row.get("messages")
            if not isinstance(msgs, list) or len(msgs) < 2:
                raise ValueError(f"Row {line_no} in {dataset_path} missing valid 'messages'")
            count += 1
    if count == 0:
        raise ValueError(f"Dataset {dataset_path} contains zero examples")
    return count


def run_qlora_training(cfg: QLoRATrainConfig, *, dry_run: bool = False) -> None:
    """Run 4-bit QLoRA SFTTrainer (or validate dataset & config in dry-run mode)."""
    num_examples = validate_sft_jsonl(cfg.dataset_path)
    if dry_run:
        print(f"[dry-run] Validated {num_examples} SFT examples at {cfg.dataset_path}")
        print(f"[dry-run] Model: {cfg.base_model} | LoRA r={cfg.lora_r}, alpha={cfg.lora_alpha}")
        return

    try:
        import torch
        from datasets import load_dataset
        from peft import LoraConfig, prepare_model_for_kbit_training
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
        from trl import SFTConfig, SFTTrainer
    except ImportError as exc:
        raise RuntimeError(
            "QLoRA training requires optional `[train]` dependencies on a CUDA GPU host: "
            "pip install -e '.[train]'"
        ) from exc

    compute_dtype = torch.bfloat16 if cfg.bnb_4bit_compute_dtype == "bfloat16" else torch.float16
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=cfg.load_in_4bit,
        bnb_4bit_quant_type=cfg.bnb_4bit_quant_type,
        bnb_4bit_compute_dtype=compute_dtype,
        bnb_4bit_use_double_quant=cfg.bnb_4bit_use_double_quant,
    )

    tokenizer = AutoTokenizer.from_pretrained(cfg.base_model, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model = AutoModelForCausalLM.from_pretrained(
        cfg.base_model,
        quantization_config=bnb_config,
        device_map="auto",
        trust_remote_code=True,
    )
    model = prepare_model_for_kbit_training(model)

    lora_config = LoraConfig(
        r=cfg.lora_r,
        lora_alpha=cfg.lora_alpha,
        lora_dropout=cfg.lora_dropout,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=cfg.target_modules,
    )

    dataset = load_dataset("json", data_files=str(cfg.dataset_path), split="train")

    def format_row(example: dict) -> dict[str, str]:
        text = tokenizer.apply_chat_template(
            example["messages"],
            tokenize=False,
            add_generation_prompt=False,
        )
        return {"text": text}

    formatted_dataset = dataset.map(format_row, remove_columns=dataset.column_names)

    cfg.output_dir.mkdir(parents=True, exist_ok=True)
    sft_args = SFTConfig(
        output_dir=str(cfg.output_dir),
        num_train_epochs=cfg.num_train_epochs,
        per_device_train_batch_size=cfg.per_device_train_batch_size,
        gradient_accumulation_steps=cfg.gradient_accumulation_steps,
        learning_rate=cfg.learning_rate,
        lr_scheduler_type=cfg.lr_scheduler_type,
        warmup_ratio=cfg.warmup_ratio,
        max_seq_length=cfg.max_seq_length,
        dataset_text_field="text",
        logging_steps=cfg.logging_steps,
        save_steps=cfg.save_steps,
        bf16=cfg.bf16,
        gradient_checkpointing=cfg.gradient_checkpointing,
        seed=cfg.seed,
        report_to="none",
    )

    trainer = SFTTrainer(
        model=model,
        args=sft_args,
        train_dataset=formatted_dataset,
        peft_config=lora_config,
        processing_class=tokenizer,
    )
    trainer.train()
    trainer.save_model(str(cfg.output_dir))
    tokenizer.save_pretrained(str(cfg.output_dir))
    print(f"Saved QLoRA adapter to {cfg.output_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Train QLoRA adapter for PatchGuard")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    cfg = load_qlora_config(args.config)
    run_qlora_training(cfg, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
