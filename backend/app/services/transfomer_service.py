from app.models.transformer import Transformer

from app.repository.transformer_repository import TransformerRepository


class TransformerService:

    @staticmethod
    def create(db, data):

        transformer = Transformer(

            name=data.name,

            latitude=data.latitude,

            longitude=data.longitude

        )

        return TransformerRepository.create(db, transformer)

    @staticmethod
    def get_all(db):

        return TransformerRepository.get_all(db)