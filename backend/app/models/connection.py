from datetime import datetime

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Connection(Base):
    __tablename__ = "connections"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    parent_pole_id: Mapped[int] = mapped_column(
        ForeignKey("poles.id"),
        nullable=False
    )

    child_pole_id: Mapped[int] = mapped_column(
        ForeignKey("poles.id"),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )

    parent_pole = relationship(
        "Pole",
        foreign_keys=[parent_pole_id]
    )

    child_pole = relationship(
        "Pole",
        foreign_keys=[child_pole_id]
    )