"""Authentication schemas."""
from pydantic import BaseModel, EmailStr, Field

from app.schemas.profile import ProfileInput


class SignupRequest(ProfileInput):
    name: str = Field(
        min_length=1,
        max_length=100,
    )

    email: EmailStr

    password: str = Field(
        min_length=8,
        max_length=128,
    )

    address: str = Field(
        min_length=1,
        max_length=500,
    )


class LoginRequest(BaseModel):
    email: EmailStr

    password: str = Field(
        min_length=1,
        max_length=128,
    )


class TokenResponse(BaseModel):
    token: str