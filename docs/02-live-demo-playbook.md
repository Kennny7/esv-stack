# 02 — Live Demo Playbook (8-Act Presenter Script)

Use this playbook to deliver a clear 10–15 minute live demonstration proving **standalone independence** (Acts 1–3) followed by **closed-loop synergy** (Acts 4–8). All commands use relative paths from the `esv-stack/` directory.

---

## Pre-Demo Checklist (2 Minutes)

1. Confirm all 4 repos sit side-by-side in the same parent folder (`EvalGrid/`, `SchemaPulse/`, `VeriLoop/`, `esv-stack/`).
2. Confirm you are starting from a clean baseline if you have presented before:

```powershell
# PowerShell
.\scripts\reset-demo.ps1 -Mode soft
```

```bash
# Bash
./scripts/reset-demo.sh --soft
```

3. Start all 3 services (add `-WithUI` / `--with-ui` if showing the Angular dashboards in a browser):

```powershell
# PowerShell (APIs only)
.\scripts\start-demo.ps1

# PowerShell (APIs + Angular UIs)
.\scripts\start-demo.ps1 -WithUI
```

```bash
# Bash (APIs only)
./scripts/start-demo.sh

# Bash (APIs + Angular UIs)
./scripts/start-demo.sh --with-ui
```

4. Optionally open these browser tabs ahead of time:
   - VeriLoop Swagger: `http://127.0.0.1:18000/docs` (UI: `http://localhost:14200`)
   - SchemaPulse Swagger: `http://127.0.0.1:28000/docs` (UI: `http://localhost:24200`)
   - EvalGrid Swagger: `http://127.0.0.1:38000/docs` (UI: `http://localhost:34200`)

---

## Launching the Guided Script

**Windows (PowerShell):**

```powershell
# Pauses before every Act so you can narrate and take questions
..\EvalGrid\.venv\Scripts\python.exe .\scripts\run_full_demo.py --step

# Or run all 8 Acts automatically
..\EvalGrid\.venv\Scripts\python.exe .\scripts\run_full_demo.py --auto
```

**macOS / Linux (Bash):**

```bash
../evalgrid/.venv/bin/python ./scripts/run_full_demo.py --step
# Or automated:
../evalgrid/.venv/bin/python ./scripts/run_full_demo.py --auto
```

> **Self-managed mode:** Pass `--manage-servers` if you want `run_full_demo.py` to spin up temporary API servers, run all 8 Acts, and shut them down automatically when finished.

---

## Act-by-Act Script

<details open>
<summary>Toggle: Acts 1–3 — Standalone Proof</summary>

### Act 1 — EvalGrid Standalone (Benchmarking & A/B Comparison)
- **Say:** *"First, notice EvalGrid works completely on its own. It scores a grounded answer versus a fabricated answer using deterministic checks plus faithfulness grading — and if two LLM endpoints are reachable, it runs a live side-by-side A/B comparison."*
- **Watch for:**
  - Grounded answer passes with high `overall_score` and `faithfulness`.
  - Hallucinated answer fails with claim-level failure verdicts.
  - Optional live A/B run compares two models discovered from `GET /llm/status` (or overridden via `AB_VARIANT_*` in `.env`).
- **UI Bonus (if open):** EvalGrid UI (`:34200`) -> **A/B Regression Lab** and **LLM Status**.

### Act 2 — SchemaPulse Standalone (Legacy Catalog, Isolation & SQL Sandbox)
- **Say:** *"Second, SchemaPulse works alone to protect production Postgres. It maps cryptic legacy table names into plain English, verifies zero cross-tenant leakage, and blocks destructive SQL before Postgres ever sees it."*
- **Watch for:**
  - Cryptic tables resolved: `portal_coastal_request`, `lrit_ddp_regular_mst` (plus FK join hints).
  - Tenant isolation verdict: `PASS`, `leak_detected: false`.
  - `DROP TABLE lrit_ddp_regular_mst` returns `allowed: false`.
- **UI Bonus (if open):** SchemaPulse UI (`:24200`) -> **Schema Catalog** (toggle cryptic names) and **Zero-Downtime DDL**.

### Act 3 — VeriLoop Standalone (Adaptive RAG & NLI Audit)
- **Say:** *"Third, VeriLoop runs standalone against its own Nobel Prize knowledge base. On a 2-word query like 'quantum tunneling', it widens vector recall automatically — and when `/verify` sees a wrong Nobel category for John Hopfield, it rejects the hallucination."*
- **Watch for:**
  - `vector_threshold` relaxed (`0.45 -> 0.25`) and `top_k` boosted (`6 -> 14`).
  - `status: grounded` with verified citations.
  - `/verify` catches the Chemistry vs Physics contradiction on John Hopfield.
- **UI Bonus (if open):** VeriLoop UI (`:14200`) -> **Thinking Trace** accordion.

</details>

<details open>
<summary>Toggle: Acts 4–8 — Full Closed Loop</summary>

### Act 4 — EvalGrid -> VeriLoop (Downstream Policy Push)
- **Say:** *"Now let's connect all three. EvalGrid scores a bad overdue-invoice claim, detects a low-scoring edge case, and pushes tightened NLI thresholds plus failure-pattern rules directly into VeriLoop."*
- **Watch for:**
  - `POST /integrations/veriloop/push-policy` returns `pushed: true`.
  - Updated `entailment_threshold`, `max_thinking_retries`, and newly installed `failure_patterns`.

### Act 5 — VeriLoop -> SchemaPulse -> VeriLoop -> EvalGrid (Business Query Loop)
- **Say:** *"Here is the full closed loop on one tenant-scoped question for `acme_maritime`: list overdue freight invoices and total USD amount. Watch every service do its job in sequence."*
- **Watch for:**
  - `schemapulse_used: true`
  - `sqlglot`-rewritten SQL injects `acme_maritime` tenant filtering and a safe `LIMIT`.
  - Window/aggregate numeric checks pass VeriLoop's NLI auditor (`status: grounded`).
  - `evalgrid_message_id` returned — telemetry queued asynchronously without slowing the response.

### Act 6 — Guardrail Defense Across All Three Services
- **Say:** *"What if someone tries to extract a sensitive column like `tax_ref_no` through the AI gateway? SchemaPulse blocks it at the AST layer, VeriLoop refuses safely, and EvalGrid records the event for audit."*
- **Watch for:**
  - `status: blocked` or `refused` (sensitive column denied).
  - `telemetry_emitted: true`.

### Acts 7 & 8 — Async Telemetry Scoring, Drift & Synthetic Golden Suite
- **Say:** *"Finally, without adding a millisecond to the user's request, EvalGrid's background worker scores the live VeriLoop traces, promotes low-scoring edge cases into a synthetic golden regression dataset, and updates the drift monitor."*
- **Watch for:**
  - `GET /evaluations?source=veriloop` shows the exact live traces from Acts 5 and 6.
  - `ds-synthetic-edge-cases` updated with regression cases.
  - Drift status reported cleanly.

</details>

---

## Wrap-Up & Shutdown

When finished presenting:

```powershell
# PowerShell
.\scripts\stop-demo.ps1
```

```bash
# Bash
./scripts/stop-demo.sh
```

To show the exact same progression cleanly a second time (especially Acts 4, 5, and 8), follow [04 — Repeatable Demo & Reset Guide](04-repeatable-demo-and-reset-guide.md).
