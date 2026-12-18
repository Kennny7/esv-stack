# ESV Stack Documentation

Welcome to the documentation hub for **ESV Stack** (`EvalGrid` + `SchemaPulse` + `VeriLoop`).

## Recommended Reading Order

| Guide | Best For | What You Learn |
|---|---|---|
| [01 — Visual Architecture & How It Works](01-visual-architecture-and-how-it-works.md) | Everyone (start here) | Modular multi-service design, plain-English mental model, closed-loop diagrams, port map, and standalone vs connected modes. |
| [02 — Live Demo Playbook](02-live-demo-playbook.md) | Presenters & Evaluators | Step-by-step 8-Act walkthrough across terminal runner, Swagger UI, and Angular dashboards. |
| [03 — Audience Q&A Handbook](03-audience-qa-handbook.md) | Presenters & Reviewers | 20 common technical and non-technical questions with 15-second answers and live proofs. |
| [04 — Repeatable Demo & Reset Guide](04-repeatable-demo-and-reset-guide.md) | Repeat Demos & Workshops | Exact state mutations per Act, how to run fresh variations, and soft/hard/Milvus resets. |
| [05 — LLM Fallback & Infrastructure](05-llm-fallback-and-infrastructure.md) | Engineers & Operators | Ordered `LLM_FALLBACK_ENDPOINTS`, vLLM vs llama.cpp vs Ollama, `reasoning_effort=none`, and shared Milvus setup. |

## Companion Microservice Repositories

| Service | Icon | GitHub Repository | Default API | Default UI |
|---|---|---|---|---|
| **EvalGrid** | <img src="../assets/evalgrid-icon.svg" width="20" height="20" align="absmiddle" alt="EvalGrid" /> | https://github.com/Kennny7/evalgrid | `http://127.0.0.1:38000/docs` | `http://localhost:34200` |
| **SchemaPulse** | <img src="../assets/schemapulse-icon.svg" width="20" height="20" align="absmiddle" alt="SchemaPulse" /> | https://github.com/Kennny7/schemapulse | `http://127.0.0.1:28000/docs` | `http://localhost:24200` |
| **VeriLoop** | <img src="../assets/veriloop-icon.svg" width="20" height="20" align="absmiddle" alt="VeriLoop" /> | https://github.com/Kennny7/veriloop | `http://127.0.0.1:18000/docs` | `http://localhost:14200` |

## Printable & Slide Assets

- Visual Guide (HTML): [../presentation/esv_stack_guide.html](../presentation/esv_stack_guide.html)
- Visual Guide (PDF): [../presentation/esv_stack_guide.pdf](../presentation/esv_stack_guide.pdf)
- Slide Deck (PPTX): [../presentation/esv_stack_deck.pptx](../presentation/esv_stack_deck.pptx)
