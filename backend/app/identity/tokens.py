"""Creates and checks signed access tokens (JWT)."""

from datetime import UTC, datetime, timedelta

import jwt

_ALGORITHM = "HS256"
_ISSUER = "mediassist"
_AUDIENCE = "mediassist-api"


class InvalidTokenError(Exception):
    """Missing, changed, expired or meant for another system."""


class TokenService:
    def __init__(self, secret: str, lifetime: timedelta) -> None:
        self._secret = secret
        self.lifetime = lifetime

    def create(self, user_id: str, now: datetime | None = None) -> str:
        issued = now or datetime.now(UTC)
        # A JWT is signed, not encrypted: anyone can read it. So it holds only the user ID.
        claims = {
            "sub": user_id,
            "iss": _ISSUER,
            "aud": _AUDIENCE,
            "iat": issued,
            "exp": issued + self.lifetime,
        }
        return jwt.encode(claims, self._secret, algorithm=_ALGORITHM)

    def read_user_id(self, token: str) -> str:
        try:
            claims = jwt.decode(
                token,
                self._secret,
                algorithms=[_ALGORITHM],  # never trust the algorithm named in the token
                issuer=_ISSUER,
                audience=_AUDIENCE,
                options={"require": ["sub", "iss", "aud", "iat", "exp"]},
            )
        except jwt.InvalidTokenError as error:
            raise InvalidTokenError from error
        return claims["sub"]
