import random

from sqlalchemy.orm import Session

from app.models.connection import Connection
from app.models.pole import Pole
from app.models.transformer import Transformer

from app.repository.network_repository import NetworkRepository
from app.utils.id_generator import IDGenerator


class NetworkService:

    def __init__(self):
        self.repository = NetworkRepository()

    # ==========================================================
    # Main Function
    # ==========================================================
    # Named `generate_network` (no underscore) to match the call
    # in app/api/routes/network.py: service.generate_network(...)

    def generate_network(self, db: Session, config):

        print("Generating transformers...")

        transformers = self._generate_transformers(config)

        print("Saving transformers...")

        transformers = self.repository.save_transformers(
            db,
            transformers
        )

        print(f"{len(transformers)} transformers saved.")

        # ------------------------------------------------------

        print("Generating poles...")

        poles = self._generate_poles(
            transformers,
            config
        )

        print("Saving poles...")

        poles = self.repository.save_poles(
            db,
            poles
        )

        print(f"{len(poles)} poles saved.")

        # ------------------------------------------------------

        print("Generating connections...")

        connections = self._generate_connections(
            db,
            transformers
        )

        print("Saving connections...")

        self.repository.save_connections(
            db,
            connections
        )

        print(f"{len(connections)} connections saved.")

        # ------------------------------------------------------

        self._print_generation_summary(
            transformers,
            poles,
            connections
        )

        # Step 1A:
        # Stub only.
        # Step 1C will print a real tree.

        self._print_ascii_tree()

        # ------------------------------------------------------

        return {
            "message": "Network generated successfully.",
            "transformers": len(transformers),
            "poles": len(poles),
            "connections": len(connections)
        }

    # ==========================================================
    # Generate Transformers
    # ==========================================================

    def _generate_transformers(self, config):

        transformers = []

        for i in range(1, config.transformers + 1):

            transformer = Transformer(

                dt_id=f"D-{i:04d}",

                feeder_id=f"F-{((i - 1) % config.feeders) + 1:02d}",

                latitude=12.900000 + random.uniform(0, 0.1),

                longitude=77.500000 + random.uniform(0, 0.1),

                capacity_kva=random.choice(
                    [100, 160, 250, 400]
                ),

                households_served=random.randint(
                    150,
                    450
                )

            )

            transformers.append(transformer)

        return transformers

    # ==========================================================
    # Generate Poles
    # ==========================================================

    def _generate_poles(
        self,
        transformers,
        config
    ):

        poles = []

        for transformer in transformers:

            pole_count = random.randint(
                max(
                    9,
                    config.avg_poles_per_transformer - 10
                ),
                config.avg_poles_per_transformer + 10
            )

            previous_pole = None

            for seq in range(1, pole_count + 1):

                has_device = (
                    random.random()
                    <= config.device_coverage
                )

                pole = Pole(

                    pole_id=IDGenerator.next_pole_id(),

                    transformer_id=transformer.id,

                    feeder_id=transformer.feeder_id,

                    latitude=transformer.latitude +
                    random.uniform(-0.003, 0.003),

                    longitude=transformer.longitude +
                    random.uniform(-0.003, 0.003),

                    seq_on_line=seq,

                    parent_pole_id=(
                        previous_pole.pole_id
                        if previous_pole
                        else None
                    ),

                    pole_type=random.choice(
                        [
                            "LT-9m-PCC",
                            "LT-8m-Steel"
                        ]
                    ),

                    ward=f"W-{random.randint(1,150):03d}",

                    pincode=f"560{random.randint(1,99):03d}",

                    device_id=(
                        IDGenerator.next_device_id(
                            transformer.dt_id
                        )
                        if has_device
                        else None
                    ),

                    has_device=has_device

                )

                previous_pole = pole

                poles.append(pole)

        return poles

    # ==========================================================
    # Generate Connections
    # ==========================================================

    def _generate_connections(
        self,
        db: Session,
        transformers
    ):

        connections = []

        for transformer in transformers:

            poles = self.repository.get_poles_by_transformer(
                db,
                transformer.id
            )

            if len(poles) < 2:
                continue

            for i in range(len(poles) - 1):

                connection = Connection(

                    parent_pole_id=poles[i].id,

                    child_pole_id=poles[i + 1].id,

                    inferred=False,

                    confidence=1.0

                )

                connections.append(connection)

        return connections

    # ==========================================================
    # Generation Summary
    # ==========================================================

    def _print_generation_summary(
        self,
        transformers,
        poles,
        connections
    ):

        print("\n==============================")

        print("NETWORK GENERATION SUMMARY")

        print("==============================")

        print(f"Transformers : {len(transformers)}")

        print(f"Poles        : {len(poles)}")

        print(f"Connections  : {len(connections)}")

        print("==============================\n")

    # ==========================================================
    # ASCII Tree
    # ==========================================================

    def _print_ascii_tree(self):

        print(
            "\nASCII tree printing will be added in Step 1C.\n"
        )