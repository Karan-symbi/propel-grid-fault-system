from datetime import datetime

from sqlalchemy import String, Float, DateTime, Enum
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models.enums import TransformerStatus


class Transformer(Base):
    __tablename__ = "transformers"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    name: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False
    )

    latitude: Mapped[float] = mapped_column(Float)

    longitude: Mapped[float] = mapped_column(Float)

    status: Mapped[TransformerStatus] = mapped_column(
        Enum(TransformerStatus),
        default=TransformerStatus.ACTIVE,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )