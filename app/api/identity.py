"""Mock ORCID / Google / institution linking. Tokens last five minutes."""

import jwt
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.security import only
from app.db.database import get_connection
from app.services import identity_service as identity

router = APIRouter(prefix="/identity", tags=["identity"])


class Challenge(BaseModel):
    provider: str


class Complete(BaseModel):
    provider: str
    provider_subject: str = Field(min_length=1, max_length=200)
    token: str


@router.get("/providers")
def providers(user: dict = only("researcher")):
    return [{"id": name, "label": name} for name in identity.PROVIDERS]


@router.post("/challenge")
def challenge(data: Challenge, user: dict = only("researcher")):
    try:
        token = identity.issue_link_token(user["account_id"], data.provider)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"provider": data.provider, "token": token, "expires_in": 300}


@router.post("/link")
def complete(data: Complete, user: dict = only("researcher")):
    try:
        with get_connection() as conn:
            identity.ensure_account(conn, user["account_id"])
            return identity.link(conn, user["account_id"], data.provider, data.provider_subject, data.token)
    except (ValueError, jwt.PyJWTError) as exc:
        raise HTTPException(400, "That linking token isn't valid.") from exc


@router.get("/me")
def me(user: dict = only("researcher")):
    with get_connection() as conn:
        return identity.links_for(conn, user["account_id"])
