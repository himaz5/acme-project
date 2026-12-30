"""Tests for ticket endpoints."""

import pytest


def _ticket_payload(customer_id: int) -> dict[str, object]:
    return {
        "customer_id": customer_id,
        "subject": "Delivery question",
        "message": "Please check the delivery status for my order.",
    }


def test_create_ticket_without_order_uses_defaults(client, seed) -> None:
    customer_id = seed["customers"][0]["id"]

    response = client.post("/tickets", json=_ticket_payload(customer_id))

    assert response.status_code == 201
    ticket = response.json()
    assert ticket["status"] == "open"
    assert ticket["order_id"] is None
    assert ticket["channel"] == "email"
    assert ticket["priority"] == "medium"


def test_create_ticket_with_customers_own_order_succeeds(client, seed) -> None:
    order = seed["orders"][0]
    payload = _ticket_payload(order["customer_id"])
    payload["order_id"] = order["id"]

    response = client.post("/tickets", json=payload)

    assert response.status_code == 201
    assert response.json()["order_id"] == order["id"]
    assert response.json()["customer_id"] == order["customer_id"]


def test_create_ticket_for_unknown_customer_returns_404(client) -> None:
    response = client.post("/tickets", json=_ticket_payload(999999))

    assert response.status_code == 404
    assert response.json()["detail"] == "Customer not found"


@pytest.mark.parametrize(
    ("order_id", "expected_detail"),
    [
        ("A-999999", "Order not found for this customer"),
        (None, "Order not found for this customer"),
    ],
)
def test_create_ticket_with_unknown_or_foreign_order_returns_404(
    client,
    seed,
    order_id,
    expected_detail,
) -> None:
    if order_id is None:
        order = seed["orders"][0]
        customer_id = next(
            customer["id"]
            for customer in seed["customers"]
            if customer["id"] != order["customer_id"]
        )
        order_id = order["id"]
    else:
        customer_id = seed["customers"][0]["id"]

    payload = _ticket_payload(customer_id)
    payload["order_id"] = order_id
    response = client.post("/tickets", json=payload)

    assert response.status_code == 404
    assert response.json()["detail"] == expected_detail


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("subject", "Hi"),
        ("message", "Help"),
        ("channel", "sms"),
        ("priority", "urgent"),
    ],
)
def test_create_ticket_rejects_invalid_fields(client, seed, field, value) -> None:
    payload = _ticket_payload(seed["customers"][0]["id"])
    payload[field] = value

    response = client.post("/tickets", json=payload)

    assert response.status_code == 422


def test_new_ticket_appears_first_in_customer_queue(client, seed) -> None:
    customer_id = seed["customers"][0]["id"]
    created = client.post("/tickets", json=_ticket_payload(customer_id))
    assert created.status_code == 201

    response = client.get("/tickets", params={"customer_id": customer_id})

    assert response.status_code == 200
    assert response.json()["items"][0]["id"] == created.json()["id"]


def test_list_tickets_filtered_by_status_matches_seed(client, seed) -> None:
    ticket_status = seed["tickets"][0]["status"]
    expected_count = sum(
        ticket["status"] == ticket_status for ticket in seed["tickets"]
    )

    response = client.get("/tickets", params={"status": ticket_status})

    assert response.status_code == 200
    assert response.json()["total"] == expected_count


def test_list_tickets_filtered_by_priority_matches_seed(client, seed) -> None:
    priority = seed["tickets"][0]["priority"]
    expected_count = sum(ticket["priority"] == priority for ticket in seed["tickets"])

    response = client.get("/tickets", params={"priority": priority})

    assert response.status_code == 200
    assert response.json()["total"] == expected_count


def test_list_tickets_filtered_by_customer_matches_seed(client, seed) -> None:
    customer_id = seed["tickets"][0]["customer_id"]
    expected_count = sum(
        ticket["customer_id"] == customer_id for ticket in seed["tickets"]
    )

    response = client.get("/tickets", params={"customer_id": customer_id})

    assert response.status_code == 200
    assert response.json()["total"] == expected_count


def test_list_tickets_combines_filters(client, seed) -> None:
    ticket = seed["tickets"][0]
    expected_count = sum(
        candidate["status"] == ticket["status"]
        and candidate["priority"] == ticket["priority"]
        and candidate["customer_id"] == ticket["customer_id"]
        for candidate in seed["tickets"]
    )

    response = client.get(
        "/tickets",
        params={
            "status": ticket["status"],
            "priority": ticket["priority"],
            "customer_id": ticket["customer_id"],
        },
    )

    assert response.status_code == 200
    assert response.json()["total"] == expected_count


def test_get_ticket(client, seed) -> None:
    expected = seed["tickets"][0]

    response = client.get(f"/tickets/{expected['id']}")

    assert response.status_code == 200
    assert response.json()["id"] == expected["id"]
    assert response.json()["subject"] == expected["subject"]


def test_get_unknown_ticket_returns_404(client) -> None:
    response = client.get("/tickets/999999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Ticket not found"


def test_ticket_status_can_progress_to_closed(client, seed) -> None:
    customer_id = seed["customers"][0]["id"]
    created = client.post("/tickets", json=_ticket_payload(customer_id))
    ticket_id = created.json()["id"]

    for ticket_status in ("in_progress", "resolved", "closed"):
        response = client.patch(
            f"/tickets/{ticket_id}/status",
            json={"status": ticket_status},
        )
        assert response.status_code == 200
        assert response.json()["status"] == ticket_status


@pytest.mark.parametrize("new_status", ["open", "closed"])
def test_closed_ticket_rejects_any_status_change(
    client,
    seed,
    new_status,
) -> None:
    closed_ticket = next(
        ticket for ticket in seed["tickets"] if ticket["status"] == "closed"
    )

    response = client.patch(
        f"/tickets/{closed_ticket['id']}/status",
        json={"status": new_status},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Closed tickets cannot be reopened"


def test_unknown_ticket_status_returns_422(client, seed) -> None:
    ticket_id = seed["tickets"][0]["id"]

    response = client.patch(
        f"/tickets/{ticket_id}/status",
        json={"status": "waiting"},
    )

    assert response.status_code == 422


def test_updating_unknown_ticket_returns_404(client) -> None:
    response = client.patch(
        "/tickets/999999/status",
        json={"status": "resolved"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Ticket not found"
