"""Deep Forensic & Context-Coverage Analyzer for ALL 30 Existing Runs (`ollama_dev_10`).

Reconstructs every single one of the 30 runs end-to-end:
1. Exact gold files, gold symbols, and AST-verified gold symbol line spans in the snapshot.
2. Exact context delivered to the model:
   - Gold file coverage, gold symbol coverage, **exact gold symbol source-line coverage**!
   - Enclosing class/function completeness, import coverage, related test coverage,
     irrelevant-file token ratio, duplication ratio, gold-file position in context.
3. Exact patch pipeline trace:
   - Did the model target a gold file?
   - Did the model copy line-number prefixes (`123 | `)?
   - Did the model get truncated (`eval_count == 1024`)?
   - Exact validator errors & `git apply --check` stderr!
   - Counterfactual diagnostic (OFFLINE ONLY, never modifies original runs):
     If ONLY hunk line counts were recomputed on invalid diffs, how many would pass `git apply --check`?
     How many fail because context lines don't match the snapshot?
4. Assigns primary + secondary `RC-CODE-01`..`RC-CODE-09` taxonomy and earliest failure point.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

CAMP_OLD = Path("experiments/research_benchmark/overnight_full_campaign")
CAMP_NEW = Path("experiments/research_benchmark/coding_reliability_campaign")

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$")


def _extract_symbol_spans(py_file: Path, target_syms: list[str]) -> dict[str, tuple[int, int, str]]:
    """Find exact (start_line, end_line, kind) of gold symbols inside *py_file* via Python AST."""
    if not py_file.is_file():
        return {}
    try:
        tree = ast.parse(py_file.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return {}
    wanted = {s.split(".")[-1].strip().lower(): s for s in target_syms}
    found: dict[str, tuple[int, int, str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            low = node.name.lower()
            if low in wanted:
                orig = wanted[low]
                s = getattr(node, "lineno", 1)
                e = getattr(node, "end_lineno", s)
                kind = "class" if isinstance(node, ast.ClassDef) else "func"
                # Prefer first match or longer body if duplicate
                if orig not in found or (e - s) > (found[orig][1] - found[orig][0]):
                    found[orig] = (s, e, kind)
    return found


def _extract_delivered_lines_by_file(rendered_context: str, condition: str) -> dict[str, set[int]]:
    """Parse exact delivered line numbers per file from BM25, v2.7, and v2.8 contexts."""
    delivered: dict[str, set[int]] = defaultdict(set)
    cur_file: str | None = None
    for line in rendered_context.splitlines():
        if line.startswith("FILE: "):
            # Format: `FILE: path/to/file.py (python) | ...` or `FILE: path/to/file.py | ...`
            rest = line[len("FILE: "):].strip()
            cur_file = rest.split(" ")[0].strip()
            continue
        if line.startswith("# FILE: "):
            cur_file = line[len("# FILE: "):].strip().split(" ")[0]
            continue
        if cur_file:
            m = re.match(r"^\s*(\d+)\s*\|", line)
            if m:
                delivered[cur_file].add(int(m.group(1)))
    return delivered


def _extract_patch_target_files(patch_text: str | None) -> list[str]:
    if not patch_text:
        return []
    files: list[str] = []
    for ln in patch_text.splitlines():
        if ln.startswith("+++ "):
            p = ln[4:].strip().split("\t")[0]
            if p.startswith(("b/", "a/")):
                p = p[2:]
            if p and p != "/dev/null" and p not in files:
                files.append(p)
    return files


def _recompute_hunk_counts_only(patch_text: str) -> str:
    """Offline diagnostic ONLY: recompute @@ -a,b +c,d @@ counts without touching code lines."""
    lines = patch_text.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        m = _HUNK_RE.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        old_start = int(m.group(1))
        new_start = int(m.group(3))
        tail = m.group(5)
        body: list[str] = []
        old_c = 0
        new_c = 0
        i += 1
        while i < len(lines):
            ln = lines[i]
            if ln.startswith(("diff --git ", "--- ", "+++ ", "@@ ")):
                break
            body.append(ln)
            if ln.startswith("\\ No newline"):
                pass
            elif ln.startswith("-"):
                old_c += 1
            elif ln.startswith("+"):
                new_c += 1
            else:
                # ensure blank line inside hunk has space prefix? keep exact body!
                old_c += 1
                new_c += 1
            i += 1
        out.append(f"@@ -{old_start},{old_c} +{new_start},{new_c} @@{tail}")
        out.extend(body)
    return "\n".join(out) + "\n"


def _git_apply_check(snap: Path, patch_text: str) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="forensic_wt_") as td:
        wt = Path(td) / "wt"
        subprocess.run(["git", "-C", str(snap), "worktree", "add", "--detach", str(wt), "HEAD"], check=True, capture_output=True)
        try:
            p = subprocess.run(["git", "-C", str(wt), "apply", "--check", "-"], input=patch_text, capture_output=True, text=True)
            return p.returncode == 0, (p.stderr or p.stdout).strip()
        finally:
            subprocess.run(["git", "-C", str(snap), "worktree", "remove", "--force", str(wt)], check=False, capture_output=True)


def main() -> None:
    tasks = {t["task_id"]: t for t in json.loads((CAMP_OLD / "manifests/tasks_public_80.json").read_text())}
    gt_all = json.loads((CAMP_OLD / "manifests/ground_truth_80_eval_only.json").read_text())

    run_files = sorted((CAMP_OLD / "model_evaluation/ollama_dev_10").glob("*.json"))
    print(f"Inspecting {len(run_files)} raw run records from ollama_dev_10...\n")

    records: list[dict[str, Any]] = []
    prim_counter = Counter()
    sec_counter = Counter()
    by_cond = defaultdict(list)

    for rf in run_files:
        rec = json.loads(rf.read_text(encoding="utf-8"))
        tid = rec["task_id"]
        cond = rec["condition"]
        task = tasks[tid]
        gt = gt_all[tid]
        snap = Path(task["snapshot_path"])

        ret_rec = json.loads((CAMP_OLD / "retrieval/raw" / tid / f"{cond}_b2000.json").read_text(encoding="utf-8"))
        ret = ret_rec["retrieval"]
        rendered = ret["rendered_context"]
        sel_files = ret["selected_files"]
        gold_files = gt["expected_files_evaluation_only"]
        gold_syms = gt["expected_symbols_evaluation_only"]
        test_files = gt.get("test_files", [])

        # 1. Compute exact gold-symbol source-line coverage
        delivered_lines = _extract_delivered_lines_by_file(rendered, cond)
        gold_sym_spans: dict[str, dict[str, Any]] = {}
        total_gold_sym_lines = 0
        covered_gold_sym_lines = 0
        full_gold_syms_covered = 0
        partial_gold_syms_covered = 0

        for gf in gold_files:
            spans = _extract_symbol_spans(snap / gf, gold_syms)
            dl = delivered_lines.get(gf, set())
            for sym, (s, e, kind) in spans.items():
                span_lines = set(range(s, e + 1))
                hit = len(span_lines & dl)
                total_gold_sym_lines += len(span_lines)
                covered_gold_sym_lines += hit
                if hit == len(span_lines) and len(span_lines) > 0:
                    full_gold_syms_covered += 1
                elif hit > 0:
                    partial_gold_syms_covered += 1
                gold_sym_spans[f"{gf}::{sym}"] = {
                    "start": s, "end": e, "kind": kind,
                    "total_lines": len(span_lines), "covered_lines": hit,
                    "coverage_ratio": round(hit / max(1, len(span_lines)), 3),
                }

        gold_line_cov = round(covered_gold_sym_lines / total_gold_sym_lines, 4) if total_gold_sym_lines else 0.0

        # Context metrics: irrelevant file ratio, imports included, tests included, line-prefix presence, gold rank
        ctx_blocks = rendered.split("\n---\n") if "\n---\n" in rendered else rendered.split("\nFILE: ")
        irrel_chars = 0
        gold_chars = 0
        first_gold_pos = None
        for idx_b, blk in enumerate(ctx_blocks, start=1):
            is_gold_blk = any(gf in blk.splitlines()[0] for gf in gold_files) if blk.splitlines() else False
            if is_gold_blk:
                gold_chars += len(blk)
                if first_gold_pos is None:
                    first_gold_pos = idx_b
            else:
                irrel_chars += len(blk)
        irrel_ratio = round(irrel_chars / max(1, irrel_chars + gold_chars), 4)
        has_imports_hdr = ("IMPORTS:" in rendered) or any(
            any(ln <= 25 for ln in delivered_lines.get(gf, set())) for gf in gold_files
        )
        has_test_ctx = any(tf in sel_files or "test" in sf.lower() for sf in sel_files for tf in (test_files or [""]))
        has_line_prefixes = bool(re.search(r"^\s*\d+\s*\|", rendered, re.MULTILINE))
        has_synthetic_comment = "# enclosing class" in rendered

        # 2. Patch forensics
        raw_resp = rec["generation"].get("raw_response", "")
        eval_cnt = rec["generation"].get("eval_count") or 0
        truncated = (eval_cnt >= 1020)
        patch = rec.get("extracted_patch") or ""
        patch_files = _extract_patch_target_files(patch)
        targets_gold_file = any(pf in gold_files for pf in patch_files)
        targets_existing_file = all((snap / pf).is_file() for pf in patch_files) if patch_files else False
        copied_line_prefix = bool(re.search(r"^[ +-]\s*\d+\s*\|", patch, re.MULTILINE))

        val_ok = rec["patch_valid"]
        val_errs = rec.get("validation_errors", [])
        app_ok = rec["patch_application"].get("applied", False)
        apply_stderr = rec["patch_application"].get("check_stderr") or rec["patch_application"].get("apply_stderr") or ""

        # Counterfactual: if ONLY hunk counts were fixed on invalid diffs, would git apply succeed?
        recomputed_applies = False
        recomputed_stderr = ""
        if not val_ok and patch:
            fixed_p = _recompute_hunk_counts_only(patch)
            recomputed_applies, recomputed_stderr = _git_apply_check(snap, fixed_p)
        elif val_ok and not app_ok:
            recomputed_stderr = apply_stderr

        # 3. Assign Primary & Secondary RC-CODE-01..09 + Earliest Failure Point
        file_rec = rec["retrieval_summary"]["file_recall"]
        secondaries: list[str] = []
        if file_rec == 0.0:
            primary = "RC-CODE-01"
            earliest = "retrieval_missed_all_gold_files"
            if not val_ok:
                secondaries.append("RC-CODE-05")
            elif not app_ok:
                secondaries.append("RC-CODE-07")
            else:
                secondaries.append("RC-CODE-08")
        elif gold_line_cov == 0.0 and total_gold_sym_lines > 0:
            primary = "RC-CODE-02"
            earliest = "context_hit_file_but_missed_gold_symbol_lines"
            if not val_ok:
                secondaries.append("RC-CODE-05")
            elif not app_ok:
                secondaries.append("RC-CODE-07")
            else:
                secondaries.append("RC-CODE-08")
        else:
            # Gold file AND at least some gold symbol lines were delivered!
            if not val_ok:
                primary = "RC-CODE-05"
                earliest = "unified_diff_hunk_arithmetic_error"
                if not recomputed_applies:
                    secondaries.append("RC-CODE-07")
                if gold_line_cov < 0.7:
                    secondaries.append("RC-CODE-02")
                if not targets_gold_file:
                    secondaries.append("RC-CODE-04")
            elif not app_ok:
                primary = "RC-CODE-07"
                earliest = "git_apply_context_mismatch"
                if gold_line_cov < 0.7:
                    secondaries.append("RC-CODE-02")
                if not targets_gold_file:
                    secondaries.append("RC-CODE-04")
            else:
                primary = "RC-CODE-08"
                earliest = "official_fail_to_pass_test_failed"
                secondaries.append("RC-CODE-04")

        prim_counter[primary] += 1
        for s in secondaries:
            sec_counter[s] += 1

        row = {
            "task_id": tid,
            "repository_id": rec["repository_id"],
            "condition": cond,
            "classification": rec["classification"],
            "earliest_failure_point": earliest,
            "primary_rc": primary,
            "secondary_rcs": secondaries,
            "retrieval": {
                "gold_files": gold_files,
                "selected_files": sel_files,
                "file_recall": file_rec,
                "file_f1": rec["retrieval_summary"]["file_f1"],
                "symbol_recall": rec["retrieval_summary"]["symbol_recall"],
            },
            "context_coverage": {
                "tokens_used": ret["tokens_used"],
                "prompt_tokens_ollama": rec["generation"].get("prompt_eval_count"),
                "gold_symbols_found_in_ast": len(gold_sym_spans),
                "full_gold_syms_covered": full_gold_syms_covered,
                "partial_gold_syms_covered": partial_gold_syms_covered,
                "total_gold_sym_lines": total_gold_sym_lines,
                "covered_gold_sym_lines": covered_gold_sym_lines,
                "gold_sym_line_coverage": gold_line_cov,
                "first_gold_block_rank": first_gold_pos,
                "irrelevant_char_ratio": irrel_ratio,
                "has_imports": has_imports_hdr,
                "has_test_context": has_test_ctx,
                "has_line_prefixes": has_line_prefixes,
                "has_synthetic_enclosing_comment": has_synthetic_comment,
                "gold_sym_details": gold_sym_spans,
            },
            "patch_forensics": {
                "completion_tokens": eval_cnt,
                "truncated": truncated,
                "patch_target_files": patch_files,
                "targets_gold_file": targets_gold_file,
                "targets_existing_file": targets_existing_file,
                "copied_line_number_prefix": copied_line_prefix,
                "patch_valid": val_ok,
                "validation_errors": val_errs,
                "patch_applied": app_ok,
                "git_apply_stderr": apply_stderr[:240],
                "counterfactual_hunk_fix_applies": recomputed_applies,
                "counterfactual_stderr": recomputed_stderr[:240],
            },
        }
        records.append(row)
        by_cond[cond].append(row)

    out_path = CAMP_NEW / "forensics/forensic_30_runs.json"
    out_path.write_text(json.dumps(records, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print("=== PRIMARY FAILURE TAXONOMY (30 RUNS) ===")
    for k, v in sorted(prim_counter.items()):
        print(f"  {k}: {v}/30 ({v/30*100:.1f}%)")
    print("\n=== BY CONDITION SUMMARY ===")
    for cond in ("A_bm25_baseline", "C_graphlox_v27", "D_graphlox_v28"):
        sub = by_cond[cond]
        n = len(sub)
        avg_frec = sum(r["retrieval"]["file_recall"] for r in sub) / n
        avg_lcov = sum(r["context_coverage"]["gold_sym_line_coverage"] for r in sub) / n
        avg_irr = sum(r["context_coverage"]["irrelevant_char_ratio"] for r in sub) / n
        tgt_gold = sum(1 for r in sub if r["patch_forensics"]["targets_gold_file"])
        tgt_exist = sum(1 for r in sub if r["patch_forensics"]["targets_existing_file"])
        copied_pfx = sum(1 for r in sub if r["patch_forensics"]["copied_line_number_prefix"])
        trunc = sum(1 for r in sub if r["patch_forensics"]["truncated"])
        cf_apply = sum(1 for r in sub if r["patch_forensics"]["counterfactual_hunk_fix_applies"])
        prim_c = Counter(r["primary_rc"] for r in sub)
        print(
            f"  {cond:16s} | FileRec={avg_frec*100:5.1f}% | GoldSymLineCov={avg_lcov*100:5.1f}% | Irrel={avg_irr*100:4.1f}% "
            f"| TgtGold={tgt_gold}/10 TgtExist={tgt_exist}/10 | CopiedPfx={copied_pfx} Trunc={trunc} "
            f"| HunkFixOnlyApplies={cf_apply} | Prim={dict(prim_c)}"
        )

    print("\n=== PER-RUN TIMELINE TABLE (v2.8 & ALL 30) ===")
    for r in records:
        cc = r["context_coverage"]
        pf = r["patch_forensics"]
        print(
            f"  {r['task_id']:32s} | {r['condition'][:6]} | {r['primary_rc']} ({r['earliest_failure_point']:42s}) "
            f"| FRec={r['retrieval']['file_recall']:.2f} LineCov={cc['gold_sym_line_coverage']:.2f} "
            f"| TgtGold={int(pf['targets_gold_file'])} Exist={int(pf['targets_existing_file'])} "
            f"Val={int(pf['patch_valid'])} App={int(pf['patch_applied'])} CFApp={int(pf['counterfactual_hunk_fix_applies'])} "
            f"| err={pf['git_apply_stderr'][:55] or pf['counterfactual_stderr'][:55]}"
        )


if __name__ == "__main__":
    main()
