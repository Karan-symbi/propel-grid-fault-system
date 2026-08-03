from datetime import datetime

from sqlalchemy import DateTime, Enum, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class ScheduledOutage(Base):
    """
    Represents a planned maintenance window during which a fault
    event should NOT create an incident ticket.

    scope:
        "feeder" -> applies to all transformers with feeder_id == target_id
        "dt"     -> applies to the single transformer with dt_id == target_id
    """

    __tablename__ = "scheduled_outages"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    scope: Mapped[str] = mapped_column(
        String(10),
        nullable=False
    )  # "feeder" | "dt"

    target_id: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True
    )

    start: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False
    )

    end: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False
    )

    reason: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        default=""
    )
