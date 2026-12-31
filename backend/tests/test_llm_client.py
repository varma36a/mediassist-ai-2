import asyncio

import pytest

from app.ai.client import LLMError, ask, create_client
from app.core.config import Settings
from tests.fake_llm import FakeLLM, run_fake_llm


def ask_model(base_url: str | None, timeout: float = 5) -> str:
    settings = Settings(_env_file=None, llm_base_url=base_url, llm_timeout_seconds=timeout)

    async def run() -> str:
        async with create_client(settings) as client:
            return await ask(client, "test-model", "What is HbA1c?")

    return asyncio.run(run())


def test_returns_answer_and_sends_system_prompt_first(fake_llm: FakeLLM) -> None:
    assert ask_model(fake_llm.base_url) == "A fixed test answer."
    sent = fake_llm.requests[0]
    assert sent["model"] == "test-model"
    assert [message["role"] for message in sent["messages"]] == ["system", "user"]
    assert "Do not diagnose" in sent["messages"][0]["content"]


def test_missing_base_url_is_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MEDIASSIST_LLM_BASE_URL", raising=False)
    with pytest.raises(LLMError, match="MEDIASSIST_LLM_BASE_URL"):
        ask_model(None)


def test_model_not_pulled_is_explained(fake_llm: FakeLLM) -> None:
    fake_llm.status = 404
    with pytest.raises(LLMError, match="ollama pull test-model"):
        ask_model(fake_llm.base_url)


def test_other_server_error_is_explained(fake_llm: FakeLLM) -> None:
    fake_llm.status = 500
    with pytest.raises(LLMError, match="returned an error"):
        ask_model(fake_llm.base_url)


def test_blank_answer_is_an_error(fake_llm: FakeLLM) -> None:
    fake_llm.answer = "   "
    with pytest.raises(LLMError, match="empty"):
        ask_model(fake_llm.base_url)


def test_server_down_is_explained() -> None:
    with run_fake_llm() as stopped:
        pass
    with pytest.raises(LLMError, match="Is Ollama running"):
        ask_model(stopped.base_url)


def test_slow_model_times_out(fake_llm: FakeLLM) -> None:
    fake_llm.delay_seconds = 0.5
    with pytest.raises(LLMError, match="too long"):
        ask_model(fake_llm.base_url, timeout=0.1)
