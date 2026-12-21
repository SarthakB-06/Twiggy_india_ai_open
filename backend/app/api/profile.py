"""Profile API routes."""
from fastapi import APIRouter

from app.api.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from app.schemas.profile import (
    ProfileInput,
    ProfileResponse,
)
from app.services.profile_service import (
    profile_values,
    serialize_profile,
)

router = APIRouter(
    prefix="/api/profile",
    tags=["Profile"],
)

@router.get(
    "/me",
    response_model=ProfileResponse,
)
async def get_profile(user: CurrentUser):
    return serialize_profile(user)

@router.put(
    "/me",
    response_model=ProfileResponse,
)
async def update_profile(
    body: ProfileInput,
    user: CurrentUser,
    db: DatabaseSession,
):
    values = await profile_values(db, body)

    for field, value in values.items():
        setattr(user, field, value)

    await db.commit()
    await db.refresh(user)

    return serialize_profile(user)