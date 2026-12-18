#!/usr/bin/env bash
set -euo pipefail

patchguard rft \
  --config configs/rejection_sampling.yaml \
  --judge-config configs/judge.yaml
