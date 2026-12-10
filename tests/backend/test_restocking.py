"""
Tests for restocking order API endpoints.
"""
from datetime import datetime, timedelta

import pytest

from mock_data import restocking_orders


@pytest.fixture(autouse=True)
def empty_restocking_orders():
    """Restocking orders live in a module-level list; reset it around each test."""
    restocking_orders.clear()
    yield
    restocking_orders.clear()


def forecasts_by_sku(client):
    return {f["item_sku"]: f for f in client.get("/api/demand").json()}


class TestRestockingOrderEndpoints:
    """Test suite for restocking order endpoints."""

    def test_get_restocking_orders_empty(self, client):
        """Test that no restocking orders exist before any submission."""
        response = client.get("/api/restocking-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_restocking_order(self, client):
        """Test submitting a valid restocking order."""
        payload = {
            "budget": 50000,
            "items": [
                {"item_sku": "WDG-001", "quantity": 100},
                {"item_sku": "GSK-203", "quantity": 600},
            ],
        }
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 200

        order = response.json()
        for field in ["id", "order_number", "submitted_at", "items", "total_value",
                      "budget", "lead_time_days", "expected_delivery", "status"]:
            assert field in order
        assert order["status"] == "Submitted"
        assert order["order_number"].startswith("RST-")
        assert order["budget"] == 50000
        assert len(order["items"]) == 2

    def test_restocking_order_prices_come_from_forecasts(self, client):
        """Test that line totals and order total are computed server-side."""
        forecasts = forecasts_by_sku(client)
        payload = {
            "budget": 50000,
            "items": [
                {"item_sku": "WDG-001", "quantity": 100},
                {"item_sku": "GSK-203", "quantity": 600},
            ],
        }
        order = client.post("/api/restocking-orders", json=payload).json()

        expected_total = 0
        for item in order["items"]:
            forecast = forecasts[item["item_sku"]]
            assert item["item_name"] == forecast["item_name"]
            assert item["unit_cost"] == forecast["unit_cost"]
            assert item["lead_time_days"] == forecast["lead_time_days"]
            assert abs(item["line_total"] - item["quantity"] * forecast["unit_cost"]) < 0.01
            expected_total += item["line_total"]

        assert abs(order["total_value"] - expected_total) < 0.01

    def test_restocking_order_lead_time_calculation(self, client):
        """Test that the order lead time is the longest item lead time."""
        forecasts = forecasts_by_sku(client)
        payload = {
            "budget": 50000,
            "items": [
                {"item_sku": "MTR-304", "quantity": 10},
                {"item_sku": "FLT-405", "quantity": 100},
            ],
        }
        order = client.post("/api/restocking-orders", json=payload).json()

        expected = max(forecasts["MTR-304"]["lead_time_days"], forecasts["FLT-405"]["lead_time_days"])
        assert order["lead_time_days"] == expected

        submitted = datetime.fromisoformat(order["submitted_at"])
        delivery = datetime.fromisoformat(order["expected_delivery"])
        assert delivery - submitted == timedelta(days=expected)

    def test_created_order_appears_in_list(self, client):
        """Test that submitted orders are listed, most recent first."""
        first = client.post("/api/restocking-orders",
                            json={"budget": 1000, "items": [{"item_sku": "GSK-203", "quantity": 10}]}).json()
        second = client.post("/api/restocking-orders",
                             json={"budget": 1000, "items": [{"item_sku": "FLT-405", "quantity": 10}]}).json()
        assert first["order_number"] != second["order_number"]

        listed = client.get("/api/restocking-orders").json()
        assert [o["id"] for o in listed] == [second["id"], first["id"]]

    def test_create_restocking_order_over_budget(self, client):
        """Test that an order costing more than the budget is rejected."""
        payload = {"budget": 100, "items": [{"item_sku": "MTR-304", "quantity": 1}]}
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400
        assert "budget" in response.json()["detail"].lower()
        assert client.get("/api/restocking-orders").json() == []

    def test_create_restocking_order_unknown_sku(self, client):
        """Test that an unknown SKU is rejected."""
        payload = {"budget": 10000, "items": [{"item_sku": "NOPE-999", "quantity": 1}]}
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400
        assert "unknown sku" in response.json()["detail"].lower()

    @pytest.mark.parametrize("quantity", [0, -5])
    def test_create_restocking_order_non_positive_quantity(self, client, quantity):
        """Test that zero or negative quantities are rejected."""
        payload = {"budget": 10000, "items": [{"item_sku": "GSK-203", "quantity": quantity}]}
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400
        assert "quantity" in response.json()["detail"].lower()

    def test_create_restocking_order_no_items(self, client):
        """Test that an order without items is rejected."""
        response = client.post("/api/restocking-orders", json={"budget": 10000, "items": []})
        assert response.status_code == 400
        assert "at least one item" in response.json()["detail"].lower()
