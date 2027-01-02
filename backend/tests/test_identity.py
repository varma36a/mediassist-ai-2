import asyncio
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.identity.passwords import hash_password, password_matches
from app.identity.store import MongoCredentialStore
from app.identity.tokens import InvalidTokenError, TokenService
from app.storage import open_storage
from tests.conftest import TEST_PASSWORD, TEST_SECRET, bearer
from tests.fake_mongo import FakeDatabase

TOKEN_URL = "/api/v1/auth/token"
ME = "/api/v1/auth/me"
NOW = datetime.now(UTC)
GOOD_CLAIMS = {
    "sub": "dr-rao",
    "iss": "mediassist",
    "aud": "mediassist-api",
    "iat": NOW,
    "exp": NOW + timedelta(minutes=5),
}


def sign_in(client: TestClient, user: str, password: str):
    return client.post(TOKEN_URL, data={"username": user, "password": password})


# --- Signing in -------------------------------------------------------------
def test_sign_in_then_use_the_token(client: TestClient) -> None:
    body = sign_in(client, "dr-rao", TEST_PASSWORD).json()
    assert body["token_type"] == "bearer"
    me = client.get(ME, headers={"Authorization": f"Bearer {body['access_token']}"}).json()
    assert me["id"] == "dr-rao"
    assert me["role"] == "doctor"
    assert me["patient_ids"] == ["SYN-0001", "SYN-0002"]


def test_wrong_name_and_wrong_password_look_the_same(client: TestClient) -> None:
    wrong_password = sign_in(client, "dr-rao", "not-the-password")
    wrong_name = sign_in(client, "nobody", TEST_PASSWORD)
    assert wrong_password.status_code == wrong_name.status_code == 401
    assert wrong_password.json() == wrong_name.json()


def test_the_old_demo_header_no_longer_works(client: TestClient) -> None:
    assert client.get(ME, headers={"X-Demo-User": "dr-rao"}).status_code == 401


# --- Tokens -----------------------------------------------------------------
def make(claims: dict, secret: str = TEST_SECRET, algorithm: str = "HS256") -> str:
    return jwt.encode(claims, secret, algorithm=algorithm)


@pytest.mark.parametrize(
    "token",
    [
        "not-a-token",
        make(GOOD_CLAIMS, secret="another-secret-" * 5),
        make(GOOD_CLAIMS, algorithm="HS512"),
        jwt.encode(GOOD_CLAIMS, None, algorithm="none"),
        make(GOOD_CLAIMS | {"exp": NOW - timedelta(seconds=1)}),
        make(GOOD_CLAIMS | {"aud": "another-api"}),
        make(GOOD_CLAIMS | {"iss": "another-system"}),
        make({name: value for name, value in GOOD_CLAIMS.items() if name != "exp"}),
        make(GOOD_CLAIMS | {"sub": "deleted-user"}),
    ],
    ids=[
        "nonsense",
        "other secret",
        "other algorithm",
        "unsigned",
        "expired",
        "other audience",
        "other issuer",
        "never expires",
        "unknown user",
    ],
)
def test_bad_tokens_are_refused(client: TestClient, token: str) -> None:
    response = client.get(ME, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_good_claims_are_accepted(client: TestClient) -> None:
    """Shows that the cases above fail for the reason named, not by accident."""
    headers = {"Authorization": f"Bearer {make(GOOD_CLAIMS)}"}
    assert client.get(ME, headers=headers).status_code == 200


def test_changed_token_is_refused() -> None:
    service = TokenService(TEST_SECRET, timedelta(minutes=5))
    header, payload, signature = service.create("dr-rao").split(".")
    other_payload = service.create("dr-lee").split(".")[1]
    assert payload != other_payload
    with pytest.raises(InvalidTokenError):
        service.read_user_id(f"{header}.{other_payload}.{signature}")


def test_removed_access_stops_at_once(app: FastAPI, client: TestClient) -> None:
    headers = bearer("dr-rao")
    url = "/api/v1/patients/SYN-0001/context"
    body = {"question": "Any allergies?"}
    assert client.post(url, json=body, headers=headers).status_code == 200
    users = app.state.storage.clinic._users
    users["dr-rao"] = users["dr-rao"].model_copy(update={"patient_ids": frozenset()})
    assert client.post(url, json=body, headers=headers).status_code == 404


# --- Passwords --------------------------------------------------------------
def test_passwords_are_hashed_with_a_different_salt_each_time() -> None:
    first, second = hash_password("secret-words"), hash_password("secret-words")
    assert first != second
    assert "secret-words" not in first
    assert asyncio.run(password_matches(first, "secret-words"))
    assert not asyncio.run(password_matches(first, "other-words"))
    assert not asyncio.run(password_matches(None, "no user has this password"))


def test_credentials_in_mongo() -> None:
    async def run() -> None:
        store = MongoCredentialStore(FakeDatabase()["credentials"])
        await store.save("dr-rao", "first")
        await store.save("dr-rao", "second")
        assert await store.get_hash("dr-rao") == "second"
        assert await store.get_hash("nobody") is None

    asyncio.run(run())


# --- Configuration ----------------------------------------------------------
def start(**changes: object) -> None:
    async def run() -> None:
        values = {"jwt_secret": TEST_SECRET, "storage": "memory"} | changes
        async with open_storage(Settings(_env_file=None, **values)):
            pass

    asyncio.run(run())


def test_app_will_not_start_without_a_secret() -> None:
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        start(jwt_secret=None)


def test_invented_data_is_refused_in_production() -> None:
    with pytest.raises(RuntimeError, match="development only"):
        start(environment="production")


def test_secrets_are_hidden_when_settings_are_printed() -> None:
    settings = Settings(_env_file=None, jwt_secret=TEST_SECRET, demo_password=TEST_PASSWORD)
    assert TEST_SECRET not in repr(settings)
    assert TEST_PASSWORD not in repr(settings)
