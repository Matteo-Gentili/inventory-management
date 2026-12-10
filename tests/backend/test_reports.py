"""
Tests for reports API endpoints.
"""
import pytest


class TestQuarterlyReportEndpoints:
    """Test suite for the quarterly report endpoint."""

    def test_get_quarterly_reports(self, client):
        """Test getting quarterly reports without filters."""
        response = client.get("/api/reports/quarterly")
        assert response.status_code == 200

        data = response.json()
        assert [q["quarter"] for q in data] == ["Q1-2025", "Q2-2025", "Q3-2025", "Q4-2025"]
        for quarter in data:
            for field in ["total_orders", "total_revenue", "delivered_orders",
                          "avg_order_value", "fulfillment_rate"]:
                assert field in quarter

    def test_quarterly_totals_match_orders(self, client):
        """Test that quarterly order counts and revenue add up to all orders."""
        orders = client.get("/api/orders").json()
        quarters = client.get("/api/reports/quarterly").json()

        assert sum(q["total_orders"] for q in quarters) == len(orders)
        assert abs(sum(q["total_revenue"] for q in quarters)
                   - sum(o["total_value"] for o in orders)) < 0.01

    @pytest.mark.parametrize("query, order_query", [
        ("warehouse=Tokyo", "warehouse=Tokyo"),
        ("category=sensors", "category=sensors"),
        ("status=delivered", "status=delivered"),
        ("warehouse=London&category=actuators&status=shipped",
         "warehouse=London&category=actuators&status=shipped"),
    ])
    def test_quarterly_reports_filters(self, client, query, order_query):
        """Test that quarterly reports apply the same filters as /api/orders."""
        orders = client.get(f"/api/orders?{order_query}").json()
        quarters = client.get(f"/api/reports/quarterly?{query}").json()

        assert sum(q["total_orders"] for q in quarters) == len(orders)
        assert abs(sum(q["total_revenue"] for q in quarters)
                   - sum(o["total_value"] for o in orders)) < 0.01

    def test_quarterly_reports_by_quarter(self, client):
        """Test that a quarter filter returns only that quarter."""
        data = client.get("/api/reports/quarterly?month=Q3-2025").json()
        assert [q["quarter"] for q in data] == ["Q3-2025"]

    def test_quarterly_fulfillment_rate_calculation(self, client):
        """Test fulfillment rate and average order value calculations."""
        for quarter in client.get("/api/reports/quarterly").json():
            expected_rate = round(quarter["delivered_orders"] / quarter["total_orders"] * 100, 1)
            assert quarter["fulfillment_rate"] == expected_rate
            expected_avg = round(quarter["total_revenue"] / quarter["total_orders"], 2)
            assert quarter["avg_order_value"] == expected_avg


class TestMonthlyTrendEndpoints:
    """Test suite for the monthly trends endpoint."""

    def test_get_monthly_trends(self, client):
        """Test getting monthly trends without filters, sorted by month."""
        response = client.get("/api/reports/monthly-trends")
        assert response.status_code == 200

        data = response.json()
        assert len(data) == 12
        months = [m["month"] for m in data]
        assert months == sorted(months)
        for month in data:
            for field in ["month", "order_count", "revenue", "delivered_count"]:
                assert field in month

    def test_monthly_trends_by_warehouse(self, client):
        """Test that the warehouse filter applies to monthly trends."""
        orders = client.get("/api/orders?warehouse=San Francisco").json()
        months = client.get("/api/reports/monthly-trends?warehouse=San Francisco").json()
        assert sum(m["order_count"] for m in months) == len(orders)

    def test_monthly_trends_by_month(self, client):
        """Test that a month filter returns only that month."""
        data = client.get("/api/reports/monthly-trends?month=2025-03").json()
        assert [m["month"] for m in data] == ["2025-03"]

    def test_monthly_trends_all_filter_is_ignored(self, client):
        """Test that 'all' values behave like no filter."""
        unfiltered = client.get("/api/reports/monthly-trends").json()
        with_all = client.get(
            "/api/reports/monthly-trends?warehouse=all&category=all&status=all&month=all"
        ).json()
        assert with_all == unfiltered
