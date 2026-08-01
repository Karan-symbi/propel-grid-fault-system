from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Transformer(Base):
    __tablename__ = "transformers"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    dt_id: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
        index=True
    )

    feeder_id: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True
    )

    latitude: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    longitude: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    capacity_kva: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    households_served: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )

    poles = relationship(
        "Pole",
        back_populates="transformer",
        cascade="all, delete-orphan"
    )