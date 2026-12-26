"""Unit tests for QLoRA config/dataset validation, vLLM command builder, and CLI."""

import json
from pathlib import Path

from patchguard.cli import main as cli_main
from patchguard.serving.load_test import percentile
from patchguard.serving.vllm_server import build_vllm_command
from patchguard.training.train_qlora import QLoRATrainConfig, run_qlora_training, validate_sft_jsonl


def test_qlora_dataset_validation_and_dry_run(tmp_path: Path):
    ds = tmp_path / "verified.jsonl"
    row = {
        "task_id": "sqli_01_user_search_like",
        "messages": [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "fix app.py"},
            {"role": "assistant", "content": "--- a/app.py\n+++ b/app.py\n@@ -1 +1 @@\n-a\n+b\n"},
        ],
    }
    ds.write_text(json.dumps(row) + "\n", encoding="utf-8")
    assert validate_sft_jsonl(ds) == 1
    cfg = QLoRATrainConfig(dataset_path=ds)
    run_qlora_training(cfg, dry_run=True)


def test_vllm_command_and_percentile():
    cmd = build_vllm_command(
        model="merged_model/patchguard-qwen25-coder-7b",
        port=8001,
        served_model_name="patchguard-7b",
    )
    assert "--enable-prefix-caching" in cmd
    assert "8001" in cmd
    assert percentile([100.0, 200.0, 300.0, 400.0], 50) == 250.0
    assert percentile([100.0, 200.0, 300.0, 400.0], 95) == 385.0


def test_cli_eval_patch_succeeds_with_reference_patch():
    rc = cli_main(
        [
            "eval-patch",
            "--task-id",
            "idor_01_invoice_get",
            "--patch-file",
            "tasks/train/idor_01_invoice_get/reference.patch",
        ]
    )
    assert rc == 0
