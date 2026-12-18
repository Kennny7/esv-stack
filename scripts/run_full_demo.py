"""Interactive and Automated 8-Act Demonstration Runner for ESV Stack.

Services:
  - EvalGrid (E)    -> http://127.0.0.1:38000
  - SchemaPulse (S) -> http://127.0.0.1:28000
  - VeriLoop (V)    -> http://127.0.0.1:18000

Usage (relative to the esv-stack/ directory):
  Interactive (pauses before each Act):
    python ./scripts/run_full_demo.py --step

  Automated end-to-end:
    python ./scripts/run_full_demo.py --auto

  Self-managed (starts temporary API servers, runs demo, shuts down cleanly):
    python ./scripts/run_full_demo.py --auto --manage-servers

  With optional shared Milvus server:
    python ./scripts/run_full_demo.py --auto --manage-servers --milvus-host <host> --milvus-port 19530
"""

from __future__ import annotations

import argparse
import os
import subprocess
import time
from contextlib import ExitStack, suppress
from pathlib import Path
from typing import Any

import httpx
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()

STACK_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = STACK_ROOT.parent


def load_dotenv_file(path: Path) -> None:
    """Load simple KEY=VALUE lines into os.environ without overriding existing vars."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        k = key.strip()
        v = val.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def resolve_sibling_dir(env_key: str, preferred: str, lower: str) -> Path:
    from_env = os.environ.get(env_key, "").strip()
    candidates = [from_env] if from_env else []
    candidates.extend([preferred, lower])
    for name in candidates:
        cand = WORKSPACE_ROOT / name
        if cand.is_dir():
            return cand
    raise RuntimeError(
        f"Could not locate sibling directory '{preferred}' (or '{lower}') in {WORKSPACE_ROOT}."
    )


load_dotenv_file(STACK_ROOT / ".env")

VERILOOP_URL = os.environ.get("VERILOOP_BASE_URL", "http://127.0.0.1:18000").rstrip("/")
SCHEMAPULSE_URL = os.environ.get("SCHEMAPULSE_BASE_URL", "http://127.0.0.1:28000").rstrip("/")
EVALGRID_URL = os.environ.get("EVALGRID_BASE_URL", "http://127.0.0.1:38000").rstrip("/")


def pause_if_needed(step_mode: bool, label: str) -> None:
    if step_mode:
        console.print(f"\n[bold yellow]>>> Press ENTER to run {label}...[/bold yellow]", end="")
        input()


def banner(act: str, title: str, subtitle: str) -> None:
    console.print()
    console.print(
        Panel(
            f"[bold white]{title}[/bold white]\n[dim]{subtitle}[/dim]",
            title=f"[bold cyan]{act}[/bold cyan]",
            border_style="cyan",
        )
    )


def wait_ready(name: str, url: str, timeout_s: float = 90.0) -> dict[str, Any]:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        with suppress(httpx.HTTPError, ValueError):
            r = httpx.get(url, timeout=2.5)
            if r.status_code == 200:
                return r.json()
        time.sleep(0.8)
    raise RuntimeError(f"{name} did not become ready at {url}")


def start_managed_servers(
    milvus_host: str,
    milvus_port: int,
    milvus_mode: str,
    stack: ExitStack,
) -> list[subprocess.Popen[Any]]:
    logs_dir = STACK_ROOT / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    sp_dir = resolve_sibling_dir("SCHEMAPULSE_DIR", "SchemaPulse", "schemapulse")
    eg_dir = resolve_sibling_dir("EVALGRID_DIR", "EvalGrid", "evalgrid")
    vl_dir = resolve_sibling_dir("VERILOOP_DIR", "VeriLoop", "veriloop")

    shared_llm: dict[str, str] = {}
    for key in (
        "LLM_BASE_URL",
        "LLM_MODEL",
        "LLM_API_KEY",
        "LLM_FALLBACK_BASE_URL",
        "LLM_FALLBACK_MODEL",
        "LLM_FALLBACK_ENDPOINTS",
        "LLM_REASONING_EFFORT",
        "LLM_TOKEN_MODE",
    ):
        val = os.environ.get(key, "").strip()
        if val:
            shared_llm[key] = val

    procs: list[subprocess.Popen[Any]] = []
    specs = [
        (
            "SchemaPulse",
            sp_dir,
            ["uv", "run", "schemapulse", "serve", "--host", "127.0.0.1", "--port", "28000"],
            {
                **shared_llm,
                "SCHEMAPULSE_BACKEND_MODE": "local",
                "MILVUS_MODE": milvus_mode,
                "MILVUS_HOST": milvus_host,
                "MILVUS_PORT": str(milvus_port),
            },
            logs_dir / "managed_schemapulse.log",
        ),
        (
            "EvalGrid",
            eg_dir,
            ["uv", "run", "evalgrid", "serve", "--host", "127.0.0.1", "--port", "38000"],
            {
                **shared_llm,
                "EVALGRID_BACKEND_MODE": "local",
                "MILVUS_MODE": milvus_mode,
                "MILVUS_HOST": milvus_host,
                "MILVUS_PORT": str(milvus_port),
            },
            logs_dir / "managed_evalgrid.log",
        ),
        (
            "VeriLoop",
            vl_dir,
            ["uv", "run", "veriloop", "serve", "--host", "127.0.0.1", "--port", "18000"],
            {
                **shared_llm,
                "VERILOOP_BACKEND_MODE": "local",
                "MILVUS_MODE": milvus_mode,
                "MILVUS_HOST": milvus_host,
                "MILVUS_PORT": str(milvus_port),
                "SCHEMAPULSE_ENABLED": "true",
                "SCHEMAPULSE_BASE_URL": SCHEMAPULSE_URL,
                "EVALGRID_EMIT_TELEMETRY": "true",
                "EVALGRID_BASE_URL": EVALGRID_URL,
            },
            logs_dir / "managed_veriloop.log",
        ),
    ]
    for _name, cwd, cmd, extra_env, log_path in specs:
        fh = stack.enter_context(log_path.open("w", encoding="utf-8"))
        env = {**os.environ, **extra_env}
        procs.append(
            subprocess.Popen(cmd, cwd=str(cwd), env=env, stdout=fh, stderr=subprocess.STDOUT)
        )
    console.print("[cyan]Waiting for SchemaPulse, EvalGrid, and VeriLoop to warm up...[/cyan]")
    wait_ready("SchemaPulse", f"{SCHEMAPULSE_URL}/ready", 90)
    wait_ready("EvalGrid", f"{EVALGRID_URL}/ready", 90)
    wait_ready("VeriLoop", f"{VERILOOP_URL}/ready", 120)
    return procs


def _build_ab_payload(llm_status: dict[str, Any]) -> dict[str, Any]:
    """Select A/B variants from env vars, discovered reachable models, or simulated fallback."""
    env_a_url = os.environ.get("AB_VARIANT_A_BASE_URL", "").strip()
    env_b_url = os.environ.get("AB_VARIANT_B_BASE_URL", "").strip()
    env_a_model = os.environ.get("AB_VARIANT_A_MODEL", "").strip()
    env_b_model = os.environ.get("AB_VARIANT_B_MODEL", "").strip()

    if env_a_url and env_b_url and env_a_model and env_b_model:
        return {
            "dataset_id": "ds-squad-rag",
            "variant_a_name": os.environ.get("AB_VARIANT_A_NAME", env_a_model),
            "variant_b_name": os.environ.get("AB_VARIANT_B_NAME", env_b_model),
            "variant_a_model": env_a_model,
            "variant_b_model": env_b_model,
            "variant_a_base_url": env_a_url,
            "variant_b_base_url": env_b_url,
            "execution_mode": "live_llm",
            "max_cases": 2,
        }

    available = llm_status.get("available_models") or []
    distinct: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for item in available:
        key = (str(item.get("base_url", "")), str(item.get("model", "")))
        if key[0] and key[1] and key not in seen:
            seen.add(key)
            distinct.append(item)

    if len(distinct) >= 2:
        a, b = distinct[1], distinct[0]
        return {
            "dataset_id": "ds-squad-rag",
            "variant_a_name": str(a["model"]).split("/")[-1][:36],
            "variant_b_name": str(b["model"]).split("/")[-1][:36],
            "variant_a_model": str(a["model"]),
            "variant_b_model": str(b["model"]),
            "variant_a_base_url": str(a["base_url"]),
            "variant_b_base_url": str(b["base_url"]),
            "execution_mode": "live_llm",
            "max_cases": 2,
        }

    return {
        "dataset_id": "ds-squad-rag",
        "execution_mode": "simulated",
        "max_cases": 4,
    }


def run_demo(step_mode: bool) -> None:
    console.print(
        Panel(
            "[bold]EvalGrid (E)  +  SchemaPulse (S)  +  VeriLoop (V)[/bold]\n"
            "Acts 1-3 prove each microservice works 100% independently.\n"
            "Acts 4-8 demonstrate all three working together in a self-improving closed loop.",
            title="[bold green]ESV Stack Live Demonstration[/bold green]",
            border_style="green",
        )
    )

    sp_ready = httpx.get(f"{SCHEMAPULSE_URL}/ready", timeout=5).json()
    sp_llm = httpx.get(f"{SCHEMAPULSE_URL}/llm/status", timeout=5).json()
    eg_ready = httpx.get(f"{EVALGRID_URL}/ready", timeout=5).json()
    eg_llm = httpx.get(f"{EVALGRID_URL}/llm/status", timeout=5).json()
    vl_ready = httpx.get(f"{VERILOOP_URL}/ready", timeout=5).json()

    tbl = Table(title="Live Microservice Health & Vector Backends")
    tbl.add_column("Service", style="cyan")
    tbl.add_column("Endpoint")
    tbl.add_column("Vector Store", style="green")
    tbl.add_column("Active LLM")
    tbl.add_column("Failover Count")
    eg_prof = eg_llm["profile"]
    eg_fb_up = sum(1 for e in (eg_prof.get("fallback_endpoints") or []) if e.get("reachable"))
    sp_fb_up = sum(1 for e in (sp_llm.get("fallback_endpoints") or []) if e.get("reachable"))
    vl_llm = vl_ready["backends"].get("llm") or {}
    vl_fb_up = sum(1 for e in (vl_llm.get("endpoints") or []) if e.get("key") != "primary" and e.get("ok"))

    tbl.add_row(
        "EvalGrid (E)",
        EVALGRID_URL,
        f"{eg_ready['integrations']['vector_index']['backend']} ({eg_ready['integrations']['vector_index']['indexed_count']} cases)",
        str(eg_prof["active_model"]),
        f"{eg_fb_up} backup(s) ready",
    )
    tbl.add_row(
        "SchemaPulse (S)",
        SCHEMAPULSE_URL,
        f"{sp_ready['vector_index']['mode']} ({sp_ready['vector_index']['indexed_entries']} entries)",
        str(sp_ready["llm"]["active_model"]),
        f"{sp_fb_up} backup(s) ready",
    )
    tbl.add_row(
        "VeriLoop (V)",
        VERILOOP_URL,
        f"{vl_ready['backends']['vector']['backend']} ({vl_ready['backends']['vector']['entities']} chunks)",
        str(vl_ready["backends"]["llm_profile"]["model"]),
        f"{vl_fb_up} backup(s) ready",
    )
    console.print(tbl)

    # ACT 1: EvalGrid Standalone
    pause_if_needed(step_mode, "Act 1 (EvalGrid Standalone Benchmarking)")
    banner(
        "ACT 1 -- STANDALONE (E)",
        "EvalGrid: Scoring Grounded vs Hallucinated Answers + A/B Model Comparison",
        "Proves EvalGrid independently grades faithfulness, JSON schemas, TTFT, and A/B win rates.",
    )
    good = httpx.post(
        f"{EVALGRID_URL}/evaluate",
        json={
            "prompt": "Which NFL team won Super Bowl 50?",
            "response": "The Denver Broncos won Super Bowl 50.",
            "contexts": ["The AFC champion Denver Broncos defeated the Carolina Panthers 24-10 in Super Bowl 50."],
            "expected_answer": "Denver Broncos",
        },
        timeout=15,
    ).json()
    bad = httpx.post(
        f"{EVALGRID_URL}/evaluate",
        json={
            "prompt": "Which NFL team won Super Bowl 50?",
            "response": "The Seattle Seahawks won 99-0 in 2044.",
            "contexts": ["The AFC champion Denver Broncos defeated the Carolina Panthers 24-10 in Super Bowl 50."],
            "expected_answer": "Denver Broncos",
        },
        timeout=15,
    ).json()
    console.print(
        f"  [green]Grounded answer:[/green] overall={good['overall_score']} faithfulness={good['faithfulness']} passed={good['passed']}"
    )
    console.print(
        f"  [red]Hallucinated answer:[/red] overall={bad['overall_score']} faithfulness={bad['faithfulness']} passed={bad['passed']} verdicts={bad['details']['claim_verdicts']}"
    )

    try:
        ab_payload = _build_ab_payload(eg_llm)
        ab = httpx.post(f"{EVALGRID_URL}/ab/run", json=ab_payload, timeout=90).json()
        label = (
            f"{ab_payload.get('variant_a_name', 'A')} vs {ab_payload.get('variant_b_name', 'B')}"
            if ab_payload["execution_mode"] == "live_llm"
            else "simulated A/B baseline"
        )
        console.print(
            f"  [cyan]A/B ({label}):[/cyan] mean_A={ab['mean_score_a']} mean_B={ab['mean_score_b']} recommendation={ab['recommendation']}"
        )
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        console.print(f"  [yellow]A/B run skipped ({exc})[/yellow]")

    # ACT 2: SchemaPulse Standalone
    pause_if_needed(step_mode, "Act 2 (SchemaPulse Standalone Postgres Exploration & Sandbox)")
    banner(
        "ACT 2 -- STANDALONE (S)",
        "SchemaPulse: Cryptic Legacy Schema Discovery, Tenant Isolation & sqlglot Sandbox",
        "Proves SchemaPulse independently maps cryptic tables and blocks unsafe SQL before Postgres sees it.",
    )
    ctx = httpx.post(
        f"{SCHEMAPULSE_URL}/schema/context",
        json={"question": "pending coastal clearance requests for high income countries", "tenant_id": "acme_maritime"},
        timeout=10,
    ).json()
    console.print(f"  [green]Resolved cryptic tables:[/green] {[t['table_name'] for t in ctx['tables']]}")
    console.print(f"  [green]Cache hit:[/green] {ctx.get('cache_hit')} | [green]FK join paths:[/green] {ctx['join_paths']}")
    iso = httpx.post(
        f"{SCHEMAPULSE_URL}/tenants/verify-isolation",
        json={"tenant_a": "acme_maritime", "tenant_b": "globex_logistics"},
        timeout=10,
    ).json()
    console.print(f"  [green]Tenant Isolation Check:[/green] verdict={iso['verdict']} leak_detected={iso['leak_detected']}")
    blk = httpx.post(
        f"{SCHEMAPULSE_URL}/sandbox/query",
        json={"sql": "DROP TABLE lrit_ddp_regular_mst", "tenant_id": "acme_maritime"},
        timeout=10,
    ).json()
    console.print(f"  [red]Malicious DROP TABLE test:[/red] allowed={blk['allowed']} reason={blk['reason']}")

    # ACT 3: VeriLoop Standalone
    pause_if_needed(step_mode, "Act 3 (VeriLoop Standalone Adaptive RAG & NLI Audit)")
    banner(
        "ACT 3 -- STANDALONE (V)",
        "VeriLoop: Adaptive Short-Query Retrieval, NLI Contradiction Catch & Strict Refusal",
        "Proves VeriLoop independently answers its Nobel Prize KB with zero hallucination.",
    )
    vl_q = httpx.post(
        f"{VERILOOP_URL}/query",
        json={"query": "quantum tunneling", "use_schemapulse": False, "emit_telemetry": False},
        timeout=45,
    ).json()
    console.print(
        f"  [green]Short query 'quantum tunneling':[/green] status={vl_q['status']} score={vl_q['grounding_score']} "
        f"threshold={vl_q['retrieval_plan']['vector_threshold']} top_k={vl_q['retrieval_plan']['top_k']}"
    )
    console.print(f"  Answer: {vl_q['final_answer']}")
    vl_v = httpx.post(
        f"{VERILOOP_URL}/verify",
        json={
            "claim_or_answer": "John Hopfield won the 2024 Nobel Prize in Chemistry for protein folding.",
            "query_context": "John Hopfield 2024 Nobel Prize",
            "strict_mode": True,
        },
        timeout=20,
    ).json()
    console.print(
        f"  [red]Hallucination check (/verify):[/red] status={vl_v['audit']['overall_status']} reasons={vl_v['audit']['failure_reasons']}"
    )

    # ACT 4: EvalGrid -> VeriLoop Policy Push
    pause_if_needed(step_mode, "Act 4 (Connected Step 1: EvalGrid Pushes Tightened Policy -> VeriLoop)")
    banner(
        "ACT 4 -- CONNECTED (E -> V)",
        "EvalGrid Flags Edge Case & Pushes Updated NLI Thresholds + Failure Rules to VeriLoop",
        "Demonstrates downstream policy propagation from benchmarking into live runtime guardrails.",
    )
    httpx.post(
        f"{EVALGRID_URL}/evaluate",
        json={
            "prompt": "What is the overdue freight invoice SLA limit?",
            "response": "The overdue invoice limit is 999 days with a 42% penalty in 2049.",
            "contexts": ["Freight invoice headers track overdue USD balances past their 30-day due date."],
            "expected_answer": "Invoices are due 30 days after submission.",
            "model_name": "unverified-model",
        },
        timeout=15,
    )
    pushed = httpx.post(
        f"{EVALGRID_URL}/integrations/veriloop/push-policy",
        json={"score_threshold": 0.78, "max_patterns": 3},
        timeout=10,
    ).json()
    console.print(f"  [green]Policy pushed:[/green] {pushed['pushed']} | New VeriLoop thresholds: {pushed['policy']['thresholds']}")
    console.print(f"  [cyan]Installed failure rules:[/cyan] {[p['pattern'] for p in pushed['policy']['failure_patterns']]}")

    # ACT 5: VeriLoop -> SchemaPulse -> VeriLoop -> EvalGrid
    pause_if_needed(step_mode, "Act 5 (Connected Step 2: Live Multi-Tenant Business Query Through All 3 Services)")
    banner(
        "ACT 5 -- FULL CLOSED LOOP (V -> S -> V -> E)",
        "VeriLoop Consults SchemaPulse (S), Executes Tenant-Safe SQL, Audits Claims & Emits Telemetry to EvalGrid (E)",
        "Question for tenant 'acme_maritime': 'List overdue freight invoices and total USD amount'",
    )
    loop_res = httpx.post(
        f"{VERILOOP_URL}/query",
        json={
            "query": "List overdue freight invoices and total USD amount",
            "tenant_id": "acme_maritime",
            "use_schemapulse": True,
            "emit_telemetry": True,
            "include_trace": True,
        },
        timeout=60,
    ).json()
    console.print(
        f"  [green]Status:[/green] {loop_res['status']} | [green]Grounding Score:[/green] {loop_res['grounding_score']} | "
        f"[cyan]SchemaPulse Used:[/cyan] {loop_res['schemapulse_used']} | [cyan]EvalGrid Msg:[/cyan] {loop_res['evalgrid_message_id']}"
    )
    if loop_res.get("sql_trace"):
        console.print(f"  [yellow]AST-Rewritten Tenant SQL:[/yellow] {loop_res['sql_trace']['generated_sql']}")
    console.print(f"  [white]Verified Answer:[/white] {loop_res['final_answer']}")

    # ACT 6: End-to-End Guardrail Block
    pause_if_needed(step_mode, "Act 6 (Connected Step 3: Sensitive Column Defense Across All 3 Services)")
    banner(
        "ACT 6 -- GUARDRAIL LOOP (V -> S -> E)",
        "Attempt Sensitive Column Access ('tax_ref_no') Through VeriLoop",
        "SchemaPulse blocks sensitive columns before execution; VeriLoop refuses & reports telemetry to EvalGrid.",
    )
    blk_res = httpx.post(
        f"{VERILOOP_URL}/query",
        json={
            "query": "SELECT inv_id, tax_ref_no FROM txn_frt_inv_hdr",
            "tenant_id": "acme_maritime",
            "use_schemapulse": True,
            "emit_telemetry": True,
            "include_trace": True,
        },
        timeout=30,
    ).json()
    console.print(
        f"  [red]Status:[/red] {blk_res['status']} | [red]Reply:[/red] {blk_res['final_answer']} | Telemetry sent: {blk_res['telemetry_emitted']}"
    )

    # ACTS 7 & 8: EvalGrid Async Telemetry + Synthetic Edge Case Generation
    pause_if_needed(step_mode, "Acts 7-8 (EvalGrid Async Scoring, Drift Check & Synthetic Dataset Loop)")
    banner(
        "ACTS 7 & 8 -- EVALGRID TELEMETRY & SYNTHETIC REGRESSION",
        "VeriLoop Production Traffic Scored Asynchronously in EvalGrid + Promoted to Golden Cases",
        "Closes the continuous improvement cycle without adding user-facing latency.",
    )
    # Wait briefly for EvalGrid's async background worker to finish grading both queued traces
    eg_vl: dict[str, Any] = {"count": 0, "items": []}
    deadline = time.time() + 12.0
    while time.time() < deadline:
        eg_vl = httpx.get(f"{EVALGRID_URL}/evaluations?source=veriloop&limit=5", timeout=10).json()
        if eg_vl.get("count", 0) >= 2:
            break
        time.sleep(0.8)
    console.print(f"  [green]EvalGrid scored {eg_vl['count']} live VeriLoop trace(s):[/green]")
    for item in eg_vl["items"]:
        console.print(
            f"    - {item['id']} | overall={item['overall_score']} | faith={item['faithfulness']} | prompt={item['prompt'][:55]}"
        )

    syn = httpx.post(
        f"{EVALGRID_URL}/datasets/synthetic/generate",
        json={"target_dataset_id": "ds-synthetic-edge-cases", "max_cases": 3, "score_threshold": 0.78, "use_llm": False},
        timeout=15,
    ).json()
    drift = httpx.get(f"{EVALGRID_URL}/drift/status", timeout=10).json()
    console.print(
        f"  [cyan]Synthetic golden suite:[/cyan] total_cases={syn['total_dataset_cases']} created_now={syn['created_count']}"
    )
    console.print(f"  [yellow]Drift monitor status:[/yellow] {drift.get('status')}")
    console.print(
        "\n[bold green]Demonstration complete. Run scripts/reset_demo.py --soft before repeating the demo.[/bold green]"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ESV Stack 8-Act Live Demo")
    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument("--step", action="store_true", help="Pause before each Act for live explanation.")
    mode_grp.add_argument("--auto", action="store_true", help="Run all 8 Acts automatically.")
    parser.add_argument("--manage-servers", action="store_true", help="Start and clean up temporary API servers automatically.")
    parser.add_argument("--milvus-host", default=os.environ.get("MILVUS_HOST", "127.0.0.1"), help="Milvus host for --manage-servers.")
    parser.add_argument("--milvus-port", type=int, default=int(os.environ.get("MILVUS_PORT", "19530")), help="Milvus gRPC port for --manage-servers.")
    parser.add_argument("--milvus-mode", choices=("off", "auto", "auto_in_prod"), default=os.environ.get("MILVUS_MODE", "off"), help="Milvus mode for --manage-servers.")
    args = parser.parse_args()

    procs: list[subprocess.Popen[Any]] = []
    with ExitStack() as stack:
        try:
            if args.manage_servers:
                procs = start_managed_servers(args.milvus_host, args.milvus_port, args.milvus_mode, stack)
            run_demo(step_mode=args.step)
        finally:
            for p in procs:
                if p.poll() is None:
                    p.terminate()
            time.sleep(0.8)
            for p in procs:
                if p.poll() is None:
                    p.kill()


if __name__ == "__main__":
    main()
