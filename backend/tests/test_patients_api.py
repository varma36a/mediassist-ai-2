import logging
import sys

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from tests.fake_llm import FakeLLM

RAO = {"X-Demo-User": "dr-rao"}
BODY = {"question": "What was the latest HbA1c result?"}


@pytest.fixture
def api(app: FastAPI, client: TestClient, fake_llm: FakeLLM) -> TestClient:
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, llm_base_url=fake_llm.base_url, llm_model="test-model"
    )
    return client


def test_answer_has_sources_and_is_a_draft(api: TestClient, fake_llm: FakeLLM) -> None:
    fake_llm.answer = "The latest HbA1c was 7.9% [LAB-101]."
    body = api.post("/api/v1/patients/SYN-0001/ask", json=BODY, headers=RAO).json()
    assert body["status"] == "draft"
    assert body["cited_sources"] == ["LAB-101"]
    assert body["warnings"] == []
    assert body["actual_prompt_tokens"] == 7
    sent = fake_llm.requests[0]["messages"][1]["content"]
    assert "HbA1c 7.9 %" in sent
    assert "Metformin" not in sent


def test_uncited_answer_carries_a_warning(api: TestClient) -> None:
    body = api.post("/api/v1/patients/SYN-0001/ask", json=BODY, headers=RAO).json()
    assert body["warnings"]


def test_preview_does_not_call_the_model(api: TestClient, fake_llm: FakeLLM) -> None:
    response = api.post("/api/v1/patients/SYN-0001/context", json=BODY, headers=RAO)
    assert response.status_code == 200
    assert "[LAB-101]" in response.json()["text"]
    assert fake_llm.requests == []


@pytest.mark.parametrize("headers", [{}, {"X-Demo-User": "nobody"}])
def test_unknown_user_is_refused(api: TestClient, headers: dict) -> None:
    response = api.post("/api/v1/patients/SYN-0001/ask", json=BODY, headers=headers)
    assert response.status_code == 401


def test_other_doctors_patient_looks_like_a_missing_one(
    api: TestClient, fake_llm: FakeLLM, capsys: pytest.CaptureFixture[str]
) -> None:
    logging.getLogger("mediassist").handlers[0].setStream(sys.stdout)
    forbidden = api.post("/api/v1/patients/SYN-0003/ask", json=BODY, headers=RAO)
    missing = api.post("/api/v1/patients/SYN-9999/ask", json=BODY, headers=RAO)
    assert forbidden.status_code == missing.status_code == 404
    assert forbidden.json()["detail"] == missing.json()["detail"]
    assert fake_llm.requests == []
    log = capsys.readouterr().out
    assert "Patient access refused" in log
    assert "SYN-0003" not in log


def test_non_synthetic_id_is_rejected(api: TestClient) -> None:
    response = api.post("/api/v1/patients/12345/ask", json=BODY, headers=RAO)
    assert response.status_code == 422


def test_demo_sign_in_is_off_in_production(app: FastAPI, client: TestClient) -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, environment="production"
    )
    response = client.post("/api/v1/patients/SYN-0001/context", json=BODY, headers=RAO)
    assert response.status_code == 503


def test_unsafe_context_never_reaches_the_model(
    app: FastAPI, client: TestClient, fake_llm: FakeLLM
) -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, llm_base_url=fake_llm.base_url, context_token_budget=100
    )
    # At 100 tokens the required facts do not fit.
    response = client.post("/api/v1/patients/SYN-0001/ask", json=BODY, headers=RAO)
    assert response.status_code == 500
    assert response.json()["title"] == "Context not safe to use"
    assert fake_llm.requests == []
