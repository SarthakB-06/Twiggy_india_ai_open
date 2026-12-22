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

from app.models import Cart
from app.services.cart_service import lock_user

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
    user = await lock_user(db, user.id)

    old_budget = user.budget_paise

    values = await profile_values(db, body)

    for field, value in values.items():
        setattr(user, field, value)

    cart = await db.get(Cart, user.id)

    if cart is not None:

        cart.revision += 1

        if (
            user.budget_paise != old_budget
            and cart.budget_limit_paise is not None
        ):
            cart.budget_limit_paise = min(
                cart.budget_limit_paise,
                user.budget_paise,
            )

    await db.commit()
    await db.refresh(user)

    return serialize_profile(user)