"""Strict Budget-Guarded Anthropic Messages Adapter for GraphLox Claude Sonnet 5.6 Evaluation.

Reuses GraphLox's existing `CredentialRedactor`, `_http_post_json`, `SpendingLimitConfig`,
and `SpendingLimitExceededError` without modifying any frozen GraphLox research file.

Key guarantees:
- Locks exact model `claude-sonnet-5-6` with zero silent fallback.
- Reads `ANTHROPIC_API_KEY` strictly from environment; never prints or writes secrets.
- Omits deprecated `temperature` parameter (verified HTTP 400 on `claude-sonnet-5-6` in Phase 2).
- Enforces hard cumulative USD ceiling ($4.50 safe stop threshold below $5.00 credit limit)
  BEFORE every request using conservative worst-case input + max_tokens cost reservation.
- Persists every request's exact provider-reported usage, request_id, returned model,
  latency, and USD cost to `api_usage_ledger.jsonl` immediately on completion.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from graphlox.live_eval.providers import CredentialRedactor, _http_post_json
from graphlox.live_eval.spending import SpendingLimitConfig, SpendingLimitExceededError
from graphlox.optimization.tokenizer import TiktokenTokenizer

LOCKED_MODEL_ID = "claude-sonnet-5-6"
ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"

# Official Anthropic Claude Sonnet 5.6 standard API pricing (USD per 1M tokens)
SONNET_56_PRICING = SpendingLimitConfig(
    max_usd_per_run=0.35,
    max_cumulative_usd=4.50,  # Hard safe stop $0.50 below $5.00 credit ceiling
    input_cost_per_1m_usd=2.00,
    output_cost_per_1m_usd=10.00,
    cache_read_cost_per_1m_usd=0.10,
    cache_creation_cost_per_1m_usd=2.50,
)

# Adaptive-thinking headroom added strictly inside the Anthropic adapter because
# `claude-sonnet-5-6` enforces adaptive thinking (HTTP 400 on thinking.type=disabled)
# and counts thinking_tokens inside `max_tokens`. Frozen v3.1 callers pass visible-text
# budgets (320 / 440 / 1280); adding 2048 headroom with effort="low" preserves frozen
# v3.1 untouched while allowing full visible JSON / SEARCH-REPLACE output.
ADAPTIVE_THINKING_HEADROOM_TOKENS = 2048
ADAPTIVE_THINKING_EFFORT = "low"


@dataclass
class LedgerSummary:
    requests_count: int
    total_input_tokens: int
    total_output_tokens: int
    total_cache_read_tokens: int
    total_cache_creation_tokens: int
    total_cost_usd: float
    remaining_safe_budget_usd: float
    remaining_hard_credit_usd: float


class BudgetGuardedAnthropicCaller:
    """Persistent, fail-closed, budget-guarded callable matching `V31CodingOrchestrator.run(llm_call=...)`."""

    def __init__(
        self,
        *,
        ledger_path: Path,
        model_id: str = LOCKED_MODEL_ID,
        pricing: SpendingLimitConfig = SONNET_56_PRICING,
        hard_credit_usd: float = 5.00,
        timeout_seconds: float = 180.0,
    ) -> None:
        if model_id != LOCKED_MODEL_ID:
            raise ValueError(f"Model is strictly locked to {LOCKED_MODEL_ID!r}, got {model_id!r}")
        self._ledger_path = Path(ledger_path)
        self._ledger_path.parent.mkdir(parents=True, exist_ok=True)
        self._model_id = model_id
        self._pricing = pricing
        self._hard_credit_usd = hard_credit_usd
        self._timeout_seconds = timeout_seconds
        self._tok = TiktokenTokenizer()
        self._current_task_id: str = "unspecified"
        self._current_split: str = "unspecified"
        self._cumulative_usd: float = self._load_prior_spend()

    def set_context(self, *, task_id: str, split: str) -> None:
        self._current_task_id = task_id
        self._current_split = split

    def _load_prior_spend(self) -> float:
        if not self._ledger_path.is_file():
            return 0.0
        total = 0.0
        for line in self._ledger_path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s:
                continue
            obj = json.loads(s)
            total += float(obj.get("actual_cost_usd") or 0.0)
        return total

    def summary(self) -> LedgerSummary:
        reqs = inp = out = cr = cc = 0
        cost = 0.0
        if self._ledger_path.is_file():
            for line in self._ledger_path.read_text(encoding="utf-8").splitlines():
                s = line.strip()
                if not s:
                    continue
                o = json.loads(s)
                reqs += 1
                inp += int(o.get("input_tokens") or 0)
                out += int(o.get("output_tokens") or 0)
                cr += int(o.get("cache_read_input_tokens") or 0)
                cc += int(o.get("cache_creation_input_tokens") or 0)
                cost += float(o.get("actual_cost_usd") or 0.0)
        cap = float(self._pricing.max_cumulative_usd or 4.50)
        return LedgerSummary(
            requests_count=reqs,
            total_input_tokens=inp,
            total_output_tokens=out,
            total_cache_read_tokens=cr,
            total_cache_creation_tokens=cc,
            total_cost_usd=round(cost, 6),
            remaining_safe_budget_usd=round(max(0.0, cap - cost), 6),
            remaining_hard_credit_usd=round(max(0.0, self._hard_credit_usd - cost), 6),
        )

    def estimate_worst_case_cost(self, system_prompt: str, user_prompt: str, max_tokens: int) -> tuple[int, float]:
        """Conservative pre-call worst-case token & USD estimate."""
        raw_text = f"{system_prompt}\n{user_prompt}"
        est_in = max(int(self._tok.count_tokens(raw_text) * 1.25) + 64, len(raw_text) // 3)
        worst = self._pricing.estimate_worst_case_run_usd(
            estimated_input_tokens=est_in,
            max_output_tokens=max_tokens,
        )
        assert worst is not None
        return est_in, worst

    def check_budget_before_call(self, system_prompt: str, user_prompt: str, max_tokens: int) -> tuple[int, float]:
        """Fail closed BEFORE any HTTP call if worst-case cost could exceed per-run or cumulative cap."""
        est_in, worst_usd = self.estimate_worst_case_cost(system_prompt, user_prompt, max_tokens)
        if self._pricing.max_usd_per_run is not None and worst_usd > self._pricing.max_usd_per_run:
            raise SpendingLimitExceededError(
                f"Estimated request worst-case cost ${worst_usd:.5f} exceeds per-call cap ${self._pricing.max_usd_per_run:.4f}",
                limit_type="per_run",
                current_cumulative_usd=self._cumulative_usd,
                estimated_next_run_usd=worst_usd,
                cap_usd=self._pricing.max_usd_per_run,
            )
        cap = float(self._pricing.max_cumulative_usd or 4.50)
        if self._cumulative_usd + worst_usd > cap:
            raise SpendingLimitExceededError(
                f"Projected cumulative spend ${self._cumulative_usd + worst_usd:.5f} exceeds safe cap ${cap:.2f}",
                limit_type="cumulative",
                current_cumulative_usd=self._cumulative_usd,
                estimated_next_run_usd=worst_usd,
                cap_usd=cap,
            )
        return est_in, worst_usd

    def can_afford_task(self, estimated_task_worst_case_usd: float = 0.25) -> bool:
        cap = float(self._pricing.max_cumulative_usd or 4.50)
        return (self._cumulative_usd + estimated_task_worst_case_usd) <= cap

    def __call__(self, system_prompt: str, user_prompt: str, max_tokens: int) -> dict[str, Any]:
        key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        if not key:
            raise RuntimeError("ANTHROPIC_API_KEY environment variable is missing")
        redactor = CredentialRedactor([key])

        api_max_tokens = int(max_tokens) + ADAPTIVE_THINKING_HEADROOM_TOKENS
        est_in, worst_usd = self.check_budget_before_call(system_prompt, user_prompt, api_max_tokens)

        headers = {
            "x-api-key": key,
            "anthropic-version": ANTHROPIC_VERSION,
            "content-type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": self._model_id,
            "max_tokens": api_max_tokens,
            "thinking": {"type": "adaptive"},
            "output_config": {"effort": ADAPTIVE_THINKING_EFFORT},
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }

        t0 = time.perf_counter()
        try:
            data, resp_headers = _http_post_json(
                url=ANTHROPIC_MESSAGES_URL,
                headers=headers,
                payload=payload,
                timeout_seconds=self._timeout_seconds,
                redactor=redactor,
            )
            wall_s = round(time.perf_counter() - t0, 2)
        except Exception as exc:
            wall_s = round(time.perf_counter() - t0, 2)
            safe_err = redactor.redact(str(exc))
            entry = {
                "timestamp_utc": datetime.now(UTC).isoformat(),
                "task_id": self._current_task_id,
                "split": self._current_split,
                "requested_model": self._model_id,
                "returned_model": None,
                "request_id": None,
                "ok": False,
                "error": safe_err,
                "estimated_input_tokens": est_in,
                "estimated_worst_case_usd": round(worst_usd, 6),
                "input_tokens": 0,
                "output_tokens": 0,
                "cache_creation_input_tokens": 0,
                "cache_read_input_tokens": 0,
                "actual_cost_usd": 0.0,
                "cumulative_cost_usd": round(self._cumulative_usd, 6),
                "wall_s": wall_s,
            }
            with self._ledger_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, sort_keys=True) + "\n")
            return {
                "ok": False,
                "error": safe_err,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "wall_s": wall_s,
                "actual_cost_usd": 0.0,
            }

        returned_model = str(data.get("model") or "")
        if returned_model and returned_model != self._model_id:
            raise RuntimeError(
                f"Unexpected provider model substitution: requested {self._model_id!r}, got {returned_model!r}"
            )

        text = "".join(
            blk.get("text", "")
            for blk in data.get("content", [])
            if isinstance(blk, dict) and blk.get("type") == "text"
        )
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        in_tok = int(usage.get("input_tokens") or 0)
        out_tok = int(usage.get("output_tokens") or 0)
        cr_tok = int(usage.get("cache_read_input_tokens") or 0)
        cc_tok = int(usage.get("cache_creation_input_tokens") or 0)
        thinking_tok = int((usage.get("output_tokens_details") or {}).get("thinking_tokens") or 0)

        actual_cost = self._pricing.estimate_cost_usd(
            input_tokens=in_tok,
            output_tokens=out_tok,
            cache_read_tokens=cr_tok,
            cache_creation_tokens=cc_tok,
        )
        assert actual_cost is not None
        self._cumulative_usd += actual_cost

        req_id = data.get("id") or resp_headers.get("request-id")
        entry = {
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "task_id": self._current_task_id,
            "split": self._current_split,
            "requested_model": self._model_id,
            "returned_model": returned_model,
            "request_id": req_id,
            "stop_reason": data.get("stop_reason"),
            "ok": True,
            "estimated_input_tokens": est_in,
            "estimated_worst_case_usd": round(worst_usd, 6),
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "thinking_tokens": thinking_tok,
            "cache_creation_input_tokens": cc_tok,
            "cache_read_input_tokens": cr_tok,
            "actual_cost_usd": round(actual_cost, 6),
            "cumulative_cost_usd": round(self._cumulative_usd, 6),
            "wall_s": wall_s,
        }
        with self._ledger_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")

        return {
            "ok": True,
            "raw_response": text,
            "prompt_tokens": in_tok,
            "completion_tokens": out_tok,
            "wall_s": wall_s,
            "returned_model": returned_model,
            "request_id": req_id,
            "stop_reason": data.get("stop_reason"),
            "actual_cost_usd": round(actual_cost, 6),
        }
