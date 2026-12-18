# 04 — Repeatable Demo & Reset Guide

A real closed-loop platform *learns and persists state*. That is great in production, and it also means **Run #2 behaves differently from Run #1** unless you reset demo mutations or test fresh inputs.

This guide documents exactly what changes during the 8-Act demo, how to run fresh variations without resetting, and how to reset cleanly (`--soft`, `--hard`, or `--milvus`).

---

## 1. What Mutates on Run #1 (Per-Act Matrix)

| Act | Service | What Changes on First Run | What Looks Different on Run #2 (If Not Reset) |
|---|---|---|---|
| **Act 1** | EvalGrid | Writes new rows into `eval_results`, `ab_runs`, and JSON reports in `data/local_objects/ab-reports/`. | Counts grow; leaderboard history shows multiple runs. |
| **Act 2** | SchemaPulse | Caches `/schema/context` response (`cache_ttl`); logs query in `sandbox_audit_logs`. Executing DDL `ADD COLUMN reviewer_note` alters `ai_chat_traces`. | `cache_hit` flips from `false` to `true`; re-running the exact same `ADD COLUMN reviewer_note` fails because the column already exists. |
| **Act 3** | VeriLoop | Saves `auto_learned` ontology rules when a query recovers via retry; appends `audit_logs`. | Ambiguous query succeeds on Iteration 1 instead of demonstrating a System-2 retry. |
| **Act 4** | EvalGrid -> VeriLoop | Raises VeriLoop's in-memory thresholds (`entailment_threshold`, `max_thinking_retries`, `short_query_vector_threshold`) and persists `evalgrid_feedback` rows in VeriLoop's `ontology_rules`. | Thresholds are already tightened, so the "before -> after" jump is gone. |
| **Act 5** | All 3 | Emits a new `source='veriloop'` telemetry trace to EvalGrid; logs SQL audit in SchemaPulse. | Older traces remain visible alongside the new trace. |
| **Act 6** | All 3 | Emits a blocked/refused `tax_ref_no` telemetry trace to EvalGrid and audit log in SchemaPulse. | Additional blocked traces accumulate. |
| **Act 7** | EvalGrid | Background worker scores queued traces and stores them in `eval_results`. | `GET /evaluations?source=veriloop` shows traces from both runs. |
| **Act 8** | EvalGrid | Deduplicates and adds edge cases into `ds-synthetic-edge-cases`, updates `drift_alerts` and `data/local_objects/datasets/ds-synthetic-edge-cases/latest.json`. | `created_now` reports `0` because the synthetic prompt was already added and deduplicated by Milvus/local cosine index. |

---

## 2. Three Ways to Present Repeatedly

### Option A: Soft Reset (Recommended Between Back-to-Back Demos — ~2 Seconds)

Clears demo-created mutations while keeping all downloaded/seeded datasets intact (`Nobel Prize`, `SQuAD`, `TruthfulQA`, `World Bank`, `World Port Index`).

**Windows (PowerShell):**

```powershell
# With APIs running or stopped
.\scripts\reset-demo.ps1 -Mode soft
```

**macOS / Linux (Bash):**

```bash
./scripts/reset-demo.sh --soft
```

What `--soft` resets:
- **VeriLoop:** Deletes `auto_learned` and `evalgrid_feedback` rows from `ontology_rules` in SQLite (and restarts runtime policy back to baseline if you restart the API). Also removes extra demo `audit_logs` created after seed.
- **SchemaPulse:** Clears `sandbox_audit_logs` and drops the demo `reviewer_note` column if it was added to `ai_chat_traces`; flushes schema cache via restart or TTL.
- **EvalGrid:** Removes `unit_test` / `veriloop` / `drift_test` rows and `ds-synthetic-edge-cases` entries created during the demo, clears `drift_alerts`, and removes generated `local_objects/ab-reports/*.json` and `local_objects/datasets/ds-synthetic-edge-cases/` artifacts.

> **Important:** VeriLoop caches active thresholds in process memory. After running `--soft` while servers are running, restart the APIs (`stop-demo` then `start-demo`) so VeriLoop reloads default thresholds (`entailment_threshold=0.65`, `max_thinking_retries=2`, `short_query_vector_threshold=0.25`) and SchemaPulse drops its in-memory context cache.

### Option B: Hard Reset (Guaranteed Fresh Baseline — ~15 Seconds)

Stops running demo processes, removes local SQLite databases and `data/local_objects/` inside the three sibling repos (preserving downloaded `data/seed/` raw files), and re-runs `seed` for every service.

**Windows (PowerShell):**

```powershell
.\scripts\reset-demo.ps1 -Mode hard
```

**macOS / Linux (Bash):**

```bash
./scripts/reset-demo.sh --hard
```

Add `--force-download` (Bash) or `-ForceDownload` (PowerShell) only if you also want to re-download public benchmark/source files from the internet.

### Option C: Drop Shared Milvus Collections (When Using Remote/Docker Milvus)

If you ran the demo against a live Milvus server and want `created_now` and vector counts rebuilt from zero:

```powershell
# PowerShell
.\scripts\reset-demo.ps1 -Mode soft -Milvus -MilvusHost <milvus-host> -MilvusPort 19530
```

```bash
# Bash
./scripts/reset-demo.sh --soft --milvus --milvus-host <milvus-host> --milvus-port 19530
```

This drops only the three ESV Stack collections (`evalgrid_golden_cases`, `schemapulse_dictionary`, `veriloop_knowledge`). On the next startup, each service automatically re-indexes its seeded baseline.

---

## 3. Manual "Fresh Input" Variations (No Reset Needed)

If someone asks *"Try a different example live!"* right after Run #1, change these inputs:

| Act | What to Change Manually |
|---|---|
| **Act 1 (EvalGrid)** | Change the prompt/response pair (e.g., pass a broken JSON response against `expected_schema`) or swap `AB_VARIANT_A_*` / `AB_VARIANT_B_*`. |
| **Act 2 (SchemaPulse)** | Switch `tenant_id` from `acme_maritime` to `globex_logistics`, or change the blocked DDL table/column (for example `TRUNCATE TABLE portal_coastal_request` or `ADD COLUMN demo_flag_2 TEXT`). |
| **Act 3 (VeriLoop)** | Try another short query (`"quantum entanglement"`, `"CRISPR gene"`) or test a refusal (`"Who won the 2025 Nobel Prize in Computer Science?"`). |
| **Act 4 (EvalGrid -> VeriLoop)** | Send a brand-new low-scoring prompt to `POST /evaluate` and lower `score_threshold` (for example `0.90`) when calling `POST /integrations/veriloop/push-policy`. |
| **Act 5 (Closed Loop)** | Ask about `globex_logistics` instead of `acme_maritime`, or change the SQL question (for example `"How many pending coastal requests exist?"`). |
| **Act 6 (Guardrail)** | Test another sensitive column (`password_hash` or `email` on `users`). |
| **Act 8 (Synthetic Suite)** | Use a new `target_dataset_id` (for example `"ds-synthetic-live-session-2"`) so dedup compares against an empty suite. |

---

## 4. Dry-Run Preview

Before deleting anything, inspect what `reset_demo.py` plans to remove:

```bash
# PowerShell: ..\EvalGrid\.venv\Scripts\python.exe .\scripts\reset_demo.py --soft --dry-run
# Bash:       ../evalgrid/.venv/bin/python ./scripts/reset_demo.py --soft --dry-run
```
