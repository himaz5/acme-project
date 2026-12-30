"""Tests for database seed loading."""

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.models import Customer, Order, Ticket
from app.seed import load_seed


def test_load_seed_loads_all_records_once() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    with session_factory() as db:
        assert load_seed(db) is True
        customer_count = db.scalar(select(func.count()).select_from(Customer))
        order_count = db.scalar(select(func.count()).select_from(Order))
        ticket_count = db.scalar(select(func.count()).select_from(Ticket))

        assert customer_count == 200
        assert order_count == 1000
        assert ticket_count == 300
        assert load_seed(db) is False

    engine.dispose()
