from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import (
    FaultType,
    TicketStatus,
    VerificationStatus,
)


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    ticket_number: Mapped[str] = mapped_column(
        String(30),
        unique=True,
        nullable=False,
        index=True
    )

    pin_code: Mapped[str] = mapped_column(
        String(10),
        nullable=False
    )

    fault_type: Mapped[FaultType] = mapped_column(
        Enum(FaultType),
        nullable=False
    )

    transformer_id: Mapped[int] = mapped_column(
        ForeignKey("transformers.id"),
        nullable=False,
        index=True
    )

    upstream_pole_id: Mapped[int] = mapped_column(
        ForeignKey("poles.id"),
        nullable=False,
        index=True
    )

    downstream_pole_id: Mapped[int] = mapped_column(
        ForeignKey("poles.id"),
        nullable=False,
        index=True
    )

    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    summary: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
        default=""
    )

    status: Mapped[TicketStatus] = mapped_column(
        Enum(TicketStatus),
        default=TicketStatus.OPEN,
        nullable=False
    )

    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus),
        default=VerificationStatus.PENDING,
        nullable=False
    )

    detected_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    transformer = relationship(
        "Transformer"
    )

    upstream_pole = relationship(
        "Pole",
        foreign_keys=[upstream_pole_id]
    )

    downstream_pole = relationship(
        "Pole",
        foreign_keys=[downstream_pole_id]
    )