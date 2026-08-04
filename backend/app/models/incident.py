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

    # ------------------------------------------------------------------
    # Structured AI output fields — populated by IncidentSummaryService
    # when GEMINI_API_KEY is configured and the call succeeds.
    # All nullable: old rows and fallback rows (Gemini failure) leave
    # these None. The existing `summary` column above is the flat-text
    # fallback used when these are null.
    # ------------------------------------------------------------------
    executive_summary: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        default=None,
    )

    probable_root_cause: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        default=None,
    )

    customer_impact: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        default=None,
    )

    recommended_action: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        default=None,
    )

    # Priority as a string: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL"
    ai_priority: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        default=None,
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