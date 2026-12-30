"""Tests for customer endpoints."""

from datetime import datetime


def test_list_customers_default_paging(client) -> None:
    response = client.get("/customers")

    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"items", "total", "page", "page_size"}
    assert data["total"] == 200
    assert data["page"] == 1
    assert data["page_size"] == 20
    assert len(data["items"]) == 20


def test_list_customers_rejects_page_size_over_100(client) -> None:
    response = client.get("/customers?page_size=101")

    assert response.status_code == 422


def test_list_customers_rejects_page_size_below_1(client) -> None:
    response = client.get("/customers?page_size=0")

    assert response.status_code == 422


def test_list_customers_rejects_page_below_1(client) -> None:
    response = client.get("/customers?page=0")

    assert response.status_code == 422


def test_list_customers_filters_by_city(client, seed) -> None:
    city = seed["customers"][0]["city"]
    expected_count = sum(customer["city"] == city for customer in seed["customers"])

    response = client.get("/customers", params={"city": city, "page_size": 100})

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == expected_count
    assert all(customer["city"] == city for customer in data["items"])


def test_get_customer(client, seed) -> None:
    expected = seed["customers"][0]

    response = client.get(f"/customers/{expected['id']}")

    assert response.status_code == 200
    assert response.json()["id"] == expected["id"]
    assert response.json()["email"] == expected["email"]


def test_get_unknown_customer_returns_404(client) -> None:
    response = client.get("/customers/999999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Customer not found"


def test_customer_orders_are_newest_first_and_belong_to_customer(
    client,
    seed,
) -> None:
    customer_id = seed["orders"][0]["customer_id"]
    expected_orders = [
        order for order in seed["orders"] if order["customer_id"] == customer_id
    ]
    expected_orders.sort(
        key=lambda order: (datetime.fromisoformat(order["created_at"]), order["id"]),
        reverse=True,
    )

    response = client.get(f"/customers/{customer_id}/orders")

    assert response.status_code == 200
    orders = response.json()
    assert [order["id"] for order in orders] == [
        order["id"] for order in expected_orders
    ]
    assert all(order["customer_id"] == customer_id for order in orders)


def test_orders_of_unknown_customer_returns_404(client) -> None:
    response = client.get("/customers/999999/orders")

    assert response.status_code == 404
    assert response.json()["detail"] == "Customer not found"
