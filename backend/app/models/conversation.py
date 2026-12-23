"""Conversation database models."""
import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

class Conversation(Base):
    __tablename__ = "conversations"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    history: Mapped[list[dict]] = mapped_column(
        JSONB,
        default=list,
    )

    recent_dishes: Mapped[list[dict]] = mapped_column(
        JSONB,
        default=list,
    )

    pending: Mapped[dict | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
    )

    last_order_id: Mapped[str | None] = mapped_column(
        String(36),
        nullable=True,
    )