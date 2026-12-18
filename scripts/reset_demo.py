"""Repeatable Demo Reset Utility for ESV Stack.

Modes:
  --soft     Remove demo-created mutations from local SQLite DBs & local_objects while
             keeping all downloaded/seeded baseline datasets intact. (Fast: ~1-2s)
  --hard     Stop running demo processes, delete local SQLite DBs and local_objects/,
             and re-run `seed` in EvalGrid, SchemaPulse, and VeriLoop.
  --milvus   Also drop the three ESV Stack Milvus collections (evalgrid_golden_cases,
             schemapulse_dictionary, veriloop_knowledge) on the target Milvus server.
  --dry-run  Show what would be deleted/modified without making any changes.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import suppress
from pathlib import Path
from typing import Any

STACK_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = STACK_ROOT.parent


def load_dotenv_file(path: Path) -> None:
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


def resolve_sibling_dir(env_key: str, preferred: str, lower: str) -> Path | None:
    from_env = os.environ.get(env_key, "").strip()
    candidates = [from_env] if from_env else []
    candidates.extend([preferred, lower])
    for name in candidates:
        cand = WORKSPACE_ROOT / name
        if cand.is_dir():
            return cand
    return None


def _table_exists(con: sqlite3.Connection, table: str) -> bool:
    row = con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    return row is not None


def _col_exists(con: sqlite3.Connection, table: str, col: str) -> bool:
    if not _table_exists(con, table):
        return False
    return any(r[1] == col for r in con.execute(f"PRAGMA table_info([{table}])"))


def _exec_delete(
    con: sqlite3.Connection,
    sql: str,
    params: tuple[Any, ...],
    label: str,
    dry_run: bool,
    actions: list[str],
) -> None:
    count_sql = sql.replace("DELETE FROM ", "SELECT COUNT(*) FROM ", 1)
    try:
        cnt = int(con.execute(count_sql, params).fetchone()[0])
    except sqlite3.OperationalError:
        return
    if cnt == 0:
        return
    if dry_run:
        actions.append(f"[DRY-RUN] Would delete {cnt} row(s): {label}")
    else:
        con.execute(sql, params)
        actions.append(f"Deleted {cnt} row(s): {label}")


def soft_reset_evalgrid(eg_dir: Path, dry_run: bool) -> list[str]:
    actions: list[str] = []
    db_path = eg_dir / "data" / "evalgrid_local.db"
    if db_path.is_file():
        con = sqlite3.connect(str(db_path))
        try:
            if _table_exists(con, "eval_results"):
                _exec_delete(
                    con,
                    "DELETE FROM eval_results WHERE source IN (?, ?, ?, ?) OR model_name IN (?, ?)",
                    ("veriloop", "unit_test", "drift_test", "manual_api", "unverified-model", "GPT-OSS-20B-unverified"),
                    "EvalGrid demo eval_results",
                    dry_run,
                    actions,
                )
            if _table_exists(con, "drift_alerts"):
                _exec_delete(
                    con, "DELETE FROM drift_alerts", (), "EvalGrid drift_alerts", dry_run, actions
                )
            if _table_exists(con, "ab_runs"):
                _exec_delete(
                    con, "DELETE FROM ab_runs", (), "EvalGrid demo ab_runs", dry_run, actions
                )
            if _table_exists(con, "golden_cases"):
                _exec_delete(
                    con,
                    "DELETE FROM golden_cases WHERE dataset_id = ?",
                    ("ds-synthetic-edge-cases",),
                    "EvalGrid ds-synthetic-edge-cases rows",
                    dry_run,
                    actions,
                )
            if _table_exists(con, "golden_datasets") and not dry_run:
                con.execute(
                    "UPDATE golden_datasets SET case_count = 0 WHERE id = ?",
                    ("ds-synthetic-edge-cases",),
                )
            if not dry_run:
                con.commit()
        finally:
            con.close()
    else:
        actions.append("EvalGrid SQLite DB not found (skipped).")

    for rel in (
        "data/local_objects/ab-reports",
        "data/local_objects/datasets/ds-synthetic-edge-cases",
    ):
        target = eg_dir / rel
        if target.exists():
            if dry_run:
                actions.append(f"[DRY-RUN] Would clear directory: {rel}")
            else:
                shutil.rmtree(target, ignore_errors=True)
                actions.append(f"Cleared directory: {rel}")
    return actions


def soft_reset_schemapulse(sp_dir: Path, dry_run: bool) -> list[str]:
    actions: list[str] = []
    db_path = sp_dir / "data" / "schemapulse_local.db"
    if not db_path.is_file():
        return ["SchemaPulse SQLite DB not found (skipped)."]
    con = sqlite3.connect(str(db_path))
    try:
        if _table_exists(con, "sandbox_audit_logs"):
            _exec_delete(
                con, "DELETE FROM sandbox_audit_logs", (), "SchemaPulse sandbox_audit_logs", dry_run, actions
            )
        if _table_exists(con, "migration_history"):
            _exec_delete(
                con, "DELETE FROM migration_history", (), "SchemaPulse migration_history", dry_run, actions
            )
        if _table_exists(con, "tuning_events"):
            _exec_delete(
                con, "DELETE FROM tuning_events", (), "SchemaPulse tuning_events", dry_run, actions
            )
        if _col_exists(con, "ai_chat_traces", "reviewer_note"):
            if dry_run:
                actions.append("[DRY-RUN] Would drop demo column ai_chat_traces.reviewer_note")
            else:
                try:
                    con.execute("ALTER TABLE ai_chat_traces DROP COLUMN reviewer_note")
                    actions.append("Dropped demo column ai_chat_traces.reviewer_note")
                except sqlite3.OperationalError as exc:
                    actions.append(f"Note: could not drop reviewer_note column ({exc})")
        if not dry_run:
            con.commit()
    finally:
        con.close()
    return actions


def soft_reset_veriloop(vl_dir: Path, dry_run: bool) -> list[str]:
    actions: list[str] = []
    db_path = vl_dir / "data" / "veriloop_local.db"
    if not db_path.is_file():
        return ["VeriLoop SQLite DB not found (skipped)."]
    con = sqlite3.connect(str(db_path))
    try:
        if _table_exists(con, "ontology_rules"):
            _exec_delete(
                con,
                "DELETE FROM ontology_rules WHERE source IN (?, ?)",
                ("auto_learned", "evalgrid_feedback"),
                "VeriLoop learned/feedback ontology_rules",
                dry_run,
                actions,
            )
        if _table_exists(con, "audit_logs"):
            _exec_delete(
                con, "DELETE FROM audit_logs", (), "VeriLoop demo audit_logs", dry_run, actions
            )
        if not dry_run:
            con.commit()
    finally:
        con.close()
    return actions


def stop_running_services(dry_run: bool) -> list[str]:
    if dry_run:
        return ["[DRY-RUN] Would invoke stop-demo script to halt running services."]
    if os.name == "nt":
        ps1 = STACK_ROOT / "scripts" / "stop-demo.ps1"
        if ps1.is_file():
            subprocess.run(
                ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(ps1)],
                check=False,
            )
            return ["Invoked scripts/stop-demo.ps1"]
    else:
        sh = STACK_ROOT / "scripts" / "stop-demo.sh"
        if sh.is_file():
            subprocess.run(["bash", str(sh)], check=False)
            return ["Invoked scripts/stop-demo.sh"]
    return []


def hard_reset_service(
    name: str,
    svc_dir: Path,
    db_name: str,
    seed_cmd: list[str],
    force_download: bool,
    dry_run: bool,
) -> list[str]:
    actions: list[str] = []
    db_path = svc_dir / "data" / db_name
    for suffix in ("", "-wal", "-shm"):
        p = Path(f"{db_path}{suffix}")
        if p.exists():
            if dry_run:
                actions.append(f"[DRY-RUN] Would delete {name} DB file: data/{p.name}")
            else:
                p.unlink(missing_ok=True)
                actions.append(f"Deleted {name} DB file: data/{p.name}")

    obj_dir = svc_dir / "data" / "local_objects"
    if obj_dir.exists():
        if dry_run:
            actions.append(f"[DRY-RUN] Would clear {name} data/local_objects/")
        else:
            shutil.rmtree(obj_dir, ignore_errors=True)
            obj_dir.mkdir(parents=True, exist_ok=True)
            actions.append(f"Cleared {name} data/local_objects/")

    cmd = list(seed_cmd)
    if force_download:
        cmd.append("--force-download")
    if dry_run:
        actions.append(f"[DRY-RUN] Would run in {name}: {' '.join(cmd)}")
    else:
        res = subprocess.run(cmd, cwd=str(svc_dir), check=False)
        if res.returncode == 0:
            actions.append(f"Re-seeded {name} cleanly.")
        else:
            actions.append(f"WARNING: Re-seed exited {res.returncode} for {name}.")
    return actions


def drop_milvus_collections(host: str, port: int, dry_run: bool) -> list[str]:
    collections = ("evalgrid_golden_cases", "schemapulse_dictionary", "veriloop_knowledge")
    if dry_run:
        return [f"[DRY-RUN] Would drop Milvus collections on {host}:{port}: {', '.join(collections)}"]
    try:
        from pymilvus import MilvusException, connections, utility  # type: ignore[import-untyped]
    except ImportError:
        return ["pymilvus not installed in current Python env; skipping Milvus drop."]

    actions: list[str] = []
    alias = "esv_reset_conn"
    try:
        connections.connect(alias=alias, host=host, port=str(port), timeout=5)
        for col in collections:
            if utility.has_collection(col, using=alias):
                utility.drop_collection(col, using=alias)
                actions.append(f"Dropped Milvus collection '{col}' on {host}:{port}")
            else:
                actions.append(f"Milvus collection '{col}' not present (skipped).")
    except (MilvusException, OSError) as exc:
        actions.append(f"Milvus unreachable at {host}:{port} ({exc}); skipped.")
    finally:
        with suppress(MilvusException, OSError):
            connections.disconnect(alias)
    return actions


def main() -> None:
    load_dotenv_file(STACK_ROOT / ".env")
    parser = argparse.ArgumentParser(description="Reset ESV Stack demo mutations for repeatable presentations.")
    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument("--soft", action="store_true", help="Clear demo mutations while preserving seeded datasets (default).")
    mode_grp.add_argument("--hard", action="store_true", help="Stop servers, wipe local SQLite DBs & local_objects/, and re-seed.")
    parser.add_argument("--force-download", action="store_true", help="With --hard, also re-download public benchmark/source files.")
    parser.add_argument("--milvus", action="store_true", help="Drop the 3 ESV Stack Milvus collections.")
    parser.add_argument("--milvus-host", default=os.environ.get("MILVUS_HOST", "127.0.0.1"))
    parser.add_argument("--milvus-port", type=int, default=int(os.environ.get("MILVUS_PORT", "19530")))
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying state.")
    args = parser.parse_args()

    hard_mode = args.hard
    eg_dir = resolve_sibling_dir("EVALGRID_DIR", "EvalGrid", "evalgrid")
    sp_dir = resolve_sibling_dir("SCHEMAPULSE_DIR", "SchemaPulse", "schemapulse")
    vl_dir = resolve_sibling_dir("VERILOOP_DIR", "VeriLoop", "veriloop")

    summary: list[tuple[str, list[str]]] = []
    if hard_mode:
        print("Mode: HARD reset (stops services, rebuilds local SQLite baselines)")
        summary.append(("Processes", stop_running_services(args.dry_run)))
        if eg_dir:
            summary.append(
                ("EvalGrid", hard_reset_service("EvalGrid", eg_dir, "evalgrid_local.db", ["uv", "run", "evalgrid", "seed"], args.force_download, args.dry_run))
            )
        if sp_dir:
            summary.append(
                ("SchemaPulse", hard_reset_service("SchemaPulse", sp_dir, "schemapulse_local.db", ["uv", "run", "schemapulse", "seed"], args.force_download, args.dry_run))
            )
        if vl_dir:
            summary.append(
                ("VeriLoop", hard_reset_service("VeriLoop", vl_dir, "veriloop_local.db", ["uv", "run", "veriloop", "seed"], args.force_download, args.dry_run))
            )
    else:
        print("Mode: SOFT reset (preserves seeded datasets, clears demo mutations)")
        if eg_dir:
            summary.append(("EvalGrid", soft_reset_evalgrid(eg_dir, args.dry_run)))
        if sp_dir:
            summary.append(("SchemaPulse", soft_reset_schemapulse(sp_dir, args.dry_run)))
        if vl_dir:
            summary.append(("VeriLoop", soft_reset_veriloop(vl_dir, args.dry_run)))

    if args.milvus:
        summary.append(("Milvus", drop_milvus_collections(args.milvus_host, args.milvus_port, args.dry_run)))

    for section, lines in summary:
        print(f"\n=== {section} ===")
        if not lines:
            print("  No changes needed.")
        for ln in lines:
            print(f"  - {ln}")

    if not args.dry_run and not hard_mode:
        print(
            "\nNote: If the APIs are currently running, restart them (stop-demo then start-demo) "
            "so VeriLoop resets in-memory policy thresholds and SchemaPulse clears its context cache."
        )
    sys.exit(0)


if __name__ == "__main__":
    main()
