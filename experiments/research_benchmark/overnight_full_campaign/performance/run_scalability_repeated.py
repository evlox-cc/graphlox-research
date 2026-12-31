"""Repeated Multi-Repository Scalability, Latency & Memory Profiling (Part 13).

Runs 3 isolated subprocess trials on 3 repository scales:
- Small:  psf/requests
- Medium: pylint-dev/pylint
- Large:  django/django

Measures mean, median, and std for:
- Cold full index time (graph + lexical SQLite)
- Warm no-op sync time
- 1-file incremental update time (in isolated temporary copy / revert-safe worktree)
- Cold & warm query latency (`BM25`, `v2.6`, `v2.7`, `v2.8`)
- Peak RSS memory (MB)
- SQLite storage footprint (graph DB + lexical DB) and node/edge counts
"""

from __future__ import annotations

import json
import os
import resource
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

CAMP_DIR = Path("experiments/research_benchmark/overnight_full_campaign")

REPOS_TO_PROFILE = [
    ("small_requests", "psf/requests", "psf__requests-1921", "Fix Session headers default None value handling"),
    ("medium_pylint", "pylint-dev/pylint", "pylint-dev__pylint-6386", "Fix short option argument parsing in config"),
    ("large_django", "django/django", "django__django-10554", "Fix queryset union ordering breaks derived queryset"),
]


def _single_trial_worker(repo_path: str, query: str) -> dict[str, Any]:
    sys.path.insert(0, str(Path("experiments/research_benchmark/scripts").resolve()))
    from bm25_baseline import ConventionalBM25Retriever
    from graphlox.product.repo_intel import RepoIntelligenceEngine
    from graphlox.product.storage import RepoGraphStore
    from graphlox.product.v27 import HybridRepoIntelligenceEngine
    from graphlox.product.v28_candidate import CandidateV28Engine

    snap = Path(repo_path).resolve()
    with tempfile.TemporaryDirectory(prefix="glox_perf_") as td:
        td_path = Path(td)
        state_dir = td_path / "state"
        state_dir.mkdir(parents=True, exist_ok=True)

        # 1. BM25 cold index + warm query
        t0 = time.perf_counter()
        bm25 = ConventionalBM25Retriever(snap)
        bm25.build_index()
        bm25_idx_ms = (time.perf_counter() - t0) * 1000.0
        t0 = time.perf_counter()
        bm25.retrieve(query, token_budget=4000)
        bm25_q_ms = (time.perf_counter() - t0) * 1000.0
        del bm25

        # 2. v2.8 cold full index (builds repo_graph.sqlite + hybrid_lexical_v28.sqlite)
        eng = CandidateV28Engine(snap, state_dir=state_dir)
        t0 = time.perf_counter()
        sres = eng.index(force_full=True)
        cold_index_ms = (time.perf_counter() - t0) * 1000.0
        nodes_count = len(sres.graph.nodes())
        edges_count = len(sres.graph.edges())
        files_count = len(sres.graph.file_hashes)

        # 3. Warm no-op sync
        t0 = time.perf_counter()
        eng.sync()
        noop_sync_ms = (time.perf_counter() - t0) * 1000.0

        graph_db_mb = (state_dir / "repo_graph.sqlite").stat().st_size / (1024 * 1024)
        lex_db = state_dir / "hybrid_lexical_v28.sqlite"
        lex_db_mb = lex_db.stat().st_size / (1024 * 1024) if lex_db.is_file() else 0.0
        # Also copy lexical db to hybrid_lexical.sqlite for v2.7 apples-to-apples query timing
        shutil.copy2(lex_db, state_dir / "hybrid_lexical.sqlite")
        del eng

        # 4. Cold & Warm queries across v2.6, v2.7, v2.8
        # v2.8 cold + warm
        cold28 = CandidateV28Engine(snap, state_dir=state_dir)
        t0 = time.perf_counter()
        cold28.context(query, token_budget=4000)
        v28_cold_q_ms = (time.perf_counter() - t0) * 1000.0
        t0 = time.perf_counter()
        cold28.context(query, token_budget=4000)
        v28_warm_q_ms = (time.perf_counter() - t0) * 1000.0
        del cold28

        # v2.7 cold + warm
        cold27 = HybridRepoIntelligenceEngine(snap, state_dir=state_dir)
        t0 = time.perf_counter()
        cold27.context(query, token_budget=4000)
        v27_cold_q_ms = (time.perf_counter() - t0) * 1000.0
        t0 = time.perf_counter()
        cold27.context(query, token_budget=4000)
        v27_warm_q_ms = (time.perf_counter() - t0) * 1000.0
        del cold27

        # v2.6 cold + warm
        cold26 = RepoIntelligenceEngine(snap)
        st26 = RepoGraphStore(snap, backend="sqlite")
        st26._state_dir = state_dir
        st26._sqlite_path = state_dir / "repo_graph.sqlite"
        st26._json_path = state_dir / "repo_graph.json"
        st26._lock_path = state_dir / "sync.lock"
        cold26._sync_engine._store = st26
        t0 = time.perf_counter()
        cold26.context(query, token_budget=4000)
        v26_cold_q_ms = (time.perf_counter() - t0) * 1000.0
        t0 = time.perf_counter()
        cold26.context(query, token_budget=4000)
        v26_warm_q_ms = (time.perf_counter() - t0) * 1000.0
        del cold26

        # 5. 1-file incremental update using an isolated temporary git worktree
        wt_dir = td_path / "wt"
        subprocess.run(
            ["git", "-C", str(snap), "worktree", "add", "--detach", str(wt_dir), "HEAD"],
            check=True, capture_output=True, text=True,
        )
        try:
            wt_state = td_path / "wt_state"
            eng_wt = CandidateV28Engine(wt_dir, state_dir=wt_state)
            eng_wt.index(force_full=True)
            # Pick one python file and append a harmless comment
            py_files = sorted(p for p in wt_dir.rglob("*.py") if p.is_file() and ".git" not in p.parts)
            target_py = py_files[len(py_files) // 2]
            target_py.write_text(target_py.read_text(encoding="utf-8", errors="replace") + "\n# bench_touch\n", encoding="utf-8")
            t0 = time.perf_counter()
            inc_res = eng_wt.sync()
            inc_1file_ms = (time.perf_counter() - t0) * 1000.0
            inc_reindexed = inc_res.files_reparsed
        finally:
            subprocess.run(
                ["git", "-C", str(snap), "worktree", "remove", "--force", str(wt_dir)],
                check=False, capture_output=True, text=True,
            )

        # macOS ru_maxrss is in bytes
        peak_rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024)
        return {
            "files_count": files_count,
            "nodes_count": nodes_count,
            "edges_count": edges_count,
            "bm25_index_ms": round(bm25_idx_ms, 2),
            "bm25_query_ms": round(bm25_q_ms, 2),
            "cold_index_ms": round(cold_index_ms, 2),
            "noop_sync_ms": round(noop_sync_ms, 2),
            "inc_1file_sync_ms": round(inc_1file_ms, 2),
            "inc_files_reindexed": inc_reindexed,
            "v26_cold_query_ms": round(v26_cold_q_ms, 2),
            "v26_warm_query_ms": round(v26_warm_q_ms, 2),
            "v27_cold_query_ms": round(v27_cold_q_ms, 2),
            "v27_warm_query_ms": round(v27_warm_q_ms, 2),
            "v28_cold_query_ms": round(v28_cold_q_ms, 2),
            "v28_warm_query_ms": round(v28_warm_q_ms, 2),
            "graph_db_mb": round(graph_db_mb, 3),
            "lexical_db_mb": round(lex_db_mb, 3),
            "total_storage_mb": round(graph_db_mb + lex_db_mb, 3),
            "peak_rss_mb": round(peak_rss_mb, 1),
        }


def _summarize_trials(trials: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {"n_trials": len(trials)}
    keys = [k for k in trials[0].keys() if isinstance(trials[0][k], (int, float))]
    for k in keys:
        vals = [float(t[k]) for t in trials]
        out[k] = {
            "mean": round(statistics.mean(vals), 2),
            "median": round(statistics.median(vals), 2),
            "std": round(statistics.stdev(vals), 2) if len(vals) > 1 else 0.0,
        }
    return out


def main() -> None:
    if len(sys.argv) == 4 and sys.argv[1] == "--worker":
        res = _single_trial_worker(sys.argv[2], sys.argv[3])
        print("__TRIAL_JSON__" + json.dumps(res))
        return

    n_trials = 3
    tasks = {
        t["task_id"]: t
        for t in json.loads((CAMP_DIR / "manifests/tasks_public_80.json").read_text(encoding="utf-8"))
    }
    report: dict[str, Any] = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "n_trials_per_repo": n_trials,
        "repositories": {},
    }

    for label, repo_id, tid, query in REPOS_TO_PROFILE:
        snap = tasks[tid]["snapshot_path"]
        trials: list[dict[str, Any]] = []
        print(f"\n=== Profiling {label} ({repo_id}) x {n_trials} trials ===", flush=True)
        for tr in range(1, n_trials + 1):
            proc = subprocess.run(
                [sys.executable, __file__, "--worker", snap, query],
                capture_output=True, text=True, check=True,
            )
            line = next(l for l in proc.stdout.splitlines() if l.startswith("__TRIAL_JSON__"))
            data = json.loads(line[len("__TRIAL_JSON__"):])
            trials.append(data)
            print(
                f"  Trial {tr}: cold_idx={data['cold_index_ms']:.0f}ms noop={data['noop_sync_ms']:.0f}ms "
                f"inc1={data['inc_1file_sync_ms']:.0f}ms v28_warm={data['v28_warm_query_ms']:.1f}ms "
                f"bm25_q={data['bm25_query_ms']:.1f}ms rss={data['peak_rss_mb']:.0f}MB db={data['total_storage_mb']:.2f}MB",
                flush=True,
            )
        report["repositories"][label] = {
            "repository_id": repo_id,
            "snapshot_task_id": tid,
            "summary": _summarize_trials(trials),
            "trials": trials,
        }

    out_path = CAMP_DIR / "performance/repeated_scalability.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"\nSaved repeated scalability report to {out_path}")


if __name__ == "__main__":
    main()
