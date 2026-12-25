"""Application configuration."""
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, SecretStr


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "Twiggy Genie"
    app_env: Literal["development", "testing", "production"] = "development"

    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    database_url: str

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    jwt_secret: SecretStr = Field(min_length=32)

    jwt_access_token_minutes: int = Field(
        default=1440,
        gt=0,
    )

    mcp_allowed_hosts: list[str] = Field(
    default_factory=lambda: [
        "127.0.0.1",
        "127.0.0.1:*",
        "localhost",
        "localhost:*",
    ]
    )

    mcp_allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://127.0.0.1:*",
            "http://localhost:*",
        ]
    )

    confirmation_ttl_seconds: int = Field(
    default=300,
    gt=0,
    )

    order_simulation_seconds_per_minute: float = Field(
        default=1.0,
        gt=0,
    )

    groq_api_key: SecretStr

    genie_model: str = "openai/gpt-oss-120b"

    genie_mcp_url: str = "http://127.0.0.1:8000/mcp"

    genie_max_steps: int = Field(default=8, gt=0)

    genie_max_tool_calls: int = Field(default=12, gt=0)

    genie_input_cost_per_million: float = 0.33

    genie_output_cost_per_million: float = 0.71

    genie_llm_provider: Literal["aicredits", "groq"] = "groq"

    aicredits_api_key: SecretStr | None = None

    aicredits_base_url: str = "https://api.aicredits.in/v1"

    genie_enable_fallback: bool = True

    # AICredits pricing in INR per million tokens.
    genie_aicredits_input_cost: float = Field(
        default=8.78,
        ge=0,
    )

    genie_aicredits_cached_input_cost: float = Field(
        default=2.93,
        ge=0,
    )

    genie_aicredits_output_cost: float = Field(
        default=35.12,
        ge=0,
    )

    # Fixed reporting conversion, not a live exchange rate.
    genie_inr_per_usd: float = Field(
        default=90.0,
        gt=0,
    )

@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()