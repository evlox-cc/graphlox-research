"""Real `django/django` (2,590 files, 126,920 edges) Delta Graph + Delta Lexical Sync Benchmark (`SD-03`)."""

from __future__ import annotations

import json
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from graphlox.product.v29_debug import V29DebugEngine

CAMP_SD = Path("experiments/research_benchmark/source_debug_campaign")
DJANGO_SNAP = Path("/Users/asifrec/phase4_swebench_snapshots/django__django-10554")


def main() -> None:
    results: dict[str, Any] = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "repository": "django/django",
        "frozen_v28_1file_ms": 10145.01,
        "v28_cr_1file_ms": 4602.6,
        "scenarios": {},
    }

    with tempfile.TemporaryDirectory(prefix="glox_v29_django_") as td:
        td_p = Path(td)
        wt = td_p / "wt"
        subprocess.run(
            ["git", "-C", str(DJANGO_SNAP), "worktree", "add", "--detach", str(wt), "HEAD"],
            check=True, capture_output=True, text=True,
        )
        try:
            st_delta = td_p / "state_delta"
            eng = V29DebugEngine(wt, state_dir=st_delta)

            # 1. Cold full index
            eng.index(force_full=True)
            results["scenarios"]["cold_full_index"] = dict(eng.last_sync_telemetry)
            print(f"1. Cold full index: {eng.last_sync_telemetry['total_ms']:.1f} ms", flush=True)

            # 2. Warm no-op sync
            eng.sync()
            results["scenarios"]["noop_sync"] = dict(eng.last_sync_telemetry)
            print(f"2. Warm no-op sync: {eng.last_sync_telemetry['total_ms']:.1f} ms", flush=True)

            # 3. 1-file modification
            t1 = wt / "django/db/models/sql/query.py"
            t1.write_text(t1.read_text(encoding="utf-8") + "\ndef graphlox_v29_delta_probe(x):\n    return x + 77\n", encoding="utf-8")
            eng.sync()
            tel1 = dict(eng.last_sync_telemetry)
            tel1["speedup_vs_v28"] = round(10145.01 / max(1.0, tel1["total_ms"]), 2)
            tel1["speedup_vs_v28_cr"] = round(4602.6 / max(1.0, tel1["total_ms"]), 2)
            results["scenarios"]["single_file_edit"] = tel1
            print(
                f"3. 1-file edit: {tel1['total_ms']:.1f} ms (graph_persist={tel1['graph_persist_ms']:.1f}ms, lex={tel1['lexical_persist_ms']:.1f}ms, compute={tel1['sync_compute_ms']:.1f}ms) | "
                f"{tel1['speedup_vs_v28']}x vs v2.8 | {tel1['speedup_vs_v28_cr']}x vs v28-CR | {tel1['graph_persist']}",
                flush=True,
            )

            # 4. Delete file
            (wt / "django/utils/version.py").unlink()
            eng.sync()
            results["scenarios"]["delete_file"] = dict(eng.last_sync_telemetry)
            print(f"4. Delete 1 file: {eng.last_sync_telemetry['total_ms']:.1f} ms | graph={eng.last_sync_telemetry['graph_persist_ms']:.1f}ms", flush=True)

            # 5. Rename file
            (wt / "django/utils/text.py").rename(wt / "django/utils/text_v29_renamed.py")
            eng.sync()
            results["scenarios"]["rename_file"] = dict(eng.last_sync_telemetry)
            print(f"5. Rename 1 file: {eng.last_sync_telemetry['total_ms']:.1f} ms | graph={eng.last_sync_telemetry['graph_persist_ms']:.1f}ms", flush=True)

            # 6. Multi-file edit (3 files)
            for rel in ("django/urls/base.py", "django/urls/resolvers.py", "django/http/request.py"):
                p = wt / rel
                p.write_text(p.read_text(encoding="utf-8") + "\n# v29_multi_edit_token\n", encoding="utf-8")
            eng.sync()
            results["scenarios"]["multi_file_edit_3"] = dict(eng.last_sync_telemetry)
            print(f"6. Multi-file (3) edit: {eng.last_sync_telemetry['total_ms']:.1f} ms | graph={eng.last_sync_telemetry['graph_persist_ms']:.1f}ms", flush=True)

            # 7. Clean rebuild full equivalence (GRAPH + LEXICAL!)
            st_clean = td_p / "state_clean"
            eng_clean = V29DebugEngine(wt, state_dir=st_clean)
            eng_clean.index(force_full=True)

            g_d = eng.store.load()
            g_c = eng_clean.store.load()
            graph_equiv = (
                g_d.file_hashes == g_c.file_hashes
                and set(g_d._nodes.keys()) == set(g_c._nodes.keys())
                and set(g_d._edges.keys()) == set(g_c._edges.keys())
                and g_d.validate_integrity() == []
            )
            queries = [
                "graphlox_v29_delta_probe queryset union",
                "get_version django utils",
                "slugify text_v29_renamed",
                "v29_multi_edit_token url resolver",
            ]
            lex_equiv = True
            for q in queries:
                hd = eng.lexical_store.search_bm25f(q, top_k=15)
                hc = eng_clean.lexical_store.search_bm25f(q, top_k=15)
                if len(hd) != len(hc) or any(
                    a.file_path != b.file_path or abs(a.bm25f_score - b.bm25f_score) > 1e-9
                    for a, b in zip(hd, hc)
                ):
                    lex_equiv = False
            results["clean_rebuild_equivalence"] = {
                "graph_nodes_edges_hashes_exact_match": graph_equiv,
                "lexical_bm25f_exact_match": lex_equiv,
                "delta_nodes": len(g_d._nodes),
                "clean_nodes": len(g_c._nodes),
                "delta_edges": len(g_d._edges),
                "clean_edges": len(g_c._edges),
            }
            print(f"7. Clean-rebuild equivalence: GRAPH={graph_equiv} LEXICAL={lex_equiv} (nodes={len(g_d._nodes)}, edges={len(g_d._edges)})", flush=True)

            # 8. Dual corrupt DB crash recovery (corrupt BOTH graph SQLite and lexical SQLite!)
            eng.store.sqlite_path.write_bytes(b"CORRUPTED_GRAPH_DB")
            eng.lexical_store.db_path.write_bytes(b"CORRUPTED_LEXICAL_DB")
            t1.write_text(t1.read_text(encoding="utf-8") + "\n# recover_touch\n", encoding="utf-8")
            eng.sync()
            g_rec = eng.store.load()
            rec_hits = eng.lexical_store.search_bm25f("graphlox_v29_delta_probe", top_k=5)
            results["scenarios"]["dual_corrupt_recovery"] = {
                "telemetry": dict(eng.last_sync_telemetry),
                "graph_integrity_ok": g_rec.validate_integrity() == [],
                "recovered_top_file": rec_hits[0].file_path if rec_hits else None,
            }
            print(f"8. Dual corrupt recovery: {eng.last_sync_telemetry['total_ms']:.1f} ms | integrity_ok={g_rec.validate_integrity() == []} | top={rec_hits[0].file_path if rec_hits else None}", flush=True)
        finally:
            subprocess.run(
                ["git", "-C", str(DJANGO_SNAP), "worktree", "remove", "--force", str(wt)],
                check=False, capture_output=True, text=True,
            )

    (CAMP_SD / "performance/django_v29_delta_benchmark.json").write_text(
        json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
