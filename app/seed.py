"""Seed database data from the project JSON fixture."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Customer, Order, Ticket

SEED_FILE = Path(__file__).resolve().parent.parent / "data" / "seed.json"


def _as_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def load_seed(db: Session, seed_file: Path = SEED_FILE) -> bool:
    """Load seed data once, when the customers table is empty."""
    if db.scalar(select(Customer).limit(1)) is not None:
        return False

    with seed_file.open("r", encoding="utf-8") as file:
        seed: dict[str, list[dict[str, Any]]] = json.load(file)

    try:
        for item in seed["customers"]:
            db.add(
                Customer(
                    id=item["id"],
                    name=item["name"],
                    email=item["email"],
                    phone=item["phone"],
                    city=item["city"],
                    state=item["state"],
                    created_at=_as_datetime(item["created_at"]),
                )
            )
        db.flush()

        for item in seed["orders"]:
            db.add(
                Order(
                    id=item["id"],
                    customer_id=item["customer_id"],
                    product=item["product"],
                    category=item["category"],
                    quantity=item["quantity"],
                    amount_inr=item["amount_inr"],
                    payment_method=item["payment_method"],
                    status=item["status"],
                    created_at=_as_datetime(item["created_at"]),
                )
            )
        db.flush()

        for item in seed["tickets"]:
            db.add(
                Ticket(
                    id=item["id"],
                    customer_id=item["customer_id"],
                    order_id=item["order_id"],
                    subject=item["subject"],
                    message=item["message"],
                    channel=item["channel"],
                    priority=item["priority"],
                    status=item["status"],
                    created_at=_as_datetime(item["created_at"]),
                )
            )
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
