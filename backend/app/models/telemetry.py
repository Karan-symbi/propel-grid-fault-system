from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import TelemetryEvent


class Telemetry(Base):
    __tablename__ = "telemetry"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    pole_id: Mapped[int] = mapped_column(
        ForeignKey("poles.id"),
        nullable=False,
        index=True
    )

    device_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    event: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    energized: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False
    )

    seq: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    battery_mv: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    rssi: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    firmware: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    timestamp: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False
    )

    pole = relationship(
        "Pole"
    )