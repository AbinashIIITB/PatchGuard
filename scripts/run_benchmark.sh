#!/usr/bin/env bash
set -euo pipefail

patchguard benchmark \
  --config configs/benchmark.yaml \
  --judge-config configs/judge.yaml
