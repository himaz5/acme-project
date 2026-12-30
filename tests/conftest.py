"""Shared pytest fixtures."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.seed import load_seed


@pytest.fixture(scope="session")
def seed() -> dict[str, list[dict[str, object]]]:
    """Return the shared seed fixture for data-derived assertions."""
    seed_path = Path(__file__).resolve().parent.parent / "data" / "seed.json"
    with seed_path.open("r", encoding="utf-8") as file:
        return json.load(file)


@pytest.fixture
def client() -> Iterator[TestClient]:
    """Provide an isolated in-memory database and TestClient."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    db = testing_session()
    try:
        load_seed(db)
    finally:
        db.close()

    def override_get_db() -> Iterator[Session]:
        session = testing_session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        app.dependency_overrides.clear()
        test_client.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
