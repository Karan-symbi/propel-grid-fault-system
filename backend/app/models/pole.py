from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Pole(Base):
    __tablename__ = "poles"

    # ==========================================================
    # Primary Key
    # ==========================================================

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    # ==========================================================
    # Department IDs
    # ==========================================================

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

    # ==========================================================
    # Location
    # ==========================================================

    latitude: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    longitude: Mapped[float] = mapped_column(
        Float,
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

    # ==========================================================
    # Network Topology
    # ==========================================================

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

    # ==========================================================
    # Telemetry Device
    # ==========================================================

    device_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    has_device: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    # ==========================================================
    # Current Live State
    # (Updated whenever telemetry arrives)
    # ==========================================================

    is_energized: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    last_seq: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    last_event: Mapped[str] = mapped_column(
        String(30),
        default="heartbeat",
        nullable=False
    )

    last_seen: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    # ==========================================================
    # Metadata
    # ==========================================================

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    # ==========================================================
    # Relationships
    # ==========================================================

    transformer = relationship(
        "Transformer",
        back_populates="poles"
    )