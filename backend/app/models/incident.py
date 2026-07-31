from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    transformer_id: Mapped[int] = mapped_column(
        ForeignKey("transformers.id"),
        nullable=False
    )

    upstream_pole_id: Mapped[int] = mapped_column(
        ForeignKey("poles.id"),
        nullable=False
    )

    downstream_pole_id: Mapped[int] = mapped_column(
        ForeignKey("poles.id"),
        nullable=False
    )

    confidence: Mapped[float] = mapped_column(Float)

    status: Mapped[str] = mapped_column(
        String(20),
        default="OPEN"
    )

    detected_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )

    resolved_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=True
    )

    transformer = relationship("Transformer")

    upstream_pole = relationship(
        "Pole",
        foreign_keys=[upstream_pole_id]
    )

    downstream_pole = relationship(
        "Pole",
        foreign_keys=[downstream_pole_id]
    )