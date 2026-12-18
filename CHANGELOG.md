# Changelog

All notable changes to **ESV Stack** (`esv-stack`) are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-18

### Added
- Rebranded and restructured the integrated demonstration kit into **ESV Stack** (`esv-stack`), an ELK-stack-style umbrella repository connecting **EvalGrid**, **SchemaPulse**, and **VeriLoop**.
- Custom minimalist SVG branding: hero banner, stack icon, individual service icons (`EvalGrid`, `SchemaPulse`, `VeriLoop`), and offline-safe clickable navigation badges.
- Zero-emoji, portable documentation with expandable `<details>` Mermaid flowcharts, sequence diagrams, block diagrams, and workspace directory trees:
  - `docs/index.md`
  - `docs/01-visual-architecture-and-how-it-works.md`
  - `docs/02-live-demo-playbook.md`
  - `docs/03-audience-qa-handbook.md`
  - `docs/04-repeatable-demo-and-reset-guide.md`
  - `docs/05-llm-fallback-and-infrastructure.md`
- Cross-platform, path-agnostic automation scripts (PowerShell and Bash):
  - `clone-stack.ps1` / `clone-stack.sh`
  - `start-demo.ps1` / `start-demo.sh`
  - `stop-demo.ps1` / `stop-demo.sh`
  - `reset-demo.ps1` / `reset-demo.sh` + `reset_demo.py` (`--soft`, `--hard`, `--milvus`)
  - `run_full_demo.py` (supports `--step`, `--auto`, `--manage-servers`, `--milvus-host`, env-driven A/B pairs)
- Documented ordered multi-endpoint LLM failover chain (`LLM_FALLBACK_ENDPOINTS`) across vLLM, llama.cpp, and Ollama backends with API key isolation and `reasoning_effort=none` compatibility.
- Open-source repository essentials: MIT `LICENSE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `.env.example`, `.gitignore`, GitHub Issue/PR templates, and CI hygiene workflow.
- Regenerated clean visual guide (`presentation/esv_stack_guide.html`, `presentation/esv_stack_guide.pdf`) and 14-slide presentation deck (`presentation/esv_stack_deck.pptx`).
