# Contributing to ESV Stack

Thank you for your interest in contributing to **ESV Stack** (`esv-stack`), the umbrella integration, architecture, and live demonstration repository for **EvalGrid**, **SchemaPulse**, and **VeriLoop**.

## Where to Open Changes

Because ESV Stack follows a modular multi-repository design (similar to the ELK Stack), choose the repository that owns the change:

| Change Type | Target Repository |
|---|---|
| Scoring metrics, A/B testing, drift alerts, policy advisor, EvalGrid UI | https://github.com/Kennny7/evalgrid |
| Postgres/pgvector catalog, `sqlglot` sandbox, RLS, DDL checks, SchemaPulse UI | https://github.com/Kennny7/schemapulse |
| Adaptive retrieval, NLI claim auditor, LangGraph thinking loop, VeriLoop UI | https://github.com/Kennny7/veriloop |
| Cross-service demo runner, reset scripts, architecture diagrams, Q&A, branding, stack docs | This repository (`esv-stack`) |

## Contribution Workflow

1. Fork this repository and create a topic branch from `main` (for example `docs/add-docker-walkthrough` or `fix/reset-script-flags`).
2. Keep documentation and scripts **portable**:
   - Never commit hardcoded local filesystem paths (such as personal home directories).
   - Never commit private LAN IP addresses, API keys, passwords, or `.env` files.
   - Keep **zero emojis** in markdown, SVG assets, scripts, and comments to match the sibling repositories.
3. Make sure your changes work across both PowerShell and Bash where applicable.
4. Run the local sanity checks before opening a pull request:

```bash
python -m py_compile scripts/run_full_demo.py scripts/reset_demo.py
```

If you have `ruff` installed:

```bash
ruff check scripts
```

5. Test your change end-to-end against the sibling repositories cloned side-by-side in the same parent folder, verify the reset workflow (`python scripts/reset_demo.py --soft`), and open a pull request using the repository template.

## Reporting Bugs and Requesting Features

Use the GitHub Issue templates in `.github/ISSUE_TEMPLATE/` and include:
- Operating system and shell (Windows PowerShell, Linux Bash, macOS zsh)
- Python / `uv` versions
- Whether you ran in `local` or `production` mode and whether Milvus was enabled
- Exact command executed and trimmed error output (with any secrets or private hosts redacted)

## Code of Conduct

By participating in this project, you agree to abide by the [Code of Conduct](CODE_OF_CONDUCT.md).
