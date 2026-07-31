from sqlalchemy.orm import Session

from app.models.transformer import Transformer


class TransformerRepository:

    @staticmethod
    def create(db: Session, transformer: Transformer):

        db.add(transformer)

        db.commit()

        db.refresh(transformer)

        return transformer

    @staticmethod
    def get_all(db: Session):

        return db.query(Transformer).all()