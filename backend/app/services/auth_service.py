"""Authentication service logic."""
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.models import User


password_hasher = PasswordHash.recommended()

DUMMY_PASSWORD_HASH = password_hasher.hash(
    "twiggy-dummy-password"
)


async def hash_password(password: str) -> str:
    return await run_in_threadpool(
        password_hasher.hash,
        password,
    )


async def verify_password(
    password: str,
    hashed_password: str,
) -> bool:
    return await run_in_threadpool(
        password_hasher.verify,
        password,
        hashed_password,
    )


def create_access_token(user_id: uuid.UUID) -> str:
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(
            minutes=settings.jwt_access_token_minutes
        ),
        "iss": "twiggy-genie",
        "aud": "twiggy-api",
    }

    return jwt.encode(
        payload,
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )


def decode_access_token(
    token: str,
) -> uuid.UUID | None:

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            issuer="twiggy-genie",
            audience="twiggy-api",
            options={
                "require": [
                    "sub",
                    "iat",
                    "exp",
                    "iss",
                    "aud",
                ]
            },
        )

        return uuid.UUID(payload["sub"])

    except (jwt.InvalidTokenError, ValueError):
        return None


async def get_user_from_token(
    db: AsyncSession,
    token: str,
) -> User | None:

    user_id = decode_access_token(token)

    if user_id is None:
        return None

    return await db.get(User, user_id)