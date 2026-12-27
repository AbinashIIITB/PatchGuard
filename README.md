# PatchGuard — Execution-Verified Security & Regression Patching Loop

PatchGuard is a closed-loop backend security patching evaluation, rejection-sampling, and QLoRA post-training pipeline targeting Python **FastAPI** microservices across 6 vulnerability and concurrency bug classes.

Rather than evaluating text similarity (BLEU/ROUGE) or toy algorithmic snippets, PatchGuard validates every candidate unified diff inside ephemeral **`--network=none` Docker containers** with dual verification suites and a structured Pydantic **LLM-as-a-Judge** rubric:

1. **Exploit Suite (`test_exploit.py`)** — proves the security or concurrency vulnerability is genuinely blocked after patching.
2. **Functional Regression Suite (`test_regression.py`)** — proves the patch did not cheat or break legitimate API behavior (e.g., returning HTTP `403` to every request).
3. **LLM-as-a-Judge Rubric (`JudgeVerdict`)** — scores passing diffs on **Root-Cause Fix (1–5)**, **Patch Minimality (1–5)**, and **No New Vulnerability (Pass/Fail)**.

---

## Architecture

```text
[38 Seeded FastAPI Bug Tasks: 20 Train + 18 Held-Out Eval]
                         │
                         ▼
   Stage 1: Sandboxed Docker Eval Harness (docker-py + pytest)
   ├── Run Exploit + Regression suites in --network=none, RO-root containers
   └── Score passing diffs via structured Pydantic LLM-as-a-Judge
                         │
                         ▼
   Stage 2: Rejection-Sampled Dataset Factory (RFT)
   ├── Sample k candidate patches + multi-turn pytest traceback repairs
   ├── Discard any patch failing Docker tests or rubric threshold (>= 4.0/5)
   └── Export verified ChatML JSONL (buggy_code, trace -> clean_diff)
                         │
                         ▼
   Stage 3: 4-Bit QLoRA Post-Training & vLLM Serving
   ├── Fine-tune Qwen2.5-Coder-7B-Instruct via PyTorch + PEFT + TRL SFTTrainer
   └── Merge adapter & serve with vLLM (continuous batching, P50/P95, $/1k runs)
                         │
                         ▼
   Stage 4: 3-Way Held-Out Benchmark & Failure Taxonomy
   └── Base 7B (vLLM) vs. PatchGuard-7B QLoRA (vLLM) vs. Frontier API
```

---

## Task Suite (38 Tasks: 20 Train / 18 Held-Out Eval)

| Bug Class | CWE | Train | Eval (Held-Out) | Representative Scenarios |
|---|---|---:|---:|---|
| `sqli` | CWE-89 | 4 | 3 | `LIKE` union extraction, dynamic `ORDER BY`, `IN` clause bypass, `GROUP BY` injection |
| `idor` | CWE-639 / CWE-863 | 4 | 3 | Missing `org_id` filter on read/download/revoke, body/query `org_id` spoofing, cross-org RBAC |
| `race_condition` | CWE-362 | 3 | 3 | Wallet double-spend, coupon over-redemption, OTP brute-force limit race, idempotency & seat races |
| `mass_assignment` | CWE-915 | 3 | 3 | Role/superuser escalation, plan/credits override, checkout price tampering, internal ticket flags |
| `path_traversal` | CWE-22 | 3 | 3 | `os.path.join` escape, unsafe upload filename, Zip-Slip extraction, `../` single-pass bypass |
| `auth_bypass` | CWE-287 / CWE-347 | 3 | 3 | Unverified JWT `alg=none`, debug header backdoor, reset token reuse, missing webhook HMAC |
| **Total** | | **20** | **18** | **38 self-contained FastAPI services** |

---

## Quickstart

### 1. Local Setup & Sandbox Image (Week 1)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Build isolated Python 3.12 + FastAPI + pytest + git sandbox image
./scripts/build_sandbox_image.sh

# Verify all 38 tasks (unpatched baseline fails exploit & passes regression; reference patch passes both)
python3 scripts/validate_all_tasks.py --write-manifest
# Local Docker run verified: 38/38 tasks passing (20 train, 18 eval)

# Run unit & Docker harness tests
pytest tests/
```

Sandbox isolation controls enforced in [`patchguard/harness/docker_runner.py`](patchguard/harness/docker_runner.py):
- `network_mode="none"` (zero outbound/inbound network access)
- `read_only=True` root filesystem + `/tests:ro` read-only test mount + `/patch:ro` patch mount
- `cap_drop=["ALL"]`, `security_opt=["no-new-privileges:true"]`, non-root `sandbox` user
- CPU (`1.0 vCPU`), RAM (`512 MB`), PID (`128`), and execution timeout caps
- Pre-execution diff path guard blocking any edit outside target service files (e.g., `tests/`).

### 2. Rejection-Sampled Dataset Factory & Judge (Week 2)

```bash
cp .env.example .env  # set OPENAI_API_KEY / ANTHROPIC_API_KEY
./scripts/run_rft.sh
```

Outputs:
- `data/rft/verified_patches.jsonl` — ChatML SFT records for trajectories passing 100% of exploit + regression tests and scoring `>= 4.0 / 5.0` on the Pydantic rubric.
- `data/rft/all_trajectories.jsonl` — full audit log of multi-turn traceback repair attempts and rejection reasons.

### 3. 4-Bit QLoRA Training & vLLM Serving (Week 3 — Cloud GPU)

On an L4 / A10G (24GB VRAM) GPU machine:

```bash
pip install -e ".[train,serve]"

# 4-bit NF4 QLoRA (r=16, alpha=32) on Qwen2.5-Coder-7B-Instruct + merge weights
./scripts/train_qlora_runpod.sh

# Serve Base 7B and PatchGuard-7B via vLLM
patchguard serve --model Qwen/Qwen2.5-Coder-7B-Instruct --port 8000
patchguard serve --model merged_model/patchguard-qwen25-coder-7b --port 8001

# Measure concurrent P50/P95 latency, throughput, and $/1k patch generations
patchguard load-test --base-url http://127.0.0.1:8001/v1 --model merged_model/patchguard-qwen25-coder-7b
```

### 4. 3-Way Held-Out Benchmark & Failure Taxonomy

```bash
./scripts/run_benchmark.sh
```

Results are written to `data/benchmarks/results.md` and `data/benchmarks/results.json`:

| Model | Exploit Blocked (%) | Regression Pass (%) | Both Pass (Pass@1) | Rubric Score | P95 Latency | Est. Cost / 1k Runs |
|---|---:|---:|---:|---:|---:|---:|
| Base Qwen2.5-Coder-7B (vLLM) | Pending GPU run | Pending GPU run | Pending GPU run | — / 5.0 | Pending ms | Pending |
| PatchGuard-7B QLoRA (vLLM) | Pending GPU run | Pending GPU run | Pending GPU run | — / 5.0 | Pending ms | Pending |
| Frontier API (GPT-4o) | Pending API run | Pending API run | Pending API run | — / 5.0 | Pending ms | Pending |

#### Failure-Mode Taxonomy

Every failed rollout is deterministically classified in [`patchguard/benchmark/taxonomy.py`](patchguard/benchmark/taxonomy.py) into:

- `malformed_diff` — invalid unified diff headers or prose breaking `git apply`
- `empty_patch` — empty model completion
- `disallowed_file_edit` — attempted modification outside target service files (e.g., tampering with `tests/`)
- `apply_failed` — diff context mismatch against `app.py`
- `hallucinated_import` — `ImportError` / `ModuleNotFoundError` introduced by patch
- `syntax_or_runtime_crash` — `SyntaxError` / `IndentationError`
- `broke_functional_test` — exploit blocked, but `test_regression.py` failed
- `partial_fix_bypassable` — regression tests passed, but `test_exploit.py` still succeeds
- `both_suites_failed` — both exploit and regression suites failed
- `timeout` — container hit execution timeout (e.g., lock deadlock)
- `low_rubric_score` — passed tests via workaround, rejected by LLM-as-a-Judge (`< 4.0 / 5.0` or safety `Fail`)
