# 01 — Visual Architecture & How It Works

This guide explains **ESV Stack** (`EvalGrid`, `SchemaPulse`, `VeriLoop`) using plain language and visual diagrams. It assumes no prior familiarity with the internal codebase.

---

## 1. The ELK-Style Analogy

People say "the **ELK Stack**" when talking about **Elasticsearch**, **Logstash**, and **Kibana** — even though each tool is its own open-source repository and can be deployed without the other two.

**ESV Stack** follows the exact same philosophy for reliable AI systems:

| Letter | Microservice | Everyday Analogy | Core Responsibility |
|---|---|---|---|
| **E** | **[EvalGrid](https://github.com/Kennny7/evalgrid)** | The Quality Inspector & Flight Recorder | Benchmarks prompts, models, and live answers; detects drift; promotes edge cases; pushes tighter rules downstream. |
| **S** | **[SchemaPulse](https://github.com/Kennny7/schemapulse)** | The Database Security Guard & Translator | Maps cryptic production Postgres tables to plain English, enforces tenant isolation, validates migrations, and sandboxes every AI SQL query. |
| **V** | **[VeriLoop](https://github.com/Kennny7/veriloop)** | The Fact-Checking Pilot | Fetches evidence adaptively, runs real-time NLI hallucination checks, retries when unsure, saves learned rules, and sends telemetry to EvalGrid. |

---

## 2. Standalone vs Connected Modes

<details open>
<summary>Toggle: How Services Work Alone vs Wired Together (ASCII Diagram)</summary>

```text
MODE A: STANDALONE (each repo runs completely independently)
+-------------------+    +-------------------+    +-------------------+
|   EvalGrid Only   |    | SchemaPulse Only  |    |   VeriLoop Only   |
|  SQLite/Timescale |    | SQLite/Postgres   |    |  SQLite/Yugabyte  |
|  Benchmark Any    |    | Protect Any       |    |  Ground Any       |
|  LLM Endpoint     |    | Postgres Schema   |    |  Document Corpus  |
+-------------------+    +-------------------+    +-------------------+

MODE B: ESV STACK CONNECTED (opt-in via env vars, graceful fallback if offline)
  [EvalGrid :38000] ---(policy push)---> [VeriLoop :18000] ---(context + SQL)---> [SchemaPulse :28000]
         ^                                       |                                         |
         +------(async 202 telemetry)------------+ <-----(tenant-filtered rows / block)----+
```

</details>

Every cross-service call uses short timeouts and fails gracefully:
- Turn off **SchemaPulse**: VeriLoop logs the miss in its thinking trace and keeps answering from its own local knowledge base.
- Turn off **EvalGrid**: VeriLoop skips async telemetry emission without adding latency or failing user requests.
- Turn off **VeriLoop**: EvalGrid still evaluates any external LLM app, and SchemaPulse still shields Postgres from any BI/agent client.

---

## 3. Inside the Closed Loop (7 Steps)

<details open>
<summary>Toggle: Closed-Loop Mermaid Flow Diagram</summary>

```mermaid
flowchart TD
    S1["1. EvalGrid scores traffic &amp; flags edge cases"]
    S2["2. Policy Advisor raises NLI thresholds &amp; exports failure rules"]
    S3["3. VeriLoop pulls/receives policy via POST /integrations/evalgrid/policy"]
    S4["4. User asks VeriLoop a tenant-scoped business question"]
    S5["5. VeriLoop queries SchemaPulse /schema/context &amp; /sandbox/query"]
    S6["6. SchemaPulse rewrites SQL AST (tenant filter + LIMIT + PII/DDL block)"]
    S7["7. VeriLoop runs NLI claim audit, answers safely, and emits HTTP 202 telemetry to EvalGrid"]

    S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7 --> S1
```

</details>

### What Happens in Each Step?

1. **Score & Detect Drift (EvalGrid):** Combines deterministic checks (Exact Match, Token F1, JSON Schema validity), grounding/faithfulness scoring, latency (TTFT and total ms), and token cost. Flags regressions when recent traffic drops against the baseline window.
2. **Generate Policy (EvalGrid):** Converts low-scoring answers and drift alerts into concrete JSON recommendations (`entailment_threshold`, `contradiction_threshold`, `max_thinking_retries`, `short_query_vector_threshold`, and regex/keyword failure patterns).
3. **Apply Policy (VeriLoop):** Stores the pushed policy in memory and records failure patterns as `evalgrid_feedback` rules inside its ontology/rule store.
4. **Adaptive Query Routing (VeriLoop):** Classifies each incoming question:
   - Short queries (4 words or fewer): widens vector similarity threshold (`0.45 -> 0.25`), increases `top_k` (`6 -> 14`), and leans more on BM25 keywords.
   - Analytical questions (`list`, `count`, `overdue`, `total`, SQL-like): routes to `hybrid_plus_sql`.
5. **Safe DB Exploration (SchemaPulse):** Resolves cryptic column/table names (for example, `txn_frt_inv_hdr` and `lrit_ddp_regular_mst`) into plain English plus foreign-key join hints.
6. **AST Guardrails (SchemaPulse):** Parses candidate SQL with `sqlglot`, blocks destructive DDL/DML and sensitive columns (such as `tax_ref_no` or `password_hash`), injects `WHERE tenant_id = '<tenant>'`, and enforces `LIMIT <= 500`.
7. **Audit, Self-Correct & Learn (VeriLoop -> EvalGrid):** Splits the draft response into atomic sentences, verifies numbers/entities/negations against retrieved evidence, strips unsupported claims or refuses cleanly, retries if needed, and fires a non-blocking `HTTP 202` telemetry payload back to EvalGrid.

---

## 4. Non-Overlapping Port Map

Each microservice owns a dedicated port block so all three APIs, UIs, and Docker infrastructure containers can run side-by-side on one machine:

| Layer | VeriLoop (`1xxxx`) | SchemaPulse (`2xxxx`) | EvalGrid (`3xxxx`) |
|---|---|---|---|
| FastAPI Backend | `18000` | `28000` | `38000` |
| Angular Web UI | `14200` | `24200` | `34200` |
| Relational / Time-Series DB | `15435` (YugabyteDB) | `25432` (Postgres + pgvector) | `35432` (TimescaleDB PG16) |
| PgBouncer Pooler | — | `26432` | `36432` |
| YugabyteDB Archive | `15435` | `25435` | `35435` |
| Redis / Streams | `16379` | `26379` | `36379` |
| Milvus gRPC | `19530` | `29530` | `39530` |
| MinIO Object Store | `19000` | `29000` | `39000` |
| Logstash / Langfuse | `15000` / `13000` | `25000` / `23000` | `35000` / `33000` |

> **Tip:** In zero-Docker `local` mode, none of the database/queue/object-store ports are required — only `18000`, `28000`, and `38000` (plus `14200`, `24200`, `34200` if using `-WithUI` / `--with-ui`).

---

## 5. Why Each Data Engine Exists in Production

<details>
<summary>Toggle: Production Storage & Scaling Responsibilities</summary>

| Component | Problem It Solves in AI Workflows | Zero-Docker Local Equivalent |
|---|---|---|
| **PostgreSQL + pgvector** | Transactional tenant metadata paired with small/medium vector embeddings with zero sync lag. | SQLite + NumPy cosine index |
| **PgBouncer** | Absorbs sudden bursts of short AI agent queries without exhausting Postgres `max_connections`. | Direct local pool |
| **TimescaleDB** | Hypertables partition evaluation logs by time for fast drift queries over millions of traces. | SQLite tables |
| **YugabyteDB** | Distributed PostgreSQL-compatible SQL for fault-tolerant rules and immutable audit archives. | SQLite mirror tables |
| **Milvus** | Scales horizontally to millions of embeddings with HNSW indexing; one shared server can host three isolated collections. | Local cosine vector cache |
| **Redis / Redis Streams** | Low-latency schema caching and async `HTTP 202` telemetry ingestion queue. | In-process dict + async worker |
| **MinIO** | S3-compatible artifact storage for raw documents, golden suites, and A/B JSON reports. | `./data/local_objects/` |

</details>

For LLM failover mechanics (`vLLM` -> `llama.cpp` -> `Ollama`) and shared Milvus configuration, continue to [05 — LLM Fallback & Infrastructure](05-llm-fallback-and-infrastructure.md).
