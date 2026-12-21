"""Authentication API routes."""
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.dependencies import DatabaseSession
from app.models import User
from app.schemas.auth import (
    LoginRequest,
    SignupRequest,
    TokenResponse,
)
from app.services.auth_service import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    hash_password,
    verify_password,
)
from app.services.profile_service import profile_values

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)

@router.post(
    "/signup",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def signup(
    body: SignupRequest,
    db: DatabaseSession,
):
    email = body.email.lower()

    existing_user = await db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user is not None:
        raise HTTPException(
            status_code=409,
            detail="Email already registered",
        )

    values = await profile_values(db, body)

    user = User(
        name=body.name,
        email=email,
        password_hash=await hash_password(body.password),
        **values,
    )

    db.add(user)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Email already registered",
        )

    return TokenResponse(
        token=create_access_token(user.id)
    )

@router.post(
    "/login",
    response_model=TokenResponse,
)
async def login(
    body: LoginRequest,
    db: DatabaseSession,
):
    user = await db.scalar(
        select(User).where(
            User.email == body.email.lower()
        )
    )

    stored_hash = (
        user.password_hash
        if user and user.password_hash
        else DUMMY_PASSWORD_HASH
    )

    valid_password = await verify_password(
        body.password,
        stored_hash,
    )

    if not user or not user.password_hash or not valid_password:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return TokenResponse(
        token=create_access_token(user.id)
    )