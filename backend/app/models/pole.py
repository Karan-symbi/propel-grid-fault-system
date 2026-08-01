from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Pole(Base):
    __tablename__ = "poles"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    pole_id: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
        index=True
    )

    transformer_id: Mapped[int] = mapped_column(
        ForeignKey("transformers.id"),
        nullable=False,
        index=True
    )

    feeder_id: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True
    )

    latitude: Mapped[float] = mapped_column(Float, nullable=False)

    longitude: Mapped[float] = mapped_column(Float, nullable=False)

    seq_on_line: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    parent_pole_id: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True
    )

    pole_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    ward: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    pincode: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True
    )

    device_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    has_device: Mapped[bool] = mapped_column(
        Boolean,
        default=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )

    transformer = relationship(
        "Transformer",
        back_populates="poles"
    )