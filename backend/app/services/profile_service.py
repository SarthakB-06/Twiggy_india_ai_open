from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Restaurant, User
from app.schemas.profile import ProfileInput, ProfileResponse


async def get_default_coordinates(
    db: AsyncSession,
    city: str,
) -> tuple[float, float]:

    statement = select(
        func.avg(Restaurant.lat),
        func.avg(Restaurant.lng),
    ).where(Restaurant.city == city)

    result = await db.execute(statement)
    latitude, longitude = result.one()

    if latitude is None or longitude is None:
        raise HTTPException(
            status_code=503,
            detail="Location data is unavailable",
        )

    return float(latitude), float(longitude)


async def profile_values(
    db: AsyncSession,
    profile: ProfileInput,
) -> dict:

    latitude = profile.latitude
    longitude = profile.longitude

    if latitude is None or longitude is None:
        latitude, longitude = await get_default_coordinates(
            db,
            profile.city,
        )

    return {
        "diet": profile.diet,
        "allergens": profile.allergens,
        "city": profile.city,
        "address": profile.address,
        "latitude": latitude,
        "longitude": longitude,
        "budget_paise": int(profile.budget * 100),
    }


def serialize_profile(user: User) -> ProfileResponse:
    return ProfileResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        diet=user.diet,
        allergens=user.allergens,
        city=user.city,
        address=user.address,
        latitude=user.latitude,
        longitude=user.longitude,
        budget=user.budget_paise / 100,
    )