"""Enforceable USD spending guard and locked single-provider configuration (Pre-Phase-4).

Guarantees:
- Never auto-selects a commercial provider or model; requires explicit configuration.
- Never stores or accepts raw API keys in configuration files (env vars only).
- Enforces both per-run and cumulative USD spending caps BEFORE invoking any model API,
  failing closed when a spending cap is active on a paid provider without explicit pricing.
- Thread-safe reservation/settlement so concurrent workers cannot race past the cap.
- Initializes prior cumulative spend from an existing :class:`LiveEvalResultStore` so
  staged execution (Stage 1 -> Stage 2 -> Stage 3) enforces one cumulative budget.
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.live_eval.providers import (
    AnthropicMessagesProvider,
    ModelProviderInterface,
    OllamaLocalProvider,
    OpenAIChatProvider,
    OpenRouterProvider,
)
from graphlox.live_eval.schema import ProviderUsage
from graphlox.live_eval.store import LiveEvalResultStore

_PLACEHOLDER_VALUES: frozenset[str] = frozenset({"", "tbd", "todo", "changeme", "none", "unset"})


class SpendingLimitExceededError(RuntimeError):
    """Raised BEFORE an API call when a per-run or cumulative USD spending cap would be exceeded."""

    def __init__(
        self,
        message: str,
        *,
        limit_type: str,
        current_cumulative_usd: float,
        estimated_next_run_usd: float,
        cap_usd: float,
    ) -> None:
        super().__init__(message)
        self.limit_type = limit_type
        self.current_cumulative_usd = current_cumulative_usd
        self.estimated_next_run_usd = estimated_next_run_usd
        self.cap_usd = cap_usd


@dataclass(frozen=True, slots=True)
class SpendingLimitConfig:
    """Explicit per-run and cumulative USD spending caps with token pricing rates."""

    max_usd_per_run: float | None = None
    max_cumulative_usd: float | None = None
    input_cost_per_1m_usd: float | None = None
    output_cost_per_1m_usd: float | None = None
    cache_read_cost_per_1m_usd: float | None = None
    cache_creation_cost_per_1m_usd: float | None = None

    def __post_init__(self) -> None:
        for field_name in (
            "max_usd_per_run",
            "max_cumulative_usd",
            "input_cost_per_1m_usd",
            "output_cost_per_1m_usd",
            "cache_read_cost_per_1m_usd",
            "cache_creation_cost_per_1m_usd",
        ):
            val = getattr(self, field_name)
            if val is not None and val < 0.0:
                raise ValueError(f"{field_name} must be >= 0.0, got {val}")

    def has_any_cap(self) -> bool:
        return self.max_usd_per_run is not None or self.max_cumulative_usd is not None

    def has_pricing(self) -> bool:
        return (
            self.input_cost_per_1m_usd is not None and self.output_cost_per_1m_usd is not None
        )

    def estimate_cost_usd(
        self,
        *,
        input_tokens: int,
        output_tokens: int,
        cache_read_tokens: int = 0,
        cache_creation_tokens: int = 0,
    ) -> float | None:
        """Compute USD cost from token counts and configured per-1M pricing rates."""
        if not self.has_pricing():
            return None
        assert self.input_cost_per_1m_usd is not None
        assert self.output_cost_per_1m_usd is not None
        in_rate = self.input_cost_per_1m_usd
        out_rate = self.output_cost_per_1m_usd
        cr_rate = (
            self.cache_read_cost_per_1m_usd
            if self.cache_read_cost_per_1m_usd is not None
            else in_rate
        )
        cc_rate = (
            self.cache_creation_cost_per_1m_usd
            if self.cache_creation_cost_per_1m_usd is not None
            else in_rate
        )
        return (
            (max(0, input_tokens) * in_rate)
            + (max(0, output_tokens) * out_rate)
            + (max(0, cache_read_tokens) * cr_rate)
            + (max(0, cache_creation_tokens) * cc_rate)
        ) / 1_000_000.0

    def estimate_worst_case_run_usd(
        self,
        *,
        estimated_input_tokens: int,
        max_output_tokens: int,
    ) -> float | None:
        """Conservative pre-call upper bound assuming full ``max_output_tokens`` generation."""
        return self.estimate_cost_usd(
            input_tokens=max(0, estimated_input_tokens),
            output_tokens=max(0, max_output_tokens),
        )

    def to_dict(self) -> dict[str, float | None]:
        return {
            "max_usd_per_run": self.max_usd_per_run,
            "max_cumulative_usd": self.max_cumulative_usd,
            "input_cost_per_1m_usd": self.input_cost_per_1m_usd,
            "output_cost_per_1m_usd": self.output_cost_per_1m_usd,
            "cache_read_cost_per_1m_usd": self.cache_read_cost_per_1m_usd,
            "cache_creation_cost_per_1m_usd": self.cache_creation_cost_per_1m_usd,
        }


@dataclass(frozen=True, slots=True)
class FixedProviderConfig:
    """Explicit single-provider/model lock loaded from user configuration (never auto-selected)."""

    provider: str
    model_identifier: str
    api_key_env: str | None = None
    base_url: str | None = None
    spending: SpendingLimitConfig = SpendingLimitConfig()

    def __post_init__(self) -> None:
        p = self.provider.strip().lower()
        m = self.model_identifier.strip()
        if p not in ("anthropic", "openai", "openrouter", "ollama"):
            raise ValueError(
                f"Unsupported provider {self.provider!r}; "
                "must be 'anthropic', 'openai', 'openrouter', or 'ollama'"
            )
        if not m or m.lower() in _PLACEHOLDER_VALUES:
            raise ValueError(
                f"model_identifier must be explicitly configured (got {self.model_identifier!r})"
            )

    @classmethod
    def from_json_file(cls, path: Path | str) -> FixedProviderConfig:
        """Load and validate a locked provider/spending JSON file without accepting raw secrets."""
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("Provider config JSON must be an object")
        forbidden_secret_keys = {"api_key", "secret", "token", "password", "credentials"}
        present_forbidden = sorted(forbidden_secret_keys.intersection(k.lower() for k in raw))
        if present_forbidden:
            raise ValueError(
                f"Provider config must NEVER contain raw credentials ({present_forbidden}); "
                "use 'api_key_env' referencing an environment variable instead"
            )
        sp_raw = raw.get("spending") or {}
        if not isinstance(sp_raw, dict):
            raise ValueError("'spending' section in provider config must be an object")
        spending = SpendingLimitConfig(
            max_usd_per_run=(
                float(sp_raw["max_usd_per_run"])
                if sp_raw.get("max_usd_per_run") is not None
                else None
            ),
            max_cumulative_usd=(
                float(sp_raw["max_cumulative_usd"])
                if sp_raw.get("max_cumulative_usd") is not None
                else None
            ),
            input_cost_per_1m_usd=(
                float(sp_raw["input_cost_per_1m_usd"])
                if sp_raw.get("input_cost_per_1m_usd") is not None
                else None
            ),
            output_cost_per_1m_usd=(
                float(sp_raw["output_cost_per_1m_usd"])
                if sp_raw.get("output_cost_per_1m_usd") is not None
                else None
            ),
            cache_read_cost_per_1m_usd=(
                float(sp_raw["cache_read_cost_per_1m_usd"])
                if sp_raw.get("cache_read_cost_per_1m_usd") is not None
                else None
            ),
            cache_creation_cost_per_1m_usd=(
                float(sp_raw["cache_creation_cost_per_1m_usd"])
                if sp_raw.get("cache_creation_cost_per_1m_usd") is not None
                else None
            ),
        )
        return cls(
            provider=str(raw.get("provider", "")),
            model_identifier=str(raw.get("model_identifier", "")),
            api_key_env=(
                str(raw["api_key_env"]).strip() if raw.get("api_key_env") is not None else None
            ),
            base_url=str(raw["base_url"]).strip() if raw.get("base_url") is not None else None,
            spending=spending,
        )

    def build_provider(self) -> ModelProviderInterface:
        """Instantiate the exact locked provider with zero silent fallback."""
        p = self.provider.strip().lower()
        if p == "anthropic":
            kwargs: dict[str, Any] = {}
            if self.api_key_env:
                kwargs["api_key_env"] = self.api_key_env
            if self.base_url:
                kwargs["base_url"] = self.base_url
            return AnthropicMessagesProvider(self.model_identifier, **kwargs)
        if p == "openai":
            kwargs = {}
            if self.api_key_env:
                kwargs["api_key_env"] = self.api_key_env
            if self.base_url:
                kwargs["base_url"] = self.base_url
            return OpenAIChatProvider(self.model_identifier, **kwargs)
        if p == "openrouter":
            kwargs = {}
            if self.api_key_env:
                kwargs["api_key_env"] = self.api_key_env
            if self.base_url:
                kwargs["base_url"] = self.base_url
            return OpenRouterProvider(self.model_identifier, **kwargs)
        if p == "ollama":
            kwargs = {}
            if self.base_url:
                kwargs["base_url"] = self.base_url
            return OllamaLocalProvider(self.model_identifier, **kwargs)
        raise ValueError(f"Unsupported provider: {self.provider!r}")


class SpendingGuard:
    """Thread-safe pre-call reservation and post-call cumulative USD spending enforcer."""

    def __init__(
        self,
        config: SpendingLimitConfig,
        *,
        provider_name: str,
        initial_cumulative_usd: float = 0.0,
    ) -> None:
        self._config = config
        self._provider_name = provider_name.strip().lower()
        self._cumulative_usd = max(0.0, float(initial_cumulative_usd))
        self._reserved_usd = 0.0
        self._lock = threading.Lock()

    @classmethod
    def from_store(
        cls,
        config: SpendingLimitConfig,
        *,
        provider_name: str,
        store: LiveEvalResultStore,
    ) -> SpendingGuard:
        """Initialize cumulative spend from all prior records persisted in *store*."""
        prior = 0.0
        for rec in store.load_raw_records():
            usage = rec.get("usage") or {}
            if not isinstance(usage, dict):
                continue
            billed = usage.get("billed_cost")
            if billed is not None:
                prior += max(0.0, float(billed))
                continue
            in_tok = usage.get("input_tokens")
            out_tok = usage.get("output_tokens")
            if in_tok is not None and out_tok is not None and config.has_pricing():
                est = config.estimate_cost_usd(
                    input_tokens=int(in_tok),
                    output_tokens=int(out_tok),
                    cache_read_tokens=int(usage.get("cache_read_tokens") or 0),
                    cache_creation_tokens=int(usage.get("cache_creation_tokens") or 0),
                )
                if est is not None:
                    prior += max(0.0, est)
        return cls(config, provider_name=provider_name, initial_cumulative_usd=prior)

    @property
    def config(self) -> SpendingLimitConfig:
        return self._config

    @property
    def cumulative_usd(self) -> float:
        with self._lock:
            return self._cumulative_usd

    def validate_configuration(self) -> None:
        """Fail closed if a spend cap is active on a paid provider without pricing rates."""
        if (
            self._config.has_any_cap()
            and self._provider_name != "ollama"
            and not self._config.has_pricing()
        ):
            raise ValueError(
                "Enforceable USD spending guard requires explicit input_cost_per_1m_usd and "
                f"output_cost_per_1m_usd for provider {self._provider_name!r}"
            )

    def reserve_before_call(
        self,
        *,
        estimated_input_tokens: int,
        max_output_tokens: int,
    ) -> float:
        """Check per-run and cumulative caps BEFORE calling the provider; reserve worst-case USD."""
        self.validate_configuration()
        if self._provider_name == "ollama" and not self._config.has_pricing():
            est = 0.0
        else:
            est_opt = self._config.estimate_worst_case_run_usd(
                estimated_input_tokens=estimated_input_tokens,
                max_output_tokens=max_output_tokens,
            )
            est = est_opt if est_opt is not None else 0.0

        with self._lock:
            if (
                self._config.max_usd_per_run is not None
                and est > self._config.max_usd_per_run + 1e-12
            ):
                raise SpendingLimitExceededError(
                    f"Per-run spending cap exceeded before API call: estimated "
                    f"${est:.4f} > max_usd_per_run=${self._config.max_usd_per_run:.4f}",
                    limit_type="per_run",
                    current_cumulative_usd=self._cumulative_usd,
                    estimated_next_run_usd=est,
                    cap_usd=self._config.max_usd_per_run,
                )

            projected = self._cumulative_usd + self._reserved_usd + est
            if (
                self._config.max_cumulative_usd is not None
                and projected > self._config.max_cumulative_usd + 1e-12
            ):
                raise SpendingLimitExceededError(
                    f"Cumulative spending cap would be exceeded before API call: "
                    f"spent=${self._cumulative_usd:.4f} + reserved=${self._reserved_usd:.4f} "
                    f"+ next_est=${est:.4f} = ${projected:.4f} > "
                    f"max_cumulative_usd=${self._config.max_cumulative_usd:.4f}",
                    limit_type="cumulative",
                    current_cumulative_usd=self._cumulative_usd,
                    estimated_next_run_usd=est,
                    cap_usd=self._config.max_cumulative_usd,
                )
            self._reserved_usd += est
            return est

    def settle_after_call(
        self,
        *,
        reserved_usd: float,
        usage: ProviderUsage | None,
        call_succeeded: bool,
    ) -> float | None:
        """Release pre-call reservation and record actual (or conservative fallback) USD spend."""
        with self._lock:
            self._reserved_usd = max(0.0, self._reserved_usd - max(0.0, reserved_usd))
            if not call_succeeded:
                return 0.0

            actual: float | None = None
            if usage is not None and usage.billed_cost is not None:
                actual = max(0.0, float(usage.billed_cost))
            elif (
                usage is not None
                and self._config.has_pricing()
                and usage.input_tokens is not None
                and usage.output_tokens is not None
            ):
                actual = self._config.estimate_cost_usd(
                    input_tokens=usage.input_tokens,
                    output_tokens=usage.output_tokens,
                    cache_read_tokens=usage.cache_read_tokens or 0,
                    cache_creation_tokens=usage.cache_creation_tokens or 0,
                )
            elif self._provider_name == "ollama":
                actual = 0.0
            elif self._config.has_any_cap():
                # Conservative fallback when provider omits usage tokens under an active cap.
                actual = max(0.0, reserved_usd)

            if actual is not None:
                self._cumulative_usd += actual
            return actual

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            rem = (
                max(0.0, self._config.max_cumulative_usd - self._cumulative_usd)
                if self._config.max_cumulative_usd is not None
                else None
            )
            return {
                "cumulative_usd": round(self._cumulative_usd, 6),
                "reserved_usd": round(self._reserved_usd, 6),
                "max_usd_per_run": self._config.max_usd_per_run,
                "max_cumulative_usd": self._config.max_cumulative_usd,
                "remaining_cumulative_usd": round(rem, 6) if rem is not None else None,
            }
