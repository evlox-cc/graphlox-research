"""Part 10 — Multi-Repository Scalability & Memory Profiler for GraphLox v2.7.

Profiles `psf/requests`, `pylint-dev/pylint`, and `django/django` in isolated
subprocesses (accurate per-repo peak RSS) measuring:
- Cold indexing (graph + lexical SQLite)
- Warm no-op sync
- Cold-process lazy query & context latency (with `_graph is None`)
- Stage breakdown (understand, lexical BM25F, graph rank, context pack)
- Storage size (repo_graph.sqlite + hybrid_lexical.sqlite)
- Peak RSS (both indexing subprocess and cold-query subprocess!)
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPOS = [
    ("psf/requests", "/Users/asifrec/phase4_swebench_snapshots/psf__requests-1724", "Fix Session redirect auth headers"),
    ("pylint-dev/pylint", "/Users/asifrec/phase4_swebench_snapshots/pylint-dev__pylint-6528", "Fix PyLinter ignore paths option"),
    ("django/django", "/Users/asifrec/GraphLox-Live-Experiment/django", "Fix QuerySet union ordering and values_list"),
]

INDEX_CODE = r"""
import json, resource, shutil, sys, time
from pathlib import Path
from graphlox.product.v27 import HybridRepoIntelligenceEngine

name, repo_str, state_str = sys.argv[1], sys.argv[2], sys.argv[3]
repo, state = Path(repo_str), Path(state_str)
if state.exists():
    shutil.rmtree(state)

eng = HybridRepoIntelligenceEngine(repo, state_dir=state)
t0 = time.perf_counter()
res = eng.index(force_full=True)
cold_ms = (time.perf_counter() - t0) * 1000.0

t0 = time.perf_counter()
res2 = eng.sync()
warm_ms = (time.perf_counter() - t0) * 1000.0

graph_mb = eng.store.sqlite_path.stat().st_size / 1e6
lex_mb = eng.lexical_store.db_path.stat().st_size / 1e6
rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024)
st = res.graph.stats()
print(json.dumps({
    "repo": name,
    "files": st["file_count"],
    "nodes": st["node_count"],
    "edges": st["edge_count"],
    "lexical_units": int(eng.lexical_store.get_meta().get("n_units", "0")),
    "integrity_errors": len(res.integrity_errors),
    "cold_index_ms": round(cold_ms, 1),
    "warm_sync_ms": round(warm_ms, 1),
    "graph_sqlite_mb": round(graph_mb, 2),
    "lexical_sqlite_mb": round(lex_mb, 2),
    "total_storage_mb": round(graph_mb + lex_mb, 2),
    "index_peak_rss_mb": round(rss_mb, 1),
}))
"""

QUERY_CODE = r"""
import json, resource, shutil, sys, time
from pathlib import Path
from graphlox.product.v27 import HybridRepoIntelligenceEngine

repo, state, query_text = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
eng = HybridRepoIntelligenceEngine(repo, state_dir=state)
t0 = time.perf_counter()
ctx = eng.context(query_text, token_budget=4000)
cold_ctx_ms = (time.perf_counter() - t0) * 1000.0

t0 = time.perf_counter()
ctx2 = eng.context(query_text, token_budget=4000)
warm_ctx_ms = (time.perf_counter() - t0) * 1000.0

rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024)
out = {
    "cold_context_ms": round(cold_ctx_ms, 1),
    "warm_context_ms": round(warm_ctx_ms, 1),
    "tokens_used": ctx2["tokens_used"],
    "selected_files_count": len(ctx2["selected_files"]),
    "lexical_candidates_count": ctx2["diagnostics"]["lexical_candidates_count"],
    "ranked_candidates_count": ctx2["diagnostics"]["ranked_candidates_count"],
    "stage_timings_ms": ctx2["diagnostics"]["stage_timings_ms"],
    "lazy_graph_unloaded": eng._graph is None,
    "query_peak_rss_mb": round(rss_mb, 1),
}
shutil.rmtree(state, ignore_errors=True)
print(json.dumps(out))
"""


def main() -> None:
    out_path = Path("experiments/research_benchmark/v27/profiling/v27_scalability_profile.json")
    tmp_root = Path("experiments/research_benchmark/v27/profiling/_tmp_idx")
    tmp_root.mkdir(parents=True, exist_ok=True)
    results = []
    for name, repo_path, query in REPOS:
        slug = name.replace("/", "_")
        sdir = tmp_root / slug
        p1 = subprocess.run([sys.executable, "-c", INDEX_CODE, name, repo_path, str(sdir)], capture_output=True, text=True, check=True)
        idx_info = json.loads(p1.stdout.strip())
        p2 = subprocess.run([sys.executable, "-c", QUERY_CODE, repo_path, str(sdir), query], capture_output=True, text=True, check=True)
        q_info = json.loads(p2.stdout.strip())
        merged = {**idx_info, **q_info}
        results.append(merged)
        print(json.dumps(merged))
    out_path.write_text(json.dumps({"repos": results}, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
