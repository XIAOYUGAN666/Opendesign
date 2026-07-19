from __future__ import annotations

import json

from app.agent.params.middleware.approval.redaction import (
    redact_for_review,
    sanitize_reason,
)


def test_redaction_keeps_rfem_code_but_masks_embedded_secrets() -> None:
    value = {
        "code": "app.open_model('demo')\napi_key = 'sk-secret-value'\napp.calculate_all()",
        "password": "plain-secret",
    }

    redacted = redact_for_review(value)

    assert "app.open_model('demo')" in redacted["code"]
    assert "app.calculate_all()" in redacted["code"]
    assert "sk-secret-value" not in json.dumps(redacted)
    assert redacted["password"] == "[REDACTED]"
    assert value["password"] == "plain-secret"


def test_redaction_masks_tokens_recursively_without_mutating_original() -> None:
    value = {
        "nested": [{"authorization": "Bearer abc.def.ghi"}],
        "script": "token = abc123\nprint('RFEM')",
        "user_value": "sk-not-a-real-key",
    }

    redacted = redact_for_review(value)

    assert redacted["nested"][0]["authorization"] == "[REDACTED]"
    assert "abc123" not in redacted["script"]
    assert "sk-not-a-real-key" not in redacted["user_value"]
    assert value["nested"][0]["authorization"] == "Bearer abc.def.ghi"


def test_redaction_caps_untrusted_recursive_depth() -> None:
    value: object = "leaf"
    for _ in range(21):
        value = [value]

    assert "[REDACTED:MAX_DEPTH]" in repr(redact_for_review(value))


def test_sanitize_reason_never_returns_a_secret() -> None:
    assert "sk-secret" not in sanitize_reason("Reviewer saw sk-secret and token=abc")
