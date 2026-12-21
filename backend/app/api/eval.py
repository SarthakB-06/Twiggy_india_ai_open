"""Evaluation API routes."""
from fastapi import APIRouter

from app.api.dependencies import DatabaseSession
from app.models import User
from app.schemas.auth import TokenResponse
from app.schemas.profile import OrderingProfile, ProfileInput
from app.services.auth_service import create_access_token
from app.services.profile_service import profile_values

router = APIRouter(
    prefix="/api/eval",
    tags=["Evaluation"],
)

@router.post(
    "/token",
    response_model=TokenResponse,
)
async def generate_eval_token(
    body: OrderingProfile,
    db: DatabaseSession,
):
    profile = ProfileInput(**body.model_dump())

    values = await profile_values(db, profile)

    user = User(
        name="Evaluation User",
        email=None,
        password_hash=None,
        **values,
    )

    db.add(user)
    await db.commit()

    return TokenResponse(
        token=create_access_token(user.id)
    )