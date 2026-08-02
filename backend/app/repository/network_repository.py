from sqlalchemy.orm import Session

from app.models.connection import Connection
from app.models.pole import Pole
from app.models.transformer import Transformer


class NetworkRepository:

    def save_transformers(
        self,
        db: Session,
        transformers: list[Transformer]
    ) -> list[Transformer]:

        db.add_all(transformers)
        db.commit()

        for transformer in transformers:
            db.refresh(transformer)

        return transformers

    def save_poles(
        self,
        db: Session,
        poles: list[Pole]
    ) -> list[Pole]:

        db.add_all(poles)
        db.commit()

        return poles

    def get_poles_by_transformer(
        self,
        db: Session,
        transformer_id: int
    ) -> list[Pole]:

        return (
            db.query(Pole)
            .filter(Pole.transformer_id == transformer_id)
            .order_by(Pole.seq_on_line)
            .all()
        )

    def save_connections(
        self,
        db: Session,
        connections: list[Connection]
    ) -> list[Connection]:

        db.add_all(connections)
        db.commit()

        return connections

    # ==========================================================
    # Step 2: single call that returns everything Localization
    # needs for one transformer - avoids two separate round trips
    # ==========================================================

    def get_network(
        self,
        db: Session,
        transformer_id: int
    ):

        transformer = (
            db.query(Transformer)
            .filter(
                Transformer.id == transformer_id
            )
            .first()
        )

        poles = (
            db.query(Pole)
            .filter(
                Pole.transformer_id == transformer_id
            )
            .all()
        )

        connections = (
            db.query(Connection)
            .join(
                Pole,
                Connection.parent_pole_id == Pole.id
            )
            .filter(
                Pole.transformer_id == transformer_id
            )
            .all()
        )

        return transformer, poles, connections

    def get_transformers(
        self,
        db: Session
    ) -> list[Transformer]:

        return (
            db.query(Transformer)
            .order_by(Transformer.dt_id)
            .all()
        )

    def get_connections_by_transformer(
        self,
        db: Session,
        transformer_id: int
    ):

        return (
            db.query(Connection)
            .join(
                Pole,
                Connection.parent_pole_id == Pole.id
            )
            .filter(
                Pole.transformer_id == transformer_id
            )
            .all()
        )

    def get_poles_lookup(
        self,
        db: Session,
        transformer_id: int
    ):

        poles = (
            db.query(Pole)
            .filter(
                Pole.transformer_id == transformer_id
            )
            .all()
        )

        return {
            pole.id: pole
            for pole in poles
        }

    def get_connections_by_transformer(
        self,
        db: Session,
        transformer_id: int
    ):

        return (
            db.query(Connection)
            .join(
                Pole,
                Connection.parent_pole_id == Pole.id
            )
            .filter(
                Pole.transformer_id == transformer_id
            )
            .all()
        )