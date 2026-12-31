"""Benchmark Real `django/django` (2,590 files) Incremental Lexical Indexing (`RC-11` Remediation).

Measures & verifies on an isolated disposable git worktree of `django/django`:
1. Cold full index time (graph + incremental lexical SQLite)
2. Warm no-op sync time
3. 1-file modification sync time (compared to frozen v2.8's 10,145 ms full lexical rebuild!)
4. Deleted file sync time
5. Renamed file sync time
6. 3-file multi-edit sync time
7. Corrupt lexical SQLite cache automatic recovery
8. Exact BM25F top-20 score & ranking equivalence against a clean full rebuild!
"""

from __future__ import annotations

import json
import math
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from graphlox.product.v28_coding_reliability import CodingReliabilityEngine

CAMP_NEW = Path("experiments/research_benchmark/coding_reliability_campaign")
DJANGO_SNAP = Path("/Users/asifrec/phase4_swebench_snapshots/django__django-10554")


def main() -> None:
    results: dict[str, Any] = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "repository": "django/django",
        "snapshot": str(DJANGO_SNAP),
        "frozen_v28_baseline_1file_ms": 10145.01,
        "scenarios": {},
    }

    with tempfile.TemporaryDirectory(prefix="glox_django_inc_") as td:
        td_p = Path(td)
        wt = td_p / "wt"
        subprocess.run(
            ["git", "-C", str(DJANGO_SNAP), "worktree", "add", "--detach", str(wt), "HEAD"],
            check=True, capture_output=True, text=True,
        )
        try:
            st_inc = td_p / "state_inc"
            eng = CodingReliabilityEngine(wt, state_dir=st_inc)

            # 1. Cold full index
            t0 = time.perf_counter()
            s_cold = eng.index(force_full=True)
            cold_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            results["scenarios"]["cold_full_index"] = {
                "elapsed_ms": cold_ms,
                "files": len(s_cold.graph.file_hashes),
                "lexical_sync": eng.last_lexical_sync,
            }
            print(f"1. Cold full index: {cold_ms:.1f} ms ({len(s_cold.graph.file_hashes)} files)", flush=True)

            # 2. Warm no-op sync
            t0 = time.perf_counter()
            eng.sync()
            noop_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            results["scenarios"]["noop_sync"] = {"elapsed_ms": noop_ms, "lexical_sync": eng.last_lexical_sync}
            print(f"2. Warm no-op sync: {noop_ms:.1f} ms | mode={eng.last_lexical_sync['mode']}", flush=True)

            # 3. Single-file modification
            target1 = wt / "django/db/models/sql/query.py"
            orig1 = target1.read_text(encoding="utf-8")
            target1.write_text(orig1 + "\ndef graphlox_inc_probe_one(val):\n    return val + 42\n", encoding="utf-8")
            t0 = time.perf_counter()
            s1 = eng.sync()
            inc1_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            results["scenarios"]["single_file_edit"] = {
                "elapsed_ms": inc1_ms,
                "files_reparsed": s1.files_reparsed,
                "lexical_sync": eng.last_lexical_sync,
                "speedup_vs_frozen_v28": round(10145.01 / max(1.0, inc1_ms), 2),
            }
            print(
                f"3. 1-file edit: {inc1_ms:.1f} ms (vs v2.8 10,145 ms -> {10145.01/inc1_ms:.2f}x faster!) | {eng.last_lexical_sync}",
                flush=True,
            )

            # 4. Deleted file
            del_target = wt / "django/utils/version.py"
            del_target.unlink()
            t0 = time.perf_counter()
            s_del = eng.sync()
            del_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            results["scenarios"]["delete_file"] = {
                "elapsed_ms": del_ms,
                "lexical_sync": eng.last_lexical_sync,
            }
            print(f"4. Delete 1 file: {del_ms:.1f} ms | {eng.last_lexical_sync}", flush=True)

            # 5. Renamed file
            ren_src = wt / "django/utils/text.py"
            ren_dst = wt / "django/utils/text_renamed_probe.py"
            ren_src.rename(ren_dst)
            t0 = time.perf_counter()
            eng.sync()
            ren_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            results["scenarios"]["rename_file"] = {
                "elapsed_ms": ren_ms,
                "lexical_sync": eng.last_lexical_sync,
            }
            print(f"5. Rename 1 file: {ren_ms:.1f} ms | {eng.last_lexical_sync}", flush=True)

            # 6. Multi-file edit (3 files)
            for rel in ("django/urls/base.py", "django/urls/resolvers.py", "django/http/request.py"):
                p = wt / rel
                p.write_text(p.read_text(encoding="utf-8") + "\n# multi_edit_probe_token\n", encoding="utf-8")
            t0 = time.perf_counter()
            eng.sync()
            m3_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            results["scenarios"]["multi_file_edit_3"] = {
                "elapsed_ms": m3_ms,
                "lexical_sync": eng.last_lexical_sync,
            }
            print(f"6. Multi-file (3) edit: {m3_ms:.1f} ms | {eng.last_lexical_sync}", flush=True)

            # 7. Clean rebuild equivalence check on mutated Django repo!
            st_clean = td_p / "state_clean"
            eng_clean = CodingReliabilityEngine(wt, state_dir=st_clean)
            eng_clean.index(force_full=True)
            queries = [
                "graphlox_inc_probe_one queryset union ordering",
                "get_version django utils",
                "slugify text_renamed_probe",
                "multi_edit_probe_token url resolver",
            ]
            equiv_checks = []
            all_equiv = True
            for q in queries:
                h_inc = eng.lexical_store.search_bm25f(q, top_k=15)
                h_cln = eng_clean.lexical_store.search_bm25f(q, top_k=15)
                same_len = len(h_inc) == len(h_cln)
                max_diff = 0.0
                same_order = same_len
                if same_len:
                    for a, b in zip(h_inc, h_cln):
                        if a.file_path != b.file_path or a.qualified_name != b.qualified_name:
                            same_order = False
                        max_diff = max(max_diff, abs(a.bm25f_score - b.bm25f_score))
                ok_q = same_len and same_order and max_diff < 1e-9
                all_equiv = all_equiv and ok_q
                equiv_checks.append({
                    "query": q, "hits": len(h_inc), "exact_order_match": same_order,
                    "max_score_diff": max_diff, "equivalent": ok_q,
                })
            results["clean_rebuild_equivalence"] = {"all_equivalent": all_equiv, "queries": equiv_checks}
            print(f"7. Clean-rebuild equivalence across {len(queries)} Django queries: ALL_MATCH={all_equiv}", flush=True)

            # 8. Corrupt lexical DB automatic recovery
            eng.lexical_store.db_path.write_bytes(b"CORRUPTED_SQLITE_BYTES_FOR_RECOVERY_TEST")
            t0 = time.perf_counter()
            eng.sync()
            rec_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            rec_hits = eng.lexical_store.search_bm25f("graphlox_inc_probe_one", top_k=5)
            results["scenarios"]["corrupt_cache_recovery"] = {
                "elapsed_ms": rec_ms,
                "lexical_sync": eng.last_lexical_sync,
                "recovered_top_file": rec_hits[0].file_path if rec_hits else None,
            }
            print(
                f"8. Corrupt cache recovery: {rec_ms:.1f} ms | mode={eng.last_lexical_sync['mode']} | top={rec_hits[0].file_path if rec_hits else None}",
                flush=True,
            )
        finally:
            subprocess.run(
                ["git", "-C", str(DJANGO_SNAP), "worktree", "remove", "--force", str(wt)],
                check=False, capture_output=True, text=True,
            )

    out_path = CAMP_NEW / "performance/django_incremental_benchmark.json"
    out_path.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"\nSaved Django incremental benchmark to {out_path}")


if __name__ == "__main__":
    main()
