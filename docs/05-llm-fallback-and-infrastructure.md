# 05 — Multi-Endpoint LLM Fallback & Infrastructure Guide

All three ESV Stack microservices share the same production-grade OpenAI-compatible gateway pattern. Point them at **vLLM**, **llama.cpp**, **Ollama**, **LM Studio**, **SGLang**, or **OpenAI** — and chain multiple backups together so an offline GPU node never takes down your app or demo.

---

## 1. Ordered Multi-Endpoint Failover (`LLM_FALLBACK_ENDPOINTS`)

Configure one primary endpoint plus an ordered comma-separated list of `base_url|model` fallbacks inside each service's `.env` (or inside `esv-stack/.env` when using `start-demo`):

```env
LLM_PROVIDER=openai
LLM_BASE_URL=http://primary-vllm:8000/v1
LLM_MODEL=<exact-served-model-id>
LLM_API_KEY=<optional-key-for-primary-only>
LLM_REASONING_EFFORT=none
LLM_TOKEN_MODE=auto

# Tried strictly in order if primary fails, times out, or returns empty content
LLM_FALLBACK_ENDPOINTS=http://backup-node-1:8080/v1|google/gemma-4-26B-A4B-it-qat-q4_0-gguf,http://backup-node-2:8080/v1|qwen3.6-35b,http://127.0.0.1:11434/v1|qwen2.5:7b

# Final single fallback (automatically appended if not already in LLM_FALLBACK_ENDPOINTS)
LLM_FALLBACK_BASE_URL=http://127.0.0.1:11434/v1
LLM_FALLBACK_MODEL=qwen2.5:7b
```

### Key Production Guarantees

1. **Startup & mid-request failover:** Probes endpoints at startup AND fails over mid-request on connection errors, HTTP 5xx, timeouts, or empty completions.
2. **60-second cooldown circuit breaker:** Unhealthy nodes are skipped for 60 seconds so repeated user requests stay fast instead of hanging on a dead socket.
3. **API key isolation:** `LLM_API_KEY` is sent **only** to `LLM_BASE_URL` — never forwarded to secondary or local fallback servers.
4. **Benchmark integrity (EvalGrid):** Calls that explicitly pass `model_override` or `base_url_override` (such as A/B head-to-head runs) stay pinned to the requested endpoint so scores are never misattributed to a fallback model.
5. **Auditable logs:** Every switch logs an `llm.adapted` event capturing old/new endpoint, model, detected context window, chunk size, and reason.
6. **Zero-crash offline mode:** If every LLM endpoint is unreachable, all three services drop gracefully to deterministic scoring, schema search, and lexical NLI fallbacks.

---

## 2. Backend Comparison: vLLM vs llama.cpp vs Ollama

| Backend | Typical `/v1/models` Fields | Model ID Tip | Notes |
|---|---|---|---|
| **vLLM** | `owned_by: "vllm"`, `max_model_len`, `root` | Use the **exact `id`**, not `root` (for example, a server may serve `id: "qwen38"` while `root` shows the Hugging Face repo name). | Fastest batched throughput; OpenAI-compatible routes at `/v1/*`. |
| **llama.cpp** | `owned_by: "llamacpp"`, `meta.n_ctx`, `n_params` | Copy the exact `id` reported by `GET /v1/models`. | Great for quantized MoE / GGUF models with large context windows (128K–655K). |
| **Ollama** | `/v1/models` + native `/api/show` | Tag name such as `qwen2.5:7b` or `nomic-embed-text:latest`. | Easiest local offline fallback for both chat and 768-dim embeddings. |

### Recommended Failover Ordering Strategy

Order your chain by **reliability and instruction-following first**, then **speed/quantization**, then **specialized/heavy-reasoning models**, and finally **local Ollama**:

1. **Primary:** Fast, FP8/high-precision instruction-following model served on vLLM (strong SQL, JSON, and NLI accuracy).
2. **Fallback 1:** High-context Q4/QAT model on llama.cpp (262K context, balanced reasoning and instruction following).
3. **Fallback 2:** Fast MoE model (great speed; VeriLoop's NLI auditor catches occasional quantization slips).
4. **Fallback 3:** Agentic/long-context reasoning model (note: models that emit `reasoning_content` even with `reasoning_effort=none` belong later in the chain and benefit from `LLM_TOKEN_MODE=unlimited`).
5. **Fallback 4:** Lightweight smaller-quant backup model.
6. **Fallback 5:** Local Ollama on `127.0.0.1:11434/v1` so demos continue working offline on a laptop.

---

## 3. Handling `reasoning_effort`

Modern reasoning models served via vLLM or llama.cpp emit `reasoning_content` before `content`. On short structured calls (`SQL`, `NLI`, `JSON`), a small `max_tokens` cap can be exhausted by thinking tokens, leaving `content` empty.

- All three services send `"reasoning_effort": "none"` by default (controlled by `LLM_REASONING_EFFORT`).
- Set `LLM_REASONING_EFFORT=` (blank) only if a specific provider rejects that field.
- Set `LLM_TOKEN_MODE=auto` or `unlimited` for models that still emit reasoning tokens before answering.

---

## 4. Verifying Your Endpoints Quickly

**PowerShell:**

```powershell
Invoke-RestMethod http://<host>:8000/v1/models | ConvertTo-Json -Depth 4
Invoke-RestMethod http://<host>:8080/v1/models | ConvertTo-Json -Depth 4
Invoke-RestMethod http://127.0.0.1:11434/api/tags | ConvertTo-Json -Depth 3
```

**Bash (`curl` + `jq`):**

```bash
curl -s http://<host>:8000/v1/models | jq '.data[] | {id, root, owned_by, max_model_len}'
curl -s http://<host>:8080/v1/models | jq '.data[] | {id, owned_by, n_ctx: .meta.n_ctx}'
curl -s http://127.0.0.1:11434/api/tags | jq '.models[].name'
```

---

## 5. Optional Shared Milvus Vector Database

Running three separate Docker Milvus + etcd + MinIO clusters takes significant RAM. You can point all three services at **one** Milvus server (local Docker or LAN) while keeping collections isolated:

| Port | Protocol | Purpose |
|---|---|---|
| `9091` | HTTP | Health check (`GET http://<milvus-host>:9091/healthz`) |
| `19530` | gRPC | Data & vector search port used by `pymilvus` (`MILVUS_PORT=19530`) |

Collections created automatically (one per service):
- `evalgrid_golden_cases`
- `schemapulse_dictionary`
- `veriloop_knowledge`

`MILVUS_MODE` options:
- `off`: Always use built-in local NumPy cosine index.
- `auto`: Attempt `MILVUS_HOST:MILVUS_PORT` even in `local` mode; fall back gracefully to local cosine if unreachable.
- `auto_in_prod` (default): Connect only when running in `production` mode.
