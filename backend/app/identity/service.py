"""Signs users in and works out who is calling."""

import logging

from app.clinic.models import User
from app.clinic.repository import ClinicRepository
from app.identity.passwords import password_matches
from app.identity.store import CredentialStore
from app.identity.tokens import InvalidTokenError, TokenService

logger = logging.getLogger("mediassist.identity")


class IdentityService:
    def __init__(
        self, users: ClinicRepository, credentials: CredentialStore, tokens: TokenService
    ) -> None:
        self._users = users
        self._credentials = credentials
        self.tokens = tokens

    async def sign_in(self, user_id: str, password: str) -> str | None:
        """A token, or None. Callers must not say whether the name or password was wrong."""
        stored_hash = await self._credentials.get_hash(user_id)
        if not await password_matches(stored_hash, password):
            logger.warning("Sign-in failed")
            return None
        logger.info("Sign-in succeeded")
        return self.tokens.create(user_id)

    async def current_user(self, token: str) -> User:
        """Load the user again on every request, so removed access stops working at once."""
        user = await self._users.get_user(self.tokens.read_user_id(token))
        if user is None:
            raise InvalidTokenError
        return user
