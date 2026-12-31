"""Condition A — Independent Conventional BM25 Repository Retrieval Baseline.

Strictly independent of GraphLox graph expansion, graph ranking, and GraphLox
task understanding. Indexes repository source files into overlapping line chunks,
ranks with standard Okapi BM25 (k1=1.5, b=0.75), deduplicates overlapping spans,
and enforces the exact same TiktokenTokenizer budget.
"""

from __future__ import annotations

import math
import os
import re
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer

_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_EXCLUDED_DIRS = frozenset({
    ".git", ".hg", ".svn", ".graphlox", "__pycache__", ".venv", "venv",
    "node_modules", "dist", "build", ".mypy_cache", ".pytest_cache",
})


def _tokenize(text: str) -> list[str]:
    out: list[str] = []
    for raw in _TOKEN_RE.findall(text):
        low = raw.lower()
        out.append(low)
        # Standard identifier splitting for code search (snake_case & camelCase)
        parts = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", raw).lower().split("_")
        if len(parts) > 1:
            for p in parts:
                if len(p) >= 2:
                    out.append(p)
    return out


@dataclass(frozen=True, slots=True)
class BM25Chunk:
    file_path: str
    start_line: int
    end_line: int
    text: str
    length: int
    tf: Counter[str]


class ConventionalBM25Retriever:
    """Standard Okapi BM25 over overlapping source-file chunks."""

    def __init__(
        self,
        repo_root: Path | str,
        *,
        chunk_lines: int = 60,
        stride_lines: int = 30,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self._root = Path(repo_root).resolve()
        self._chunk_lines = chunk_lines
        self._stride_lines = stride_lines
        self._k1 = k1
        self._b = b
        self._tokenizer = TiktokenTokenizer()
        self._chunks: list[BM25Chunk] = []
        self._df: Counter[str] = Counter()
        self._avgdl: float = 1.0
        self._index_ms: float = 0.0

    def build_index(self) -> float:
        t0 = time.perf_counter()
        chunks: list[BM25Chunk] = []
        df: Counter[str] = Counter()
        total_len = 0

        for dirpath, dirnames, filenames in os.walk(self._root):
            dirnames[:] = sorted(d for d in dirnames if d not in _EXCLUDED_DIRS and not d.startswith(".graphlox"))
            for fname in sorted(filenames):
                if not fname.endswith(".py"):
                    continue
                fpath = Path(dirpath) / fname
                rel = fpath.relative_to(self._root).as_posix()
                try:
                    raw = fpath.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                lines = raw.splitlines()
                if not lines:
                    continue
                path_prefix = rel.replace("/", " ").replace(".py", "")
                n_lines = len(lines)
                start = 0
                while start < n_lines:
                    end = min(n_lines, start + self._chunk_lines)
                    chunk_txt = "\n".join(lines[start:end])
                    toks = _tokenize(path_prefix + "\n" + chunk_txt)
                    if toks:
                        tf = Counter(toks)
                        chunks.append(
                            BM25Chunk(
                                file_path=rel,
                                start_line=start + 1,
                                end_line=end,
                                text=chunk_txt,
                                length=len(toks),
                                tf=tf,
                            )
                        )
                        total_len += len(toks)
                        for term in tf:
                            df[term] += 1
                    if end >= n_lines:
                        break
                    start += self._stride_lines

        self._chunks = chunks
        self._df = df
        self._avgdl = (total_len / len(chunks)) if chunks else 1.0
        self._index_ms = (time.perf_counter() - t0) * 1000.0
        return self._index_ms

    def retrieve(self, task_description: str, *, token_budget: int = 4000) -> dict[str, Any]:
        t0 = time.perf_counter()
        q_terms = list(dict.fromkeys(_tokenize(task_description)))
        n_docs = len(self._chunks)
        idf: dict[str, float] = {}
        for qt in q_terms:
            df_t = self._df.get(qt, 0)
            if df_t > 0:
                idf[qt] = math.log(1.0 + (n_docs - df_t + 0.5) / (df_t + 0.5))

        scored: list[tuple[float, BM25Chunk]] = []
        k1, b, avgdl = self._k1, self._b, self._avgdl
        for ch in self._chunks:
            sc = 0.0
            for qt, idf_val in idf.items():
                f = ch.tf.get(qt, 0)
                if f:
                    sc += idf_val * (f * (k1 + 1.0)) / (f + k1 * (1.0 - b + b * (ch.length / avgdl)))
            if sc > 0.0:
                scored.append((sc, ch))

        scored.sort(key=lambda x: (-x[0], x[1].file_path, x[1].start_line))

        selected_snippets: list[dict[str, Any]] = []
        rendered_parts: list[str] = []
        covered: dict[str, list[tuple[int, int]]] = {}
        used_tokens = 0

        for sc, ch in scored[:200]:
            # Deduplicate overlapping chunks within the same file
            if any(
                not (ch.end_line < s or ch.start_line > e)
                for s, e in covered.get(ch.file_path, ())
            ):
                continue
            numbered = "\n".join(
                f"{ln:4d} | {txt}"
                for ln, txt in enumerate(ch.text.splitlines(), start=ch.start_line)
            )
            block = (
                f"FILE: {ch.file_path} (python)\n"
                f"LINES: {ch.start_line}-{ch.end_line}\n"
                f"SCORE: {sc:.4f}\n"
                f"SOURCE:\n{numbered}"
            )
            btoks = self._tokenizer.count_tokens(block) + 3
            if used_tokens + btoks <= token_budget:
                selected_snippets.append({
                    "file_path": ch.file_path,
                    "start_line": ch.start_line,
                    "end_line": ch.end_line,
                    "score": round(sc, 4),
                    "qualified_name": f"{ch.file_path}:{ch.start_line}-{ch.end_line}",
                })
                rendered_parts.append(block)
                used_tokens += btoks
                covered.setdefault(ch.file_path, []).append((ch.start_line, ch.end_line))

        rendered = "\n---\n".join(rendered_parts)
        exact_tokens = self._tokenizer.count_tokens(rendered) if rendered else 0
        query_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "condition": "A_bm25_baseline",
            "token_budget": token_budget,
            "tokens_used": exact_tokens,
            "index_ms": round(self._index_ms, 2),
            "query_ms": round(query_ms, 2),
            "selected_files": sorted({s["file_path"] for s in selected_snippets}),
            "selected_snippets": selected_snippets,
            "rendered_context": rendered,
        }
