import re
import time

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import (
    generate_session_token,
    hash_session_token,
    hash_password,
    verify_password,
)
from app.database.session import get_db
from app.models.user import User
from app.models.auth_session import AuthSession


router = APIRouter(prefix="/api/v1", tags=["Authentication"])
bearer = HTTPBearer(auto_error=False)

SESSION_LIFETIME = 3600

DUMMY_HASH = hash_password(generate_session_token())


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=128)


def envelope(data):
    return {
        "data": data,
        "provenance": "backend",
        "fetchedAt": datetime.now(timezone.utc).isoformat(),
    }


def public_user(user):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "team": user.team,
        "status": user.status,
    }


def unauthorized():
    return HTTPException(
        status_code=401,
        detail="Invalid credentials or session.",
        headers={
            "WWW-Authenticate": "Bearer",
            "Cache-Control": "no-store",
        },
    )


def get_auth_context(
    credentials=Depends(bearer),
    db: Session = Depends(get_db),
):
    if credentials is None:
        raise unauthorized()

    raw_token = credentials.credentials

    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", raw_token):
        raise unauthorized()

    result = db.execute(
        select(AuthSession, User)
        .join(User, User.id == AuthSession.user_id)
        .where(
            AuthSession.token_hash == hash_session_token(raw_token),
            AuthSession.expires_at > int(time.time()),
            User.status == "active",
        )
    ).one_or_none()

    if result is None:
        raise unauthorized()

    return result


def require_roles(*allowed_roles):
    def check_role(auth=Depends(get_auth_context)):
        user = auth[1]

        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail="Insufficient permissions.",
            )

        return user

    return check_role


@router.post("/auth/login")
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    user = db.scalar(
        select(User).where(User.email == str(payload.email).casefold())
    )

    stored_hash = user.password_hash if user else DUMMY_HASH

    valid_password = verify_password(
        payload.password.get_secret_value(),
        stored_hash,
    )

    if not user or not valid_password or user.status != "active":
        raise unauthorized()

    raw_token = generate_session_token()
    now = int(time.time())

    db.add(
        AuthSession(
            token_hash=hash_session_token(raw_token),
            user_id=user.id,
            created_at=now,
            expires_at=now + SESSION_LIFETIME,
        )
    )

    db.commit()

    response.headers["Cache-Control"] = "no-store"

    return envelope({
        "accessToken": raw_token,
        "tokenType": "Bearer",
        "expiresIn": SESSION_LIFETIME,
        "user": public_user(user),
    })


@router.get("/auth/me")
def current_user(
    response: Response,
    auth=Depends(get_auth_context),
):
    response.headers["Cache-Control"] = "no-store"
    return envelope(public_user(auth[1]))


@router.post("/auth/logout")
def logout(
    auth=Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    db.delete(auth[0])
    db.commit()

    return Response(
        status_code=204,
        headers={"Cache-Control": "no-store"},
    )


@router.get("/users")
def list_users(
    response: Response,
    db: Session = Depends(get_db),
    administrator=Depends(require_roles("administrator")),
):
    response.headers["Cache-Control"] = "no-store"

    users = db.scalars(
        select(User).order_by(User.name)
    ).all()

    return envelope([public_user(user) for user in users])
