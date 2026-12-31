"""Unit & mocked integration tests for OpenRouterProvider, SpendingGuard, and CLI wiring."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from graphlox.cli import main as cli_main
from graphlox.live_eval import (
    AuthenticationError,
    CredentialRedactor,
    FixedProviderConfig,
    FrozenInferenceConfig,
    ModelRequest,
    OllamaLocalProvider,
    OpenRouterProvider,
    SpendingGuard,
    create_provider,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def test_openrouter_provider_auth_redaction_and_ollama_preserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    prov = create_provider("openrouter", "z-ai/glm-5.3:free")
    assert isinstance(prov, OpenRouterProvider)
    assert prov.provider_name == "openrouter"
    assert prov.model_identifier == "z-ai/glm-5.3:free"
    assert prov.endpoint_url == "https://openrouter.ai/api/v1/chat/completions"

    pf_missing = prov.verify_auth()
    assert pf_missing.ready is False
    assert "OPENROUTER_API_KEY" in pf_missing.detail

    with pytest.raises(AuthenticationError):
        prov.generate(
            ModelRequest(
                system_prompt="sys",
                user_prompt="hi",
                inference=FrozenInferenceConfig(),
            )
        )

    # Ollama remains intact
    ollama_prov = create_provider("ollama", "qwen2.5-coder:7b")
    assert isinstance(ollama_prov, OllamaLocalProvider)

    # CredentialRedactor scrubs sk-or-v1-... tokens
    red = CredentialRedactor()
    scrubbed = red.redact("Authorization: Bearer sk-or-v1-abcdef1234567890abcdef")
    assert "sk-or-v1-" not in scrubbed
    assert "[REDACTED_CREDENTIAL]" in scrubbed


def test_openrouter_generate_payload_usage_and_no_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-fake-unit-test-key-0000000000")
    captured: dict[str, Any] = {}

    def _fake_post(
        *,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any],
        timeout_seconds: float,
        redactor: CredentialRedactor,
    ) -> tuple[dict[str, Any], dict[str, str]]:
        del redactor
        captured["url"] = url
        captured["headers"] = headers
        captured["payload"] = payload
        captured["timeout"] = timeout_seconds
        return (
            {
                "id": "gen-or-123",
                "model": "z-ai/glm-5.3:free",
                "provider": "Z.AI",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": "OK"},
                    }
                ],
                "usage": {
                    "prompt_tokens": 42,
                    "completion_tokens": 7,
                    "cost": 0.0,
                },
            },
            {"x-request-id": "req-or-1"},
        )

    monkeypatch.setattr("graphlox.live_eval.providers._http_post_json", _fake_post)

    prov = OpenRouterProvider("z-ai/glm-5.3:free")
    assert prov.verify_auth().ready is True

    inf = FrozenInferenceConfig(
        temperature=0.0, top_p=1.0, seed=42, max_tokens=2048, timeout_seconds=180.0
    )
    resp = prov.generate(ModelRequest(system_prompt="sys", user_prompt="ping", inference=inf))

    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["payload"]["model"] == "z-ai/glm-5.3:free"
    assert captured["payload"]["temperature"] == 0.0
    assert captured["payload"]["top_p"] == 1.0
    assert captured["payload"]["seed"] == 42
    assert captured["payload"]["max_tokens"] == 2048
    assert captured["payload"]["provider"] == {"allow_fallbacks": False}
    assert captured["timeout"] == 180.0

    assert resp.text == "OK"
    assert resp.model_identifier == "z-ai/glm-5.3:free"
    assert resp.model_version == "z-ai/glm-5.3:free"
    assert resp.usage.input_tokens == 42
    assert resp.usage.output_tokens == 7
    assert resp.usage.billed_cost == 0.0
    assert resp.usage.usage_metadata_source == "openrouter_chat_completions_api"


def test_openrouter_fixed_config_spending_guard_and_cli(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cfg_path = PROJECT_ROOT / "research/phase4_execution/provider_config.openrouter.json"
    fixed = FixedProviderConfig.from_json_file(cfg_path)
    assert fixed.provider == "openrouter"
    assert fixed.model_identifier == "z-ai/glm-5.3:free"
    assert fixed.api_key_env == "OPENROUTER_API_KEY"

    prov = fixed.build_provider()
    assert isinstance(prov, OpenRouterProvider)

    guard = SpendingGuard(fixed.spending, provider_name="openrouter")
    guard.validate_configuration()
    reserved = guard.reserve_before_call(estimated_input_tokens=4000, max_output_tokens=2048)
    assert reserved == 0.0

    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    rc = cli_main(
        [
            "eval",
            "check-provider",
            "--provider",
            "openrouter",
            "--model",
            "z-ai/glm-5.3:free",
            "--format",
            "json",
        ]
    )
    assert rc == 1
    out = json.loads(capsys.readouterr().out)
    assert out["provider"] == "openrouter"
    assert out["model"] == "z-ai/glm-5.3:free"
    assert out["ready"] is False
