from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Telemetry(Base):
    __tablename__ = "telemetry"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    pole_id: Mapped[int] = mapped_column(
        ForeignKey("poles.id"),
        nullable=False
    )

    voltage: Mapped[float] = mapped_column(Float)

    current: Mapped[float] = mapped_column(Float)

    power: Mapped[float] = mapped_column(Float)

    is_alive: Mapped[bool] = mapped_column(
        Boolean,
        default=True
    )

    timestamp: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )

    pole = relationship("Pole")