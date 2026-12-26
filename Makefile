.PHONY: sandbox validate-tasks test lint rft train-dry benchmark

sandbox:
	./scripts/build_sandbox_image.sh

validate-tasks:
	python3 scripts/validate_all_tasks.py --write-manifest

test:
	pytest tests/

lint:
	ruff check patchguard tests scripts

rft:
	patchguard rft --config configs/rejection_sampling.yaml

train-dry:
	patchguard train --config configs/qlora_qwen25_7b.yaml --dry-run

benchmark:
	patchguard benchmark --config configs/benchmark.yaml
