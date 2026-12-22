#!/usr/bin/env bash
set -euo pipefail

# Run on an L4/A10G/A100 GPU node after `pip install -e ".[train,serve]"`
patchguard train --config configs/qlora_qwen25_7b.yaml
patchguard merge --config configs/qlora_qwen25_7b.yaml
