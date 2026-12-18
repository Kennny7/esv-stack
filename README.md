<div align="center">

<img src="assets/esv-stack-banner.svg" alt="ESV Stack: EvalGrid, SchemaPulse, VeriLoop" width="100%" />

# ESV Stack

**Three standalone AI engineering microservices that snap together into one closed-loop production platform — modeled like the ELK Stack.**

<p>
  <a href="https://github.com/Kennny7/evalgrid"><img src="assets/badges/evalgrid.svg" alt="EvalGrid Repository" /></a>
  <a href="https://github.com/Kennny7/schemapulse"><img src="assets/badges/schemapulse.svg" alt="SchemaPulse Repository" /></a>
  <a href="https://github.com/Kennny7/veriloop"><img src="assets/badges/veriloop.svg" alt="VeriLoop Repository" /></a>
  <a href="docs/index.md"><img src="assets/badges/docs.svg" alt="Documentation" /></a>
  <a href="docs/02-live-demo-playbook.md"><img src="assets/badges/demo.svg" alt="Live Demo Playbook" /></a>
  <a href="docs/04-repeatable-demo-and-reset-guide.md"><img src="assets/badges/reset.svg" alt="Reset Guide" /></a>
  <a href="docs/05-llm-fallback-and-infrastructure.md"><img src="assets/badges/failover.svg" alt="LLM Failover" /></a>
  <a href="CONTRIBUTING.md"><img src="assets/badges/contributing.svg" alt="Contributing" /></a>
  <a href="LICENSE"><img src="assets/badges/license.svg" alt="MIT License" /></a>
</p>

</div>

---

Just as engineers talk about the **ELK Stack** (Elasticsearch, Logstash, Kibana) even though each project is built and run independently, the **ESV Stack** combines three separate open-source repositories that work **100% alone** or **together in a self-improving feedback loop**:

- **EvalGrid (E)** measures quality, detects drift, compares models side-by-side, and pushes tightened guardrails downstream.
- **SchemaPulse (S)** protects production PostgreSQL databases, translates cryptic legacy schemas, enforces tenant isolation, and sandboxes every AI-generated SQL query.
- **VeriLoop (V)** runs adaptive database retrieval, verifies every factual sentence with Natural Language Inference (NLI), retries when evidence falls short, and emits live telemetry back to EvalGrid.

This repository holds the **umbrella documentation, custom branding, visual architecture guides, cross-platform launch/reset scripts, live 8-Act demonstration runner, PDF guide, and presentation deck** that tie all three services together.

---

## Services in the Stack

<table>
  <tr>
    <th align="left">Service</th>
    <th align="left">Primary Topic</th>
    <th align="left">API / UI Ports</th>
    <th align="left">Standalone Value</th>
    <th align="left">Repository</th>
  </tr>
  <tr>
    <td><img src="assets/evalgrid-icon.svg" width="32" height="32" align="absmiddle" alt="EvalGrid" />&nbsp;<strong>EvalGrid</strong></td>
    <td>LLM Response Benchmarking &amp; Telemetry</td>
    <td><code>38000</code> / <code>34200</code></td>
    <td>Scores prompts, JSON schemas, faithfulness, TTFT, cost, A/B wins, and drift alerts for any LLM app.</td>
    <td><a href="https://github.com/Kennny7/evalgrid">Kennny7/evalgrid</a></td>
  </tr>
  <tr>
    <td><img src="assets/schemapulse-icon.svg" width="32" height="32" align="absmiddle" alt="SchemaPulse" />&nbsp;<strong>SchemaPulse</strong></td>
    <td>Production Postgres Exploration &amp; Safety</td>
    <td><code>28000</code> / <code>24200</code></td>
    <td>Semantic catalog for cryptic tables, <code>sqlglot</code> read-only sandbox, RLS tenant isolation, zero-downtime DDL checks.</td>
    <td><a href="https://github.com/Kennny7/schemapulse">Kennny7/schemapulse</a></td>
  </tr>
  <tr>
    <td><img src="assets/veriloop-icon.svg" width="32" height="32" align="absmiddle" alt="VeriLoop" />&nbsp;<strong>VeriLoop</strong></td>
    <td>Adaptive RAG, NLI Checks &amp; Thinking Loop</td>
    <td><code>18000</code> / <code>14200</code></td>
    <td>Query-length adaptive retrieval, sentence-level NLI auditor, LangGraph self-correction, rule memory.</td>
    <td><a href="https://github.com/Kennny7/veriloop">Kennny7/veriloop</a></td>
  </tr>
</table>

> **Use only what you need:** Every service exposes its own FastAPI backend, Angular dashboard, Docker Compose stack, MIT license, and zero-Docker local fallback (`SQLite` + local cosine vector index + local disk artifacts). Companion links are opt-in via environment variables and degrade gracefully when offline.

---

## Quick Start (Zero-Docker Local Mode)

Clone all four repositories side-by-side inside a single workspace folder (no hardcoded paths are required anywhere).

### Prerequisites

- Git
- Python 3.12+ and [`uv`](https://docs.astral.sh/uv/)
- Optional: Node.js 22+ (only if launching the Angular dashboards with `-WithUI` / `--with-ui`)
- Optional: Ollama (for local `nomic-embed-text` embeddings and offline fallback chat) or any OpenAI-compatible vLLM / llama.cpp endpoint
- Optional: Docker Desktop (only for full Postgres/pgvector, TimescaleDB, YugabyteDB, Redis, MinIO, Milvus, ELK, Grafana, and Langfuse stacks)

### Step 1: Clone the Stack Side-by-Side

**Windows (PowerShell):**

```powershell
mkdir esv-workspace
cd esv-workspace
git clone https://github.com/Kennny7/esv-stack.git
cd esv-stack
.\scripts\clone-stack.ps1
```

**macOS / Linux (Bash):**

```bash
mkdir esv-workspace && cd esv-workspace
git clone https://github.com/Kennny7/esv-stack.git
cd esv-stack
chmod +x scripts/*.sh
./scripts/clone-stack.sh
```

> Both helper scripts clone `evalgrid`, `schemapulse`, and `veriloop` right beside `esv-stack`, create `.env` from `.env.example` where missing, and run `uv sync --dev` inside each service. Pass `-SkipInstall` (PowerShell) or `--skip-install` (Bash) to clone only.

### Step 2: Configure Your LLM Endpoints (Optional)

Copy `.env.example` to `.env` inside `esv-stack/` (or inside each service folder) and set your primary LLM endpoint plus optional ordered backups:

```env
LLM_BASE_URL=http://primary-llm:8000/v1
LLM_MODEL=qwen38
LLM_FALLBACK_ENDPOINTS=http://backup-llm-1:8080/v1|google/gemma-4-26B-A4B-it-qat-q4_0-gguf,http://127.0.0.1:11434/v1|qwen2.5:7b
```

If no LLM server is running, all three services still start cleanly using deterministic scoring, catalog search, and lexical NLI fallbacks.

### Step 3: Start All 3 Services Wired Together

**Windows (PowerShell):**

```powershell
# APIs only (fastest; uses zero-Docker local SQLite + cosine vectors)
.\scripts\start-demo.ps1

# APIs + all 3 Angular web consoles
.\scripts\start-demo.ps1 -WithUI

# APIs connected to an optional shared Milvus server (gRPC port 19530)
.\scripts\start-demo.ps1 -MilvusMode auto -MilvusHost <milvus-host> -MilvusPort 19530
```

**macOS / Linux (Bash):**

```bash
# APIs only
./scripts/start-demo.sh

# APIs + all 3 Angular web consoles
./scripts/start-demo.sh --with-ui

# APIs connected to an optional shared Milvus server
./scripts/start-demo.sh --milvus-mode auto --milvus-host <milvus-host> --milvus-port 19530
```

### Step 4: Run the 8-Act Live Demonstration

Acts 1-3 prove each microservice works standalone. Acts 4-8 execute the full closed loop across all three services.

**Windows (PowerShell):**

```powershell
# Interactive (pauses before each Act so you can explain the flow)
..\EvalGrid\.venv\Scripts\python.exe .\scripts\run_full_demo.py --step

# Automated end-to-end run
..\EvalGrid\.venv\Scripts\python.exe .\scripts\run_full_demo.py --auto
```

**macOS / Linux (Bash):**

```bash
# Interactive
../evalgrid/.venv/bin/python ./scripts/run_full_demo.py --step

# Automated
../evalgrid/.venv/bin/python ./scripts/run_full_demo.py --auto
```

> **Tip:** Both `start-demo` and `run_full_demo.py` automatically resolve sibling directory names regardless of capitalization (`EvalGrid` or `evalgrid`). You can also override them via `EVALGRID_DIR`, `SCHEMAPULSE_DIR`, and `VERILOOP_DIR`.

### Step 5: Reset for Another Demo Run or Shut Down

Because the live demo persists learned rules, tightened thresholds, synthetic edge cases, and telemetry traces, reset cleanly before presenting again:

```powershell
# Windows (PowerShell): soft reset (keeps seeded data, clears demo mutations)
.\scripts\reset-demo.ps1 -Mode soft

# Stop all running demo processes
.\scripts\stop-demo.ps1
```

```bash
# macOS / Linux (Bash): soft reset
./scripts/reset-demo.sh --soft

# Stop all running demo processes
./scripts/stop-demo.sh
```

See [docs/04-repeatable-demo-and-reset-guide.md](docs/04-repeatable-demo-and-reset-guide.md) for the exact per-Act mutation breakdown, fresh-input variations, `--hard` baseline rebuild, and optional `--milvus` collection reset.

---

## Expandable Architecture Diagrams

<details>
<summary>Closed-Loop Integration Flow (Mermaid)</summary>

```mermaid
flowchart LR
    U[User / Presenter / App] --> VL[VeriLoop :18000<br/>Adaptive RAG &amp; NLI Loop]
    VL -->|"1. POST /schema/context"| SP[SchemaPulse :28000<br/>Semantic Catalog &amp; SQL Sandbox]
    VL -->|"2. POST /sandbox/query"| SP
    SP -->|"3. Tenant-Filtered Rows + Audit"| VL
    VL -->|"4. NLI Claim Verification"| AUD[Claim Auditor<br/>Strict Refusal / Rewrite]
    AUD -->|"5. Verified Answer"| U
    VL -->|"6. Async HTTP 202 /telemetry/ingest"| EG[EvalGrid :38000<br/>Scoring, A/B &amp; Drift Monitor]
    EG -->|"7. POST /integrations/evalgrid/policy"| VL
```

</details>

<details>
<summary>End-to-End Request Sequence Diagram (Mermaid)</summary>

```mermaid
sequenceDiagram
    autonumber
    participant User as User / Demo Script
    participant EG as EvalGrid (:38000)
    participant VL as VeriLoop (:18000)
    participant SP as SchemaPulse (:28000)

    Note over EG,VL: Offline / Periodic Quality Feedback
    EG->>VL: POST /integrations/evalgrid/policy (tightened thresholds + rules)
    VL-->>EG: 200 OK (policy stored in memory + rule DB)

    Note over User,SP: Live Multi-Tenant Query
    User->>VL: POST /query (tenant_id="acme_maritime", use_schemapulse=true)
    VL->>SP: POST /schema/context (question, tenant_id)
    SP-->>VL: Plain-English definitions + FK join paths
    VL->>SP: POST /sandbox/query (SELECT ... tenant SQL)
    SP->>SP: sqlglot AST rewrite (tenant filter + LIMIT + block PII/DDL)
    SP-->>VL: Safe read-only rows (or BLOCKED decision)
    VL->>VL: Draft answer + sentence-level NLI audit (+ retry if needed)
    VL-->>User: Verified answer + grounding score + thinking trace
    VL-->>EG: Async POST /telemetry/ingest (202 Accepted)
    EG->>EG: Background scoring, drift check, synthetic edge-case promotion
```

</details>

<details>
<summary>ASCII Block Architecture Diagram</summary>

```text
+---------------------------------------------------------------------------------+
|                              ESV STACK WORKSPACE                                |
|                                                                                 |
|   +-----------------------+  +-----------------------+  +-------------------+   |
|   |   EVALGRID (E) :38000 |  | SCHEMAPULSE (S) :28000|  | VERILOOP (V):18000|   |
|   |   UI :34200           |  | UI :24200             |  | UI :14200         |   |
|   |                       |  |                       |  |                   |   |
|   | - Deterministic/LLM   |  | - Cryptic DB Catalog  |  | - Adaptive Top-K  |   |
|   |   Judge Scoring       |  | - sqlglot AST Sandbox |  | - Hybrid Dense +  |   |
|   | - Pairwise A/B Lab    |  | - RLS Tenant Guard    |  |   BM25 + SQL      |   |
|   | - Z-Score Drift Alert |  | - Zero-Downtime DDL   |  | - NLI Auditor     |   |
|   | - Policy Advisor      |  | - pgvector Health     |  | - Retry Rule Mem  |   |
|   +-----------+-----------+  +-----------+-----------+  +---------+---------+   |
|               ^                          ^                        |             |
|               |  6. Async Telemetry 202  |  1-2. Context + SQL    |             |
|               +--------------------------+------------------------+             |
|               |  7. Policy Push          |                                      |
|               +---------------------------------------------------+             |
|                                                                                 |
|   +-------------------------------------------------------------------------+   |
|   | Shared Optional Infrastructure                                          |   |
|   | - Ordered Multi-Endpoint LLM Chain: vLLM -> llama.cpp -> Ollama         |   |
|   | - Vector Store: Local NumPy Cosine OR Shared Milvus (:19530 gRPC)       |   |
|   | - Embeddings: Ollama nomic-embed-text (768d) OR Hash Fallback           |   |
|   | - Production Docker Profiles: Postgres/pgvector, TimescaleDB,           |   |
|   |   YugabyteDB, PgBouncer, Redis, MinIO, Prometheus, Grafana, Langfuse,ELK|   |
|   +-------------------------------------------------------------------------+   |
+---------------------------------------------------------------------------------+
```

</details>

<details>
<summary>Recommended Side-by-Side Workspace Tree</summary>

```text
esv-workspace/
├── EvalGrid/                                  # Standalone repo (Kennny7/evalgrid)
├── SchemaPulse/                               # Standalone repo (Kennny7/schemapulse)
├── VeriLoop/                                  # Standalone repo (Kennny7/veriloop)
└── esv-stack/                                 # This umbrella integration & demo repo
    ├── assets/
    │   ├── esv-stack-banner.svg
    │   ├── esv-stack-icon.svg
    │   ├── evalgrid-icon.svg
    │   ├── schemapulse-icon.svg
    │   ├── veriloop-icon.svg
    │   └── badges/                            # Offline-safe navigation pill SVGs
    ├── docs/
    │   ├── index.md
    │   ├── 01-visual-architecture-and-how-it-works.md
    │   ├── 02-live-demo-playbook.md
    │   ├── 03-audience-qa-handbook.md
    │   ├── 04-repeatable-demo-and-reset-guide.md
    │   └── 05-llm-fallback-and-infrastructure.md
    ├── presentation/
    │   ├── esv_stack_guide.html
    │   ├── esv_stack_guide.pdf
    │   └── esv_stack_deck.pptx
    ├── scripts/
    │   ├── clone-stack.ps1 / clone-stack.sh
    │   ├── start-demo.ps1  / start-demo.sh
    │   ├── stop-demo.ps1   / stop-demo.sh
    │   ├── reset-demo.ps1  / reset-demo.sh
    │   ├── reset_demo.py
    │   └── run_full_demo.py
    ├── .github/                               # CI hygiene check + issue/PR templates
    ├── .env.example
    ├── CHANGELOG.md
    ├── CODE_OF_CONDUCT.md
    ├── CONTRIBUTING.md
    ├── LICENSE                                # MIT
    ├── SECURITY.md
    └── README.md
```

</details>

<details>
<summary>Ordered Multi-Endpoint LLM Failover Chain</summary>

```mermaid
flowchart LR
    REQ[Service LLM Call] --> P[Primary Endpoint<br/>e.g. vLLM]
    P -->|"timeout / 5xx / empty"| F1[Fallback 1<br/>e.g. llama.cpp #1]
    F1 -->|"timeout / 5xx / empty"| F2[Fallback 2<br/>e.g. llama.cpp #2]
    F2 -->|"timeout / 5xx / empty"| FN[Local Fallback<br/>Ollama :11434]
    FN -->|"offline"| DET[Deterministic Fallback<br/>Zero Crash]
```

Every service reads `LLM_FALLBACK_ENDPOINTS` (`base_url|model,base_url|model,...`), probes endpoint capabilities (`/v1/models` and Ollama `/api/show`), tunes context window and chunk sizes automatically, logs every switch as `llm.adapted`, applies a 60-second cooldown on failed endpoints, and never forwards `LLM_API_KEY` from the primary endpoint to fallback servers.

</details>

---

## Documentation & Presentation Kit

| Resource | Purpose |
|---|---|
| [docs/index.md](docs/index.md) | Complete documentation map by role (beginner, presenter, architect, operator) |
| [docs/01-visual-architecture-and-how-it-works.md](docs/01-visual-architecture-and-how-it-works.md) | Plain-English architecture guide with Mermaid and block diagrams |
| [docs/02-live-demo-playbook.md](docs/02-live-demo-playbook.md) | Step-by-step 8-Act presenter script (terminal, Swagger, and Angular UIs) |
| [docs/03-audience-qa-handbook.md](docs/03-audience-qa-handbook.md) | 20 anticipated questions with 15-second answers and live proofs |
| [docs/04-repeatable-demo-and-reset-guide.md](docs/04-repeatable-demo-and-reset-guide.md) | What mutates on Run #1 and exact soft/hard/Milvus reset instructions |
| [docs/05-llm-fallback-and-infrastructure.md](docs/05-llm-fallback-and-infrastructure.md) | `LLM_FALLBACK_ENDPOINTS`, vLLM vs llama.cpp vs Ollama, and Milvus port guide |
| [presentation/esv_stack_guide.pdf](presentation/esv_stack_guide.pdf) | Printable 3-page visual architecture and cheat sheet |
| [presentation/esv_stack_deck.pptx](presentation/esv_stack_deck.pptx) | 14-slide presentation deck with custom service branding |

---

## Contributing & Community

Contributions are welcome. Review [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SECURITY.md](SECURITY.md) before opening a pull request or reporting a vulnerability.

- **Service-specific bugs or features** belong in the owning repository: [evalgrid](https://github.com/Kennny7/evalgrid), [schemapulse](https://github.com/Kennny7/schemapulse), or [veriloop](https://github.com/Kennny7/veriloop).
- **Cross-service flows, demo scripts, reset tooling, diagrams, and slide decks** belong here in `esv-stack`.

---

## License

Released under the [MIT License](LICENSE). Each companion microservice is likewise licensed under MIT.
