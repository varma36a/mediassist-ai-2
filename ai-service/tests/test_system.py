import json
import logging
import sys

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.logging import JsonFormatter


# --- Positive ---------------------------------------------------------------
def test_live_returns_alive(client: TestClient) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_info_uses_injected_settings(client: TestClient) -> None:
    body = client.get("/api/v1/info").json()
    assert body == {
        "service": "mediassist-ai-service",
        "version": "0.1.0",
        "environment": "test",
    }


def test_valid_request_id_is_reused(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "dotnet-api-12345"})
    assert response.headers["X-Request-ID"] == "dotnet-api-12345"


# --- Negative ---------------------------------------------------------------
def test_unknown_route_returns_404(client: TestClient) -> None:
    assert client.get("/nope").status_code == 404


def test_wrong_method_returns_405(client: TestClient) -> None:
    assert client.post("/health/live").status_code == 405


def test_invalid_environment_fails_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MEDIASSIST_ENVIRONMENT", "prod")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


# --- Edge -------------------------------------------------------------------
@pytest.mark.parametrize("bad_id", ["short", "x" * 65, "has spaces here", '{"level":"ERROR"}'])
def test_malformed_request_id_is_replaced(client: TestClient, bad_id: str) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": bad_id})
    returned = response.headers["X-Request-ID"]
    assert returned != bad_id
    assert len(returned) == 36


def test_formatter_drops_fields_not_on_allow_list() -> None:
    record = logging.LogRecord("mediassist", logging.INFO, "f.py", 1, "hello", None, None)
    record.patient_name = "Fictional Person"
    record.status_code = 200
    entry = json.loads(JsonFormatter().format(record))
    assert entry["status_code"] == 200
    assert "patient_name" not in entry


# --- Failure ----------------------------------------------------------------
def test_unhandled_error_is_hidden_from_caller_and_logged_safely(
    app: FastAPI, client: TestClient, capsys: pytest.CaptureFixture[str]
) -> None:
    @app.get("/boom/{patient_id}")
    async def boom(patient_id: str) -> None:
        raise RuntimeError("database password is hunter2")

    # Log handler was bound to the real stdout; rebind it to the captured one.
    logging.getLogger("mediassist").handlers[0].setStream(sys.stdout)

    response = client.get("/boom/SYN-0001?q=secret")

    assert response.status_code == 500
    assert "hunter2" not in response.text
    assert response.json()["request_id"] == response.headers["X-Request-ID"]

    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    completed = next(line for line in lines if line["message"] == "Request completed")
    assert completed["route"] == "/boom/{patient_id}"
    assert "SYN-0001" not in json.dumps(completed)
    assert completed["request_id"] == response.headers["X-Request-ID"]
