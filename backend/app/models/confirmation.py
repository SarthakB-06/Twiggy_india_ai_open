"""Order confirmation models."""
import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class OrderConfirmation(Base):
    __tablename__ = "confirmations"

    __table_args__ = (
        CheckConstraint(
            "stage IN (1, 2)",
            name="ck_confirmation_stage",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        index=True,
    )

    cart_revision: Mapped[int] = mapped_column(BigInteger)

    cart_fingerprint: Mapped[str] = mapped_column(String(64))

    total_paise: Mapped[int] = mapped_column(Integer)

    stage: Mapped[int] = mapped_column(
        Integer,
        default=1,
    )

    next_confirmation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("confirmations.id"),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
    )