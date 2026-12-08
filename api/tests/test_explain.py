from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


class FakeProviderError(Exception):
    """Mimics openai.APIStatusError, which exposes `status_code`."""

    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code


def _failing_client(exc):
    cli = MagicMock()
    cli.chat.completions.create.side_effect = exc
    return cli


def test_explain_logs_each_failing_provider_without_leaking_message():
    secret = "sk-SECRET-should-not-be-logged"
    clients = [
        ("groq", _failing_client(FakeProviderError(401, f"Invalid key {secret}")), "m1"),
        ("huggingface", _failing_client(FakeProviderError(402, "no credits")), "m2"),
    ]
    events = []

    with patch("api.routers.explain.CLIENTS", clients), \
         patch("api.logger._write", side_effect=events.append):
        response = client.post("/api/v1/explain", json={"valuation": {}})

    assert response.status_code == 200
    assert "no se pudo conectar" in response.text

    llm_events = [e for e in events if e["event_type"] == "llm_error"]
    assert [(e["provider"], e["status_code"]) for e in llm_events] == [
        ("groq", 401),
        ("huggingface", 402),
    ]
    assert all(e["error_type"] == "FakeProviderError" for e in llm_events)
    assert secret not in str(events)
