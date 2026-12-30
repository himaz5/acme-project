"""Tests for order search and date filtering."""

from datetime import datetime, time


def _created_at(order: dict[str, object]) -> datetime:
    return datetime.fromisoformat(order["created_at"])


def test_search_without_filters_returns_all_orders(client) -> None:
    response = client.get("/orders/search")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1000
    assert data["page"] == 1
    assert data["page_size"] == 20


def test_search_by_status_matches_seed_count(client, seed) -> None:
    status = seed["orders"][0]["status"]
    expected_count = sum(order["status"] == status for order in seed["orders"])

    response = client.get("/orders/search", params={"status": status})

    assert response.status_code == 200
    assert response.json()["total"] == expected_count


def test_search_by_customer_matches_seed_count(client, seed) -> None:
    customer_id = seed["orders"][0]["customer_id"]
    expected_count = sum(
        order["customer_id"] == customer_id for order in seed["orders"]
    )

    response = client.get("/orders/search", params={"customer_id": customer_id})

    assert response.status_code == 200
    assert response.json()["total"] == expected_count


def test_search_from_date_matches_seed_count(client, seed) -> None:
    boundary = _created_at(seed["orders"][len(seed["orders"]) // 2]).date()
    expected_count = sum(
        _created_at(order).date() >= boundary for order in seed["orders"]
    )

    response = client.get(
        "/orders/search",
        params={"date_from": boundary.isoformat()},
    )

    assert response.status_code == 200
    assert response.json()["total"] == expected_count


def test_search_to_date_matches_seed_count(client, seed) -> None:
    boundary = _created_at(seed["orders"][len(seed["orders"]) // 2]).date()
    expected_count = sum(
        _created_at(order).date() <= boundary for order in seed["orders"]
    )

    response = client.get(
        "/orders/search",
        params={"date_to": boundary.isoformat()},
    )

    assert response.status_code == 200
    assert response.json()["total"] == expected_count


def test_search_combines_all_filters(client, seed) -> None:
    sample = seed["orders"][0]
    boundary = _created_at(sample).date()
    expected_count = sum(
        order["status"] == sample["status"]
        and order["customer_id"] == sample["customer_id"]
        and _created_at(order).date() >= boundary
        and _created_at(order).date() <= boundary
        for order in seed["orders"]
    )

    response = client.get(
        "/orders/search",
        params={
            "status": sample["status"],
            "customer_id": sample["customer_id"],
            "date_from": boundary.isoformat(),
            "date_to": boundary.isoformat(),
        },
    )

    assert response.status_code == 200
    assert response.json()["total"] == expected_count


def test_date_to_includes_the_entire_day(client, seed) -> None:
    late_order = next(
        order for order in seed["orders"] if _created_at(order).time() > time.min
    )
    boundary = _created_at(late_order).date()
    expected_orders = [
        order for order in seed["orders"] if _created_at(order).date() == boundary
    ]

    response = client.get(
        "/orders/search",
        params={
            "date_from": boundary.isoformat(),
            "date_to": boundary.isoformat(),
            "page_size": 100,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == len(expected_orders)
    assert late_order["id"] in [order["id"] for order in data["items"]]


def test_search_rejects_reversed_date_range(client) -> None:
    response = client.get(
        "/orders/search",
        params={"date_from": "2026-03-02", "date_to": "2026-03-01"},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "date_from must be on or before date_to"


def test_search_rejects_invalid_status(client) -> None:
    response = client.get("/orders/search", params={"status": "in_transit"})

    assert response.status_code == 422


def test_search_rejects_malformed_date(client) -> None:
    response = client.get("/orders/search", params={"date_from": "2026-13-40"})

    assert response.status_code == 422


def test_search_results_are_newest_first(client, seed) -> None:
    expected_orders = sorted(
        seed["orders"],
        key=lambda order: (_created_at(order), order["id"]),
        reverse=True,
    )

    response = client.get("/orders/search", params={"page_size": 100})

    assert response.status_code == 200
    assert [order["id"] for order in response.json()["items"]] == [
        order["id"] for order in expected_orders[:100]
    ]


def test_search_last_page_and_page_past_end(client) -> None:
    last_page = client.get(
        "/orders/search",
        params={"page": 50, "page_size": 20},
    )
    past_end = client.get(
        "/orders/search",
        params={"page": 51, "page_size": 20},
    )

    assert last_page.status_code == 200
    assert len(last_page.json()["items"]) == 20
    assert past_end.status_code == 200
    assert past_end.json()["items"] == []
    assert past_end.json()["total"] == last_page.json()["total"] == 1000


def test_order_lookup_still_works_after_search_route(client) -> None:
    response = client.get("/orders/A-1001")

    assert response.status_code == 200
    assert response.json()["id"] == "A-1001"
