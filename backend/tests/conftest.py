"""
Pytest fixtures for Propel Grid localization tests.

Uses an in-memory SQLite database so tests can run without PostgreSQL.
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from app.database.base import Base
import app.models  # noqa: F401 — registers all models
from app.services.network_service import NetworkService
from app.schemas.network import NetworkGenerationRequest


@pytest.fixture(scope="session")
def engine():
    """In-memory SQLite engine shared across the test session."""
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=eng)
    return eng


@pytest.fixture
def db(engine) -> Session:
    """Per-test database session with automatic rollback."""
    TestSession = sessionmaker(bind=engine)
    session = TestSession()

    # Clean all tables before each test
    for table in reversed(Base.metadata.sorted_tables):
        session.execute(table.delete())
    session.commit()

    yield session
    session.rollback()
    session.close()


@pytest.fixture
def seeded_db(db: Session) -> Session:
    """Database pre-loaded with a small synthetic network."""
    service = NetworkService()
    config = NetworkGenerationRequest(
        substations=1,
        feeders=2,
        transformers=4,
        avg_poles_per_transformer=15,
        branch_probability=0.25,
        device_coverage=1.0,      # 100% devices for test determinism
        unknown_topology_ratio=0.0,  # all RECORDED for deterministic topology
    )
    service.generate_network(db=db, config=config)
    return db
