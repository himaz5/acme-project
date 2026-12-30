"""Tests for order endpoints."""

from datetime import datetime


def _order_with_status(seed, status: str) -> dict[str, object]:
    return next(order for order in seed["orders"] if order["status"] == status)


def test_list_orders_is_paginated_and_newest_first(client, seed) -> None:
    expected_orders = sorted(
        seed["orders"],
        key=lambda order: (
            datetime.fromisoformat(order["created_at"]),
            order["id"],
        ),
        reverse=True,
    )

    response = client.get("/orders")

    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"items", "total", "page", "page_size"}
    assert data["total"] == 1000
    assert data["page"] == 1
    assert data["page_size"] == 20
    assert [order["id"] for order in data["items"]] == [
        order["id"] for order in expected_orders[:20]
    ]


def test_get_order_a_1001(client) -> None:
    response = client.get("/orders/A-1001")

    assert response.status_code == 200
    assert response.json()["id"] == "A-1001"


def test_get_unknown_order_returns_404(client) -> None:
    response = client.get("/orders/A-999999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"


def test_every_forward_transition_succeeds_and_persists(client, seed) -> None:
    transitions = (
        ("placed", "shipped"),
        ("shipped", "delivered"),
        ("delivered", "returned"),
        ("returned", "refunded"),
    )
    for current_status, next_status in transitions:
        order = _order_with_status(seed, current_status)
        order_id = order["id"]

        response = client.patch(
            f"/orders/{order_id}/status",
            json={"status": next_status},
        )

        assert response.status_code == 200
        assert response.json()["status"] == next_status
        persisted = client.get(f"/orders/{order_id}")
        assert persisted.status_code == 200
        assert persisted.json()["status"] == next_status


def test_skipping_a_status_step_returns_exact_conflict(client, seed) -> None:
    order = _order_with_status(seed, "placed")

    response = client.patch(
        f"/orders/{order['id']}/status",
        json={"status": "delivered"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Cannot change status from 'placed' to 'delivered'"
    )


def test_moving_backwards_returns_conflict(client, seed) -> None:
    order = _order_with_status(seed, "shipped")

    response = client.patch(
        f"/orders/{order['id']}/status",
        json={"status": "placed"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Cannot change status from 'shipped' to 'placed'"
    )


def test_same_status_returns_conflict(client, seed) -> None:
    order = _order_with_status(seed, "placed")

    response = client.patch(
        f"/orders/{order['id']}/status",
        json={"status": "placed"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Cannot change status from 'placed' to 'placed'"
    )


def test_refunded_order_cannot_change_status(client, seed) -> None:
    order = _order_with_status(seed, "refunded")

    response = client.patch(
        f"/orders/{order['id']}/status",
        json={"status": "placed"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Cannot change status from 'refunded' to 'placed'"
    )


def test_unknown_status_returns_422(client, seed) -> None:
    order = _order_with_status(seed, "placed")

    response = client.patch(
        f"/orders/{order['id']}/status",
        json={"status": "in_transit"},
    )

    assert response.status_code == 422


def test_updating_unknown_order_returns_404(client) -> None:
    response = client.patch(
        "/orders/A-999999/status",
        json={"status": "shipped"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"
