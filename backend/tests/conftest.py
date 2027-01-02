from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.identity.tokens import TokenService
from app.main import create_app
from tests.fake_llm import FakeLLM, run_fake_llm

TEST_SECRET = "only-for-tests-" * 5
TEST_PASSWORD = "only-for-tests"


def bearer(user_id: str) -> dict[str, str]:
    """Headers for a signed-in user, without going through the sign-in endpoint."""
    token = TokenService(TEST_SECRET, timedelta(minutes=5)).create(user_id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def app() -> FastAPI:
    application = create_app(
        Settings(
            _env_file=None,
            environment="test",
            storage="memory",
            jwt_secret=TEST_SECRET,
            demo_password=TEST_PASSWORD,
        )
    )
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
