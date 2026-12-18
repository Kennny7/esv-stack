# 03 — Audience & Reviewer Q&A Handbook

Every answer uses the same presenter-friendly format: **Short Answer (15 seconds)** -> **Plain Explanation** -> **Live Proof**.

---

## Category A: Architecture & Independence

### Q1: Why build three separate repositories instead of one monolith?
- **Short answer:** Different teams own QA benchmarking, Postgres safety, and RAG execution — splitting them mirrors the ELK Stack so each service can be deployed, scaled, and reused independently.
- **Plain explanation:** EvalGrid can evaluate *any* LLM app, SchemaPulse can shield *any* PostgreSQL database, and VeriLoop can answer questions over *any* knowledge base with or without the other two attached.
- **Live proof:** Acts 1–3 of `scripts/run_full_demo.py`, plus each service's standalone `pytest` suite (`EvalGrid`: 5, `SchemaPulse`: 8, `VeriLoop`: 27).

### Q2: If one service crashes or goes offline, does the whole stack break?
- **Short answer:** No. Every cross-service HTTP call uses short timeouts and graceful fallbacks.
- **Plain explanation:**
  - If SchemaPulse is unreachable, VeriLoop logs the miss in its thinking trace and falls back to its local knowledge store.
  - If EvalGrid is unreachable, VeriLoop skips async telemetry emission without failing the user request.
  - If the primary LLM endpoint fails, every service automatically walks its ordered `LLM_FALLBACK_ENDPOINTS` chain down to local Ollama or deterministic scoring.
- **Live proof:** Unit tests across all three repos verify offline companions and multi-endpoint LLM failover.

### Q3: How do you avoid port and storage collisions on a single machine?
- **Short answer:** Isolated port blocks (`1xxxx` VeriLoop, `2xxxx` SchemaPulse, `3xxxx` EvalGrid) and separate database schemas/collections.
- **Plain explanation:** In zero-Docker local mode, only API ports `18000`, `28000`, and `38000` are needed (plus `14200`/`24200`/`34200` for Angular UIs).

### Q4: Why is this repo named `esv-stack`?
- **Short answer:** **E**valGrid + **S**chemaPulse + **V**eriLoop — inspired by **ELK Stack** (Elasticsearch, Logstash, Kibana).
- **Plain explanation:** Users looking for one of the tools can install only that repo; users wanting the combined reliability loop start here for diagrams, launch scripts, reset tooling, and the slide deck.

---

## Category B: Postgres, Databases & Vector Stores (SchemaPulse)

### Q5: Why can't an LLM connect directly to production PostgreSQL?
- **Short answer:** Three risks happen immediately: hallucinated column names on cryptic legacy tables, cross-tenant/PII leaks, and heavy un-limited queries locking production Postgres.
- **Plain explanation:** Production schemas often contain abbreviations like `lrit_ddp_regular_mst` and `ch_dpth_m` alongside sensitive columns like `tax_ref_no`. SchemaPulse translates schemas and rewrites SQL *before* execution.
- **Live proof:** Act 2 (`DROP TABLE` blocked) and Act 6 (`tax_ref_no` blocked through VeriLoop).

### Q6: How is multi-tenant isolation enforced?
- **Short answer:** Defense in depth — application-level SQL AST rewriting (`sqlglot`) plus PostgreSQL Row-Level Security (RLS).
- **Plain explanation:** `sqlglot` parses every query tree and injects `WHERE tenant_id = '<tenant>'` and `LIMIT <= 500`. In Postgres Docker mode, `app.current_tenant` is also enforced inside the database engine itself.
- **Live proof:** `POST /tenants/verify-isolation` returns `verdict: PASS`, `leak_detected: false`.

### Q7: Why use PgBouncer, TimescaleDB, YugabyteDB, pgvector, AND Milvus?
- **Short answer:** Each targets a distinct production bottleneck, while local mode replaces all of them automatically with SQLite + cosine vectors for laptops and CI.
- **Plain explanation:**
  - **PgBouncer:** Pools bursts of short AI queries so Postgres stays under `max_connections`.
  - **TimescaleDB:** Time-partitions high-volume EvalGrid scoring traces for fast drift checks.
  - **YugabyteDB:** Distributed PostgreSQL-compatible SQL for fault-tolerant rules and audit archives.
  - **pgvector vs Milvus:** `pgvector` stays inside Postgres for transactional consistency; Milvus scales out to millions of embeddings with HNSW indexing.

### Q8: Why do I see Milvus port `9091` in some docs and `19530` in `.env`?
- **Short answer:** `9091` is the HTTP health/metrics endpoint (`/healthz`); `19530` is the gRPC data port that `pymilvus` connects to.
- **Plain explanation:** One shared Milvus server can serve all three microservices simultaneously using separate collections (`evalgrid_golden_cases`, `schemapulse_dictionary`, `veriloop_knowledge`), saving substantial RAM.

### Q9: How do Zero-Downtime DDL checks protect production databases?
- **Short answer:** SchemaPulse parses `ALTER TABLE` / `CREATE INDEX` statements, blocks table-rewriting locks like `ALTER COLUMN TYPE`, suggests `CONCURRENTLY` for index creation, and applies short `lock_timeout` guards.
- **Live proof:** SchemaPulse UI (`:24200`) -> **Zero-Downtime DDL** -> test a column-type change.

---

## Category C: Retrieval, Hallucination Reduction & Thinking Loop (VeriLoop)

### Q10: How does VeriLoop improve database fetch accuracy?
- **Short answer:** It adapts retrieval parameters dynamically per query instead of using one fixed `top_k` and similarity threshold.
- **Plain explanation:** Short queries (`<= 4` tokens) relax cosine thresholds (`0.45 -> 0.25`), expand `top_k` (`6 -> 14`), and boost BM25 keyword weight. Analytical questions route to `hybrid_plus_sql` for exact aggregations instead of guessing numbers from text chunks.

### Q11: How does VeriLoop stop hallucinations?
- **Short answer:** A sentence-level NLI (Natural Language Inference) claim auditor checks every draft sentence against exact retrieved rows before returning the answer.
- **Plain explanation:** Numbers are comma-normalized (`$1,074,362.10` matches `1074362.10`), named-person entities are verified so unrelated chunks cannot falsely entail claims, and contradictions trigger strict sentence stripping or explicit refusal.
- **Live proof:** Act 3 (`/verify` rejects the false John Hopfield Chemistry claim).

### Q12: What does "Thinking Updation" mean?
- **Short answer:** A stateful LangGraph System-2 retry loop that rewrites failed queries, re-fetches broader evidence, re-audits, and stores the successful rewrite as a persistent rule so future queries pass on Iteration 1.
- **Live proof:** VeriLoop UI (`:14200`) -> **Thinking Trace** accordion and **Rules & Metadata** tab.

---

## Category D: Benchmarking, Multi-LLM Failover & Feedback Loop (EvalGrid)

### Q13: How is EvalGrid's Faithfulness score different from VeriLoop's NLI Auditor?
- **Short answer:** VeriLoop is the real-time bouncer in the request path; EvalGrid is the offline and asynchronous QA lab.
- **Plain explanation:** VeriLoop blocks hallucinations *before* the user reads an answer. EvalGrid receives traces asynchronously via `HTTP 202` so statistical scoring, A/B testing, drift alerts, and dataset generation add zero user-facing latency.

### Q14: How does the ordered multi-endpoint LLM fallback chain work?
- **Short answer:** Every service configures a primary endpoint plus a comma-separated `LLM_FALLBACK_ENDPOINTS` list (`url|model`). Failures trigger automatic failover with a 60-second cooldown on the unhealthy node.
- **Plain explanation:** Each backend is probed dynamically (`/v1/models`, `max_model_len`, llama.cpp `meta.n_ctx`, Ollama `/api/show`). Context windows and chunk sizes adapt automatically, every switch logs `llm.adapted`, and primary API keys are **never** forwarded to backup endpoints.
- **Live proof:** Point `LLM_BASE_URL` at an unreachable port, call `GET /llm/status` (or trigger a query), and watch it fail over seamlessly to the next healthy server.

### Q15: Why do all three services send `reasoning_effort=none` by default?
- **Short answer:** Reasoning-capable models hosted on vLLM and llama.cpp emit `reasoning_content` first; on short structured calls (JSON, SQL, NLI) they can burn the token budget thinking and return an empty `content` string.
- **Plain explanation:** Setting `LLM_REASONING_EFFORT=none` instructs compatible backends to return direct answers immediately — reducing latency by ~5x on short prompts while keeping structured outputs reliable. Models that still emit reasoning tokens first can be placed later in the fallback chain with uncapped `max_tokens`.

### Q16: Why does EvalGrid avoid failing over when `model_override` or `base_url_override` is passed?
- **Short answer:** Scientific integrity in A/B benchmarking.
- **Plain explanation:** If Variant A goes offline during a head-to-head test, silently substituting Variant B would corrupt the leaderboard. Normal traffic fails over for high availability; explicitly pinned A/B runs stay pinned so scores are never misattributed.

### Q17: How does EvalGrid push improvements back to VeriLoop?
- **Short answer:** Through `POST /integrations/veriloop/push-policy` (calling VeriLoop's `POST /integrations/evalgrid/policy`).
- **Plain explanation:** EvalGrid raises `entailment_threshold`, increases `max_thinking_retries`, widens short-query recall, and installs `evalgrid_feedback` rules derived from low-scoring traffic.

---

## Category E: Repeatable Demos, Security & Observability

### Q18: If I run the demo once, why does the second run look slightly different — and how do I reset it?
- **Short answer:** Because the system genuinely persists learned rules, tightened thresholds, schema caches, synthetic edge cases, and telemetry traces.
- **Plain explanation:** Run `./scripts/reset-demo.sh --soft` (or `.\scripts\reset-demo.ps1 -Mode soft`) to clear demo mutations while preserving seeded baseline datasets — or `--hard` to rebuild clean local databases from scratch. See [04 — Repeatable Demo & Reset Guide](04-repeatable-demo-and-reset-guide.md).

### Q19: How is authentication and RBAC handled?
- **Short answer:** `bcrypt` password hashing and `PyJWT` (`HS256`) role-based access control (`admin` vs `viewer`) across all three services.
- **Plain explanation:** Mutating endpoints (policy overrides, LLM config updates, DDL migrations, tenant creation) reject unauthenticated requests with `401` and low-privilege tokens with `403`.

### Q20: How do operators observe what the AI stack is doing in production?
- **Short answer:** Structured JSON logs (`GET /logs` with `llm.adapted` events), Prometheus metrics (`GET /metrics` -> Grafana), plus optional Langfuse tracing and ELK profiles in Docker Compose.
