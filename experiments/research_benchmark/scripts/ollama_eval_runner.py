"""Fair Local Ollama Model-Assisted Evaluation Runner (Phase 6 — Hardened).

Features:
- Verified Ollama warmup (`warmup_and_verify_ollama`): loads pinned `qwen2.5-coder:7b`
  with `keep_alive` and verifies loaded state + exact digest via `/api/ps`.
  Warmup duration is recorded separately and never included in generation latency.
- Separate, auditable patch-processing stages:
  1. Extraction (`extract_unified_diff`): fence stripping, CRLF -> LF, trailing newline.
  2. Structural validation (`validate_unified_diff`): headers + hunk count arithmetic.
  3. Isolated worktree application (`apply_patch_in_isolated_worktree`): `git apply --check`,
     actual `git apply`, and `git status --porcelain` verification.
  4. Official SWE-bench Docker test execution (`run_swebench_docker_tests`).
- Strict separate failure taxonomy:
  `extraction_failure` | `validation_failure` | `patch_application_failure` |
  `test_failure` | `environment_failure` | `resolved`.
"""

from __future__ import annotations

import json
import random
import re
import subprocess
import tempfile
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

OLLAMA_BASE = "http://127.0.0.1:11434"
OLLAMA_GENERATE = f"{OLLAMA_BASE}/api/generate"
OLLAMA_PS = f"{OLLAMA_BASE}/api/ps"
DEFAULT_MODEL = "qwen2.5-coder:7b"
EXPECTED_DIGEST = "dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364"

SYSTEM_PROMPT = (
    "You are a senior software engineer fixing a real bug in a Python repository. "
    "Use ONLY the provided issue description and retrieved source context. "
    "Output a valid unified diff (`diff --git a/... b/...`) enclosed in a ```diff code block "
    "that fixes the issue with minimal, targeted changes."
)

GENERATION_OPTIONS: dict[str, Any] = {
    "temperature": 0.0,
    "top_p": 1.0,
    "seed": 42,
    "num_ctx": 8192,
    "num_predict": 2048,
}

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def warmup_and_verify_ollama(
    *,
    model: str = DEFAULT_MODEL,
    expected_digest: str = EXPECTED_DIGEST,
    keep_alive: str = "15m",
    timeout_s: int = 180,
) -> dict[str, Any]:
    """Load *model* into Ollama RAM and verify loaded state + digest via `/api/ps`."""
    t0 = time.perf_counter()
    warmup_payload = {
        "model": model,
        "prompt": "ok",
        "stream": False,
        "keep_alive": keep_alive,
        "options": {**GENERATION_OPTIONS, "num_predict": 1},
    }
    req = urllib.request.Request(
        OLLAMA_GENERATE,
        data=json.dumps(warmup_payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        gen_body = json.loads(resp.read().decode("utf-8"))
    warmup_s = round(time.perf_counter() - t0, 2)

    # Verify loaded model state via /api/ps
    with urllib.request.urlopen(OLLAMA_PS, timeout=15) as ps_resp:
        ps_body = json.loads(ps_resp.read().decode("utf-8"))
    loaded_models = ps_body.get("models") or []
    matched = [m for m in loaded_models if m.get("name") == model or m.get("model") == model]
    if not matched:
        raise RuntimeError(f"Ollama warmup verification failed: {model!r} not found in /api/ps: {loaded_models}")
    actual_digest = matched[0].get("digest", "")
    if expected_digest and actual_digest != expected_digest:
        raise RuntimeError(f"Model digest mismatch: expected {expected_digest}, got {actual_digest}")

    return {
        "verified": True,
        "model": model,
        "digest": actual_digest,
        "keep_alive": keep_alive,
        "warmup_elapsed_s": warmup_s,
        "load_duration_ms": round((gen_body.get("load_duration") or 0) / 1e6, 2),
        "size_vram": matched[0].get("size_vram"),
        "size": matched[0].get("size"),
        "expires_at": matched[0].get("expires_at"),
    }


def build_user_prompt(task_description: str, rendered_context: str) -> str:
    return (
        "## Issue Description\n"
        f"{task_description.strip()}\n\n"
        "## Retrieved Repository Context\n"
        f"{rendered_context.strip()}\n\n"
        "## Instructions\n"
        "Provide a minimal unified diff patch inside a ```diff ... ``` block that resolves the issue."
    )


def extract_unified_diff(response_text: str) -> tuple[str | None, str]:
    """Extract unified diff from raw LLM response, normalizing line endings."""
    clean = response_text.replace("\r\n", "\n").replace("\r", "\n")
    m = re.search(r"```(?:diff|patch)?\s*\n(.*?)```", clean, re.DOTALL)
    candidate: str | None = None
    source = "none"
    if m and ("--- " in m.group(1) and "+++ " in m.group(1)):
        candidate = m.group(1).strip()
        source = "fenced_block"
    elif "--- " in clean and "+++ " in clean:
        idx = clean.find("diff --git")
        if idx == -1:
            idx = clean.find("--- ")
        candidate = clean[idx:].strip()
        source = "unfenced_diff"
    if not candidate:
        return None, "No unified diff found in model response"
    return candidate + "\n", f"extracted_via_{source}"


def validate_unified_diff(patch_text: str) -> tuple[bool, list[str]]:
    """Validate unified diff headers and hunk line-count arithmetic."""
    errors: list[str] = []
    lines = patch_text.splitlines()
    has_old = any(l.startswith("--- ") for l in lines)
    has_new = any(l.startswith("+++ ") for l in lines)
    if not has_old or not has_new:
        errors.append("Missing '--- ' or '+++ ' file headers")
    hunks_found = 0
    i = 0
    while i < len(lines):
        m = _HUNK_RE.match(lines[i])
        if not m:
            i += 1
            continue
        hunks_found += 1
        exp_old = int(m.group(2)) if m.group(2) is not None else 1
        exp_new = int(m.group(4)) if m.group(4) is not None else 1
        act_old = 0
        act_new = 0
        i += 1
        while i < len(lines):
            ln = lines[i]
            if ln.startswith(("diff --git ", "--- ", "+++ ", "@@ ")):
                break
            if ln.startswith("\\ No newline"):
                i += 1
                continue
            if ln.startswith("-"):
                act_old += 1
            elif ln.startswith("+"):
                act_new += 1
            elif ln.startswith(" ") or ln == "":
                act_old += 1
                act_new += 1
            else:
                errors.append(f"Unexpected hunk line prefix at line {i + 1}: {ln[:40]!r}")
                break
            i += 1
        if act_old != exp_old or act_new != exp_new:
            errors.append(
                f"Hunk #{hunks_found} count mismatch: header (-{exp_old},+{exp_new}) vs body (-{act_old},+{act_new})"
            )
    if hunks_found == 0:
        errors.append("No @@ hunk headers found")
    return (len(errors) == 0, errors)


def apply_patch_in_isolated_worktree(snapshot_path: Path, patch_text: str) -> dict[str, Any]:
    """Run `git apply --check`, actual `git apply`, and `git status --porcelain` in an isolated worktree."""
    with tempfile.TemporaryDirectory(prefix="graphlox_p6_wt_") as td:
        wt_dir = Path(td) / "worktree"
        try:
            subprocess.run(
                ["git", "-C", str(snapshot_path), "worktree", "add", "--detach", str(wt_dir), "HEAD"],
                capture_output=True, text=True, check=True, timeout=30,
            )
            chk = subprocess.run(
                ["git", "-C", str(wt_dir), "apply", "--check", "-"],
                input=patch_text, capture_output=True, text=True, timeout=30,
            )
            if chk.returncode != 0:
                return {
                    "check_exit_code": chk.returncode,
                    "check_stderr": (chk.stderr or chk.stdout).strip(),
                    "apply_exit_code": None,
                    "apply_stderr": "",
                    "applied": False,
                    "modified_files": [],
                }
            app = subprocess.run(
                ["git", "-C", str(wt_dir), "apply", "-"],
                input=patch_text, capture_output=True, text=True, timeout=30,
            )
            st = subprocess.run(
                ["git", "-C", str(wt_dir), "status", "--porcelain"],
                capture_output=True, text=True, timeout=30,
            )
            mod_files = [ln[3:].strip() for ln in st.stdout.splitlines() if ln.strip()]
            return {
                "check_exit_code": chk.returncode,
                "check_stderr": (chk.stderr or chk.stdout).strip(),
                "apply_exit_code": app.returncode,
                "apply_stderr": (app.stderr or app.stdout).strip(),
                "applied": (app.returncode == 0 and len(mod_files) > 0),
                "modified_files": mod_files,
            }
        finally:
            subprocess.run(
                ["git", "-C", str(snapshot_path), "worktree", "remove", "--force", str(wt_dir)],
                capture_output=True, text=True, timeout=30,
            )


def _normalize_django_test_cmd(test_command: str) -> str:
    """Convert `tests/foo/bar.py` target to Django `foo.bar` dotted label if needed."""
    parts = test_command.split()
    out = []
    for p in parts:
        if p.startswith("tests/") and p.endswith(".py"):
            out.append(p[len("tests/") : -len(".py")].replace("/", "."))
        else:
            out.append(p)
    return " ".join(out)


def run_swebench_docker_tests(
    *,
    docker_image: str,
    patch_text: str,
    test_command: str,
    fail_to_pass_tests: list[str],
    timeout_s: int = 180,
) -> dict[str, Any]:
    """Apply *patch_text* inside an isolated SWE-bench Docker container and run Django tests."""
    norm_cmd = _normalize_django_test_cmd(test_command)
    with tempfile.TemporaryDirectory(prefix="graphlox_p6_dk_") as td:
        patch_file = Path(td) / "model.patch"
        patch_file.write_text(patch_text, encoding="utf-8")
        shell_cmd = (
            "set -e; cd /testbed; "
            "git apply /tmp/patch_dir/model.patch; "
            f"/opt/miniconda3/envs/testbed/bin/python {norm_cmd.lstrip('./')}"
        )
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                [
                    "docker", "run", "--rm",
                    "-v", f"{td}:/tmp/patch_dir:ro",
                    docker_image,
                    "bash", "-lc", shell_cmd,
                ],
                capture_output=True, text=True, timeout=timeout_s,
            )
            elapsed_s = round(time.perf_counter() - t0, 2)
            combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
            passed = (proc.returncode == 0)
            return {
                "executed": True,
                "docker_image": docker_image,
                "command": norm_cmd,
                "exit_code": proc.returncode,
                "passed": passed,
                "elapsed_s": elapsed_s,
                "fail_to_pass_count": len(fail_to_pass_tests),
                "output_tail": combined[-4000:],
            }
        except subprocess.TimeoutExpired as exc:
            return {
                "executed": True,
                "docker_image": docker_image,
                "command": norm_cmd,
                "exit_code": -1,
                "passed": False,
                "elapsed_s": round(time.perf_counter() - t0, 2),
                "error": f"Docker test timeout after {timeout_s}s",
                "output_tail": str(exc.stderr or "")[-2000:],
            }
        except Exception as exc:
            return {
                "executed": False,
                "docker_image": docker_image,
                "command": norm_cmd,
                "exit_code": -1,
                "passed": False,
                "elapsed_s": round(time.perf_counter() - t0, 2),
                "error": str(exc),
                "output_tail": "",
            }


def run_single_ollama_eval(
    *,
    task_id: str,
    condition: str,
    snapshot_path: Path,
    task_description: str,
    rendered_context: str,
    context_tokens: int,
    docker_image: str,
    test_command: str,
    fail_to_pass_tests: list[str],
    model: str = DEFAULT_MODEL,
    keep_alive: str = "15m",
    timeout_s: int = 300,
) -> dict[str, Any]:
    run_id = f"{task_id}__{condition}__{int(time.time())}"
    prompt = build_user_prompt(task_description, rendered_context)
    payload = {
        "model": model,
        "system": SYSTEM_PROMPT,
        "prompt": prompt,
        "stream": False,
        "keep_alive": keep_alive,
        "options": GENERATION_OPTIONS,
    }
    req = urllib.request.Request(
        OLLAMA_GENERATE,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        return {
            "run_id": run_id,
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "task_id": task_id,
            "condition": condition,
            "model": model,
            "options": GENERATION_OPTIONS,
            "context_tokens": context_tokens,
            "classification": "environment_failure",
            "error": str(exc),
            "wall_elapsed_s": round(time.perf_counter() - t0, 2),
        }

    wall_s = round(time.perf_counter() - t0, 2)
    raw_resp = body.get("response", "")
    patch, extract_note = extract_unified_diff(raw_resp)
    val_ok = False
    val_errors: list[str] = []
    app_res: dict[str, Any] = {"applied": False}
    test_res: dict[str, Any] = {"executed": False, "passed": False}

    if patch is None:
        classification = "extraction_failure"
    else:
        val_ok, val_errors = validate_unified_diff(patch)
        if not val_ok:
            classification = "validation_failure"
        else:
            app_res = apply_patch_in_isolated_worktree(snapshot_path, patch)
            if not app_res["applied"]:
                classification = "patch_application_failure"
            else:
                test_res = run_swebench_docker_tests(
                    docker_image=docker_image,
                    patch_text=patch,
                    test_command=test_command,
                    fail_to_pass_tests=fail_to_pass_tests,
                )
                if not test_res["executed"]:
                    classification = "environment_failure"
                elif test_res["passed"]:
                    classification = "resolved"
                else:
                    classification = "test_failure"

    return {
        "run_id": run_id,
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "task_id": task_id,
        "condition": condition,
        "model": body.get("model", model),
        "options": GENERATION_OPTIONS,
        "context_tokens": context_tokens,
        "prompt_eval_count": body.get("prompt_eval_count"),
        "eval_count": body.get("eval_count"),
        "prompt_eval_duration_ms": round((body.get("prompt_eval_duration") or 0) / 1e6, 2),
        "eval_duration_ms": round((body.get("eval_duration") or 0) / 1e6, 2),
        "total_duration_ms": round((body.get("total_duration") or 0) / 1e6, 2),
        "wall_elapsed_s": wall_s,
        "extract_note": extract_note,
        "patch_extracted": patch is not None,
        "patch_valid": val_ok,
        "validation_errors": val_errors,
        "patch_application": app_res,
        "test_result": test_res,
        "classification": classification,
        "raw_response": raw_resp,
        "extracted_patch": patch,
    }


def randomized_condition_order(task_id: str, seed: int = 42) -> tuple[str, str]:
    rng = random.Random(f"{seed}:{task_id}")
    order = ["A_bm25_baseline", "B_graphlox_v26"]
    rng.shuffle(order)
    return (order[0], order[1])
