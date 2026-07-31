from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


from app.models.transformer import Transformer
from app.models.pole import Pole
from app.models.connection import Connection
from app.models.telemetry import Telemetry
from app.models.incident import Incident