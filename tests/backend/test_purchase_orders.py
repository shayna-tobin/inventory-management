"""
Tests for purchase order API endpoints.
"""
import pytest


def valid_backlog_item_id(client):
    """Return the id of a backlog item with no purchase order against it."""
    backlog = client.get("/api/backlog").json()
    for item in backlog:
        if not item["has_purchase_order"]:
            return item["id"]
    raise AssertionError("No backlog item without a purchase order")


class TestPurchaseOrdersEndpoints:
    """Test suite for purchase-order-related endpoints."""

    def test_get_all_purchase_orders(self, client):
        """Test getting all purchase orders."""
        response = client.get("/api/purchase-orders")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_create_purchase_order(self, client, reset_purchase_orders):
        """Test raising a purchase order against a backlog item."""
        backlog_item_id = valid_backlog_item_id(client)

        response = client.post("/api/purchase-orders", json={
            "backlog_item_id": backlog_item_id,
            "supplier_name": "FilterMax Inc",
            "quantity": 350,
            "unit_cost": 12.75,
            "expected_delivery_date": "2025-11-10",
            "notes": "Expedite"
        })
        assert response.status_code == 201

        po = response.json()
        assert po["backlog_item_id"] == backlog_item_id
        assert po["supplier_name"] == "FilterMax Inc"
        assert po["quantity"] == 350
        assert abs(po["unit_cost"] - 12.75) < 0.01
        assert po["expected_delivery_date"] == "2025-11-10"
        assert po["notes"] == "Expedite"
        assert po["status"] == "Pending"
        assert po["id"]

    def test_created_purchase_order_has_created_date(self, client, reset_purchase_orders):
        """Test that a new purchase order is stamped with a YYYY-MM-DD date."""
        response = client.post("/api/purchase-orders", json={
            "backlog_item_id": valid_backlog_item_id(client),
            "supplier_name": "Valve Systems Corp",
            "quantity": 80,
            "unit_cost": 45.0,
            "expected_delivery_date": "2025-11-12"
        })

        created_date = response.json()["created_date"]
        parts = created_date.split("-")
        assert len(parts) == 3, f"Unexpected date format: {created_date}"
        assert all(part.isdigit() for part in parts)

    def test_create_purchase_order_allows_omitted_notes(self, client, reset_purchase_orders):
        """Test that notes are optional."""
        response = client.post("/api/purchase-orders", json={
            "backlog_item_id": valid_backlog_item_id(client),
            "supplier_name": "MotorTech Solutions",
            "quantity": 10,
            "unit_cost": 890.0,
            "expected_delivery_date": "2025-11-15"
        })
        assert response.status_code == 201
        assert response.json()["notes"] is None

    def test_created_purchase_order_appears_in_list(self, client, reset_purchase_orders):
        """Test that a created purchase order is returned by the list endpoint."""
        created = client.post("/api/purchase-orders", json={
            "backlog_item_id": valid_backlog_item_id(client),
            "supplier_name": "Widget World Inc",
            "quantity": 175,
            "unit_cost": 16.65,
            "expected_delivery_date": "2025-11-20"
        }).json()

        data = client.get("/api/purchase-orders").json()
        assert any(po["id"] == created["id"] for po in data)

    def test_filter_purchase_orders_by_backlog_item(self, client, reset_purchase_orders):
        """Test scoping purchase orders to a single backlog item."""
        backlog_item_id = valid_backlog_item_id(client)

        client.post("/api/purchase-orders", json={
            "backlog_item_id": backlog_item_id,
            "supplier_name": "Industrial Supply Co",
            "quantity": 50,
            "unit_cost": 20.0,
            "expected_delivery_date": "2025-11-18"
        })

        response = client.get(
            f"/api/purchase-orders?backlog_item_id={backlog_item_id}"
        )
        assert response.status_code == 200

        data = response.json()
        assert len(data) == 1
        for po in data:
            assert po["backlog_item_id"] == backlog_item_id

    def test_filter_purchase_orders_by_unknown_backlog_item(self, client):
        """Test that filtering on an unused backlog item returns nothing."""
        response = client.get("/api/purchase-orders?backlog_item_id=nonexistent-999")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_purchase_order_for_nonexistent_backlog_item(self, client, reset_purchase_orders):
        """Test raising a purchase order against a backlog item that doesn't exist."""
        response = client.post("/api/purchase-orders", json={
            "backlog_item_id": "nonexistent-999",
            "supplier_name": "FilterMax Inc",
            "quantity": 10,
            "unit_cost": 5.0,
            "expected_delivery_date": "2025-11-10"
        })
        assert response.status_code == 404

        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()

    def test_create_duplicate_purchase_order_rejected(self, client, reset_purchase_orders):
        """Test that a backlog item cannot carry two purchase orders."""
        backlog_item_id = valid_backlog_item_id(client)
        payload = {
            "backlog_item_id": backlog_item_id,
            "supplier_name": "FilterMax Inc",
            "quantity": 350,
            "unit_cost": 12.75,
            "expected_delivery_date": "2025-11-10"
        }

        assert client.post("/api/purchase-orders", json=payload).status_code == 201

        response = client.post("/api/purchase-orders", json=payload)
        assert response.status_code == 409

        data = response.json()
        assert "detail" in data
        assert "already exists" in data["detail"].lower()

    def test_create_purchase_order_rejects_zero_quantity(self, client, reset_purchase_orders):
        """Test that quantity must be greater than zero."""
        response = client.post("/api/purchase-orders", json={
            "backlog_item_id": valid_backlog_item_id(client),
            "supplier_name": "FilterMax Inc",
            "quantity": 0,
            "unit_cost": 12.75,
            "expected_delivery_date": "2025-11-10"
        })
        assert response.status_code == 422

    def test_create_purchase_order_requires_supplier(self, client, reset_purchase_orders):
        """Test that supplier_name is required."""
        response = client.post("/api/purchase-orders", json={
            "backlog_item_id": valid_backlog_item_id(client),
            "quantity": 10,
            "unit_cost": 12.75,
            "expected_delivery_date": "2025-11-10"
        })
        assert response.status_code == 422

    def test_backlog_flag_set_after_purchase_order_created(self, client, reset_purchase_orders):
        """Test that the backlog item reports has_purchase_order once one exists."""
        backlog_item_id = valid_backlog_item_id(client)

        client.post("/api/purchase-orders", json={
            "backlog_item_id": backlog_item_id,
            "supplier_name": "Gasket Solutions Ltd",
            "quantity": 25,
            "unit_cost": 30.0,
            "expected_delivery_date": "2025-11-22"
        })

        backlog = client.get("/api/backlog").json()
        item = next(b for b in backlog if b["id"] == backlog_item_id)
        assert item["has_purchase_order"] is True
