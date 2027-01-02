from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app
from tests.fake_llm import FakeLLM, run_fake_llm


@pytest.fixture
def app() -> FastAPI:
    application = create_app(Settings(_env_file=None, environment="test", storage="memory"))
    # Replace a dependency for tests, like swapping a service in WebApplicationFactory.
    application.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, environment="test"
    )
    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def fake_llm() -> Iterator[FakeLLM]:
    with run_fake_llm() as fake:
        yield fake
