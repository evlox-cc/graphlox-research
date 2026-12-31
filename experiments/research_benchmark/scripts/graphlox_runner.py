"""Condition B — Unmodified GraphLox v2.6 Task-Aware Graph Retrieval Runner.

Uses `RepoIntelligenceEngine` (`v2.6.0-repo-intel`, SQLite `sqlite-v1` backend)
directly without any benchmark-specific tuning or algorithm modification.
Stores per-task SQLite indexes in an isolated benchmark cache directory so
SWE-bench snapshots remain completely untouched.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from graphlox.product.repo_intel import REPO_INTEL_VERSION, RepoIntelligenceEngine
from graphlox.product.storage import RepoGraphStore


class GraphLoxV26Runner:
    """Runs unmodified GraphLox v2.6 against a target repository snapshot."""

    def __init__(self, repo_root: Path | str, *, index_cache_dir: Path | str) -> None:
        self._root = Path(repo_root).resolve()
        self._cache_dir = Path(index_cache_dir).resolve()
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._engine = RepoIntelligenceEngine(self._root)
        # Redirect SQLite persistence into isolated benchmark cache dir (snapshot stays clean)
        store = RepoGraphStore(self._root, backend="sqlite")
        store._state_dir = self._cache_dir
        store._sqlite_path = self._cache_dir / "repo_graph.sqlite"
        store._json_path = self._cache_dir / "repo_graph.json"
        store._lock_path = self._cache_dir / "sync.lock"
        self._engine._sync_engine._store = store
        self._index_ms: float = 0.0

    def build_index(self) -> float:
        t0 = time.perf_counter()
        res = self._engine.index(force_full=True)
        if res.integrity_errors:
            raise RuntimeError(f"GraphLox integrity errors: {res.integrity_errors[:5]}")
        self._index_ms = (time.perf_counter() - t0) * 1000.0
        return self._index_ms

    def retrieve(self, task_description: str, *, token_budget: int = 4000) -> dict[str, Any]:
        t0 = time.perf_counter()
        ctx = self._engine.context(task_description, token_budget=token_budget)
        query_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "condition": "B_graphlox_v26",
            "version": REPO_INTEL_VERSION,
            "contract_version": ctx.get("contract_version"),
            "token_budget": token_budget,
            "tokens_used": ctx["tokens_used"],
            "index_ms": round(self._index_ms, 2),
            "query_ms": round(query_ms, 2),
            "selected_files": ctx["selected_files"],
            "selected_snippets": ctx["selected_snippets"],
            "relationships_count": len(ctx.get("relationships", [])),
            "freshness": ctx.get("freshness"),
            "rendered_context": ctx["rendered_context"],
        }
