from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Pole(Base):
    __tablename__ = "poles"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    pole_number: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False
    )

    transformer_id: Mapped[int] = mapped_column(
        ForeignKey("transformers.id"),
        nullable=False
    )

    latitude: Mapped[float] = mapped_column(Float)

    longitude: Mapped[float] = mapped_column(Float)

    status: Mapped[str] = mapped_column(
        String(20),
        default="ONLINE"
    )

    last_seen: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )

    transformer = relationship("Transformer")