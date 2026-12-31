"""Step 6: Grounded Failure Analysis & Revision Controller (`revision_controller.py`).

Instead of blind retries, inspects the exact failure reason:
1. If a `SEARCH` block failed verbatim match -> uses `RepositoryExplorer.find_closest_anchor_lines()`
   to fetch the EXACT real disk lines around the closest anchor in that file!
2. If a SyntaxError occurred -> fetches exact lines around the syntax error!
3. If existing base-repo tests failed -> extracts the concise failing test names & traceback
   (and fetches exact disk lines for any failing source file mentioned in the traceback!).
"""

from __future__ import annotations

import re
from typing import Any

from graphlox.product.v28_coding_reliability.patch_pipeline import SearchReplaceEdit
from graphlox.product.v30_coding_intelligence.repository_explorer import RepositoryExplorer

_TRACE_FILE_LINE_RE = re.compile(r'File "([^"]+\.py)", line (\d+)')


class RevisionController:
    """Builds grounded revision feedback with real disk snippets (no blind retries!)."""

    def build_revision_prompt(
        self,
        *,
        issue_description: str,
        plan_summary: str,
        previous_response: str,
        failure_errors: list[str],
        failed_edits: list[SearchReplaceEdit],
        test_output_tail: str,
        explorer: RepositoryExplorer,
        base_context: str,
    ) -> tuple[str, str]:
        """Return `(revision_user_prompt, grounded_extra_context_added)`."""
        grounded_snippets: list[str] = []

        # Case A: Ground failed SEARCH anchors with exact real lines from disk!
        for ed in failed_edits[:3]:
            snip = explorer.find_closest_anchor_lines(ed.file_path, ed.search_block, window_lines=38)
            if snip and snip not in grounded_snippets:
                grounded_snippets.append(snip)

        # Case B: Ground tracebacks / syntax errors with exact real lines from disk!
        if test_output_tail:
            for raw_fp, ln_str in _TRACE_FILE_LINE_RE.findall(test_output_tail)[-3:]:
                rel = raw_fp.replace("/testbed/", "").lstrip("/")
                if "site-packages" in rel or "/lib/python" in rel:
                    continue
                ln_i = int(ln_str)
                snip = explorer.read_file_lines(rel, max(1, ln_i - 15), ln_i + 15)
                if snip and snip not in grounded_snippets:
                    grounded_snippets.append(snip)

        extra_ctx = "\n---\n".join(grounded_snippets)
        err_block = "\n".join(f"- {e}" for e in failure_errors[:6])
        test_excerpt = ""
        if test_output_tail:
            # Keep last 25 informative lines of test output
            t_lines = [l for l in test_output_tail.splitlines() if l.strip()][-25:]
            test_excerpt = "\n## Existing Test Failure Output\n```\n" + "\n".join(t_lines) + "\n```\n"

        ctx_section = (
            f"## EXACT Verbatim Lines on Disk Around Failure (copy SEARCH lines 100% verbatim!)\n{extra_ctx}\n"
            if extra_ctx
            else f"## Retrieved Source Context\n{base_context[:4000]}\n"
        )

        prompt = (
            f"## Issue Summary\n{issue_description.strip()[:1200]}\n\n"
            f"## Implementation Plan\n{plan_summary}\n\n"
            f"## What Failed in Your Previous Attempt\n{err_block}\n"
            f"{test_excerpt}\n"
            f"{ctx_section}\n"
            "## Revision Instructions\n"
            "Fix the error above and output ONLY corrected `FILE:` / `<<<SEARCH` / `===` / `>>>END` block(s). "
            "Copy every SEARCH line 100% verbatim from the disk source shown above (WITHOUT line numbers like `123 | `)."
        )
        return prompt, extra_ctx
