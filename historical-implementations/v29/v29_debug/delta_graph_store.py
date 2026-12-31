"""Delta-Transaction SQLite RepoGraphStore (`SD-03` Fix).

Eliminates full 60 MB SQLite graph rewrites (`storage.py:_save_sqlite()`) on small
incremental repository changes while maintaining 100% bit-for-bit logical equivalence
to a clean full rebuild and automatic crash/corruption recovery.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from graphlox.product.graph_model import GraphEdge, GraphNode, RepoGraph
from graphlox.product.storage import (
    STORAGE_FORMAT_VERSION,
    RepoGraphStore,
    _encode_evidence_compact,
)


def _node_to_row(n: GraphNode) -> tuple[Any, ...]:
    return (
        n.node_id,
        n.kind.value,
        n.name,
        n.name.lower(),
        n.qualified_name,
        n.qualified_name.lower(),
        n.language,
        n.file_path,
        n.file_path.lower() if n.file_path else None,
        n.start_line,
        n.end_line,
        n.start_col,
        n.end_col,
        n.file_sha256,
        n.signature,
        n.parent_id,
        json.dumps(dict(n.metadata), separators=(",", ":")) if n.metadata else None,
    )


def _edge_to_row(e: GraphEdge) -> tuple[Any, ...]:
    return (
        e.source_id,
        e.target_id,
        e.kind.value,
        e.evidence_type.value,
        round(e.confidence, 4),
        e.source_file,
        e.line_no,
        _encode_evidence_compact(e),
        json.dumps(dict(e.metadata), separators=(",", ":")) if e.metadata else None,
    )


class DeltaRepoGraphStore(RepoGraphStore):
    """Drop-in `RepoGraphStore` subclass adding atomic `save_delta()` WAL transactions."""

    def __init__(
        self,
        repo_root: Path | str,
        *,
        state_dir: Path | str | None = None,
        backend: str = "sqlite",
    ) -> None:
        super().__init__(repo_root, backend=backend)
        if state_dir is not None:
            sd = Path(state_dir).resolve()
            self._state_dir = sd
            self._sqlite_path = sd / "repo_graph.sqlite"
            self._json_path = sd / "repo_graph.json"
            self._lock_path = sd / "sync.lock"
        self._last_persist_telemetry: dict[str, Any] = {}

    @property
    def last_persist_telemetry(self) -> dict[str, Any]:
        return self._last_persist_telemetry

    def _is_healthy_sqlite(self) -> bool:
        if not self._sqlite_path.is_file():
            return False
        try:
            conn = self._open_readonly()
            try:
                meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
                if meta.get("storage_format") != STORAGE_FORMAT_VERSION:
                    return False
                conn.execute("SELECT COUNT(*) FROM files").fetchone()
                return True
            finally:
                conn.close()
        except (sqlite3.Error, ValueError):
            return False

    def save_delta(self, prev_graph: RepoGraph | None, new_graph: RepoGraph) -> Path:
        """Persist *new_graph* via O(changed_rows) WAL SQLite delta transaction when safe.

        Falls back automatically to full atomic `save(new_graph)` when:
        - `prev_graph` is None, backend is json, or SQLite DB is missing/corrupt;
        - >25% of files changed (full rebuild is faster than large delta);
        - any `sqlite3.Error` occurs (rolls back cleanly, wipes corrupt sidecars, full rebuilds).
        """
        errors = new_graph.validate_integrity()
        if errors:
            raise ValueError(f"Refusing to persist invalid RepoGraph: {errors[:5]}")

        if self._backend != "sqlite" or prev_graph is None or not self._is_healthy_sqlite():
            if self._sqlite_path.exists() and not self._is_healthy_sqlite():
                self._sqlite_path.unlink(missing_ok=True)
                for suf in ("-wal", "-shm"):
                    Path(f"{self._sqlite_path}{suf}").unlink(missing_ok=True)
            path = self.save(new_graph)
            self._last_persist_telemetry = {
                "mode": "full_rewrite",
                "nodes_written": len(new_graph._nodes),
                "edges_written": len(new_graph._edges),
            }
            return path

        # Compute exact file/node/edge diffs between prev_graph and new_graph
        old_files = prev_graph.file_hashes
        new_files = new_graph.file_hashes
        del_files = [fp for fp in old_files if fp not in new_files]
        up_files = [(fp, h) for fp, h in new_files.items() if old_files.get(fp) != h]

        if len(old_files) > 0 and (len(del_files) + len(up_files)) > max(20, int(len(old_files) * 0.25)):
            path = self.save(new_graph)
            self._last_persist_telemetry = {
                "mode": "full_rewrite_high_churn",
                "nodes_written": len(new_graph._nodes),
                "edges_written": len(new_graph._edges),
            }
            return path

        old_nodes = prev_graph._nodes
        new_nodes = new_graph._nodes
        del_node_ids = [(nid,) for nid in old_nodes if nid not in new_nodes]
        up_node_rows = [
            _node_to_row(n)
            for nid, n in new_nodes.items()
            if (nid not in old_nodes) or (old_nodes[nid] != n)
        ]

        old_edges = prev_graph._edges
        new_edges = new_graph._edges
        del_edge_keys = [
            (k[0], k[1], k[2].value if hasattr(k[2], "value") else str(k[2]))
            for k in old_edges
            if k not in new_edges
        ]
        up_edge_rows = [
            _edge_to_row(e)
            for ek, e in new_edges.items()
            if (ek not in old_edges) or (old_edges[ek] != e)
        ]

        try:
            conn = sqlite3.connect(str(self._sqlite_path), timeout=30.0)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            try:
                conn.execute("BEGIN IMMEDIATE")
                if del_files:
                    conn.executemany("DELETE FROM files WHERE file_path = ?", [(fp,) for fp in del_files])
                if up_files:
                    conn.executemany("INSERT OR REPLACE INTO files (file_path, sha256) VALUES (?, ?)", up_files)
                if del_node_ids:
                    conn.executemany("DELETE FROM nodes WHERE node_id = ?", del_node_ids)
                if up_node_rows:
                    conn.executemany(
                        "INSERT OR REPLACE INTO nodes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        up_node_rows,
                    )
                if del_edge_keys:
                    conn.executemany(
                        "DELETE FROM edges WHERE source_id = ? AND target_id = ? AND kind = ?",
                        del_edge_keys,
                    )
                if up_edge_rows:
                    conn.executemany(
                        "INSERT OR REPLACE INTO edges VALUES (?,?,?,?,?,?,?,?,?)",
                        up_edge_rows,
                    )
                conn.executemany(
                    "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                    [
                        ("schema_version", new_graph.schema_version),
                        ("storage_format", STORAGE_FORMAT_VERSION),
                        ("repo_root", new_graph.repo_root),
                        ("built_at_utc", new_graph.built_at_utc),
                        (
                            "build_metadata",
                            json.dumps(new_graph.build_metadata, sort_keys=True, separators=(",", ":")),
                        ),
                    ],
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

            self._last_persist_telemetry = {
                "mode": "delta_wal",
                "files_deleted": len(del_files),
                "files_upserted": len(up_files),
                "nodes_deleted": len(del_node_ids),
                "nodes_upserted": len(up_node_rows),
                "edges_deleted": len(del_edge_keys),
                "edges_upserted": len(up_edge_rows),
            }
            return self._sqlite_path
        except sqlite3.Error:
            self._sqlite_path.unlink(missing_ok=True)
            for suf in ("-wal", "-shm"):
                Path(f"{self._sqlite_path}{suf}").unlink(missing_ok=True)
            path = self.save(new_graph)
            self._last_persist_telemetry = {
                "mode": "full_rewrite_after_corrupt_recovery",
                "nodes_written": len(new_graph._nodes),
                "edges_written": len(new_graph._edges),
            }
            return path
