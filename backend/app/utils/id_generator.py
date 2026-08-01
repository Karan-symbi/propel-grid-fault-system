class IDGenerator:
    """
    Generates department-style IDs.
    """

    pole_counter = 1

    @classmethod
    def next_pole_id(cls) -> str:
        pole_id = f"P-{cls.pole_counter:06d}"
        cls.pole_counter += 1
        return pole_id

    @classmethod
    def next_device_id(cls, dt_id: str) -> str:
        return f"KSPDB-{dt_id}-{cls.pole_counter:06d}"