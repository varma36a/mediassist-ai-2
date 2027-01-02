"""Sign-in endpoints."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel

from app.api.dependencies import IdentityDep, UserDep
from app.clinic.models import PatientId, Role

router = APIRouter(prefix="/api/v1/auth", tags=["sign-in"])


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 (a fixed word, not a password)
    expires_in: int


class CurrentUserResponse(BaseModel):
    id: str
    name: str
    role: Role
    patient_ids: list[PatientId]


@router.post("/token")
async def sign_in(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], identity: IdentityDep
) -> TokenResponse:
    token = await identity.sign_in(form.username, form.password)
    if token is None:
        raise HTTPException(
            status_code=401,
            detail="The user name or password is wrong.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(
        access_token=token, expires_in=int(identity.tokens.lifetime.total_seconds())
    )


@router.get("/me")
async def who_am_i(user: UserDep) -> CurrentUserResponse:
    return CurrentUserResponse(
        id=user.id, name=user.name, role=user.role, patient_ids=sorted(user.patient_ids)
    )
