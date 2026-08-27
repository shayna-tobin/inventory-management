"""
Tests for task API endpoints.
"""
import pytest


class TestTasksEndpoints:
    """Test suite for task-related endpoints."""

    def test_get_all_tasks(self, client):
        """Test getting all tasks."""
        response = client.get("/api/tasks")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

        first_task = data[0]
        assert "id" in first_task
        assert "title" in first_task
        assert "priority" in first_task
        assert "dueDate" in first_task
        assert "status" in first_task

    def test_task_field_types(self, client):
        """Test that task fields are proper string types."""
        response = client.get("/api/tasks")
        data = response.json()

        for task in data:
            assert isinstance(task["id"], str)
            assert isinstance(task["title"], str)
            assert isinstance(task["priority"], str)
            assert isinstance(task["dueDate"], str)
            assert isinstance(task["status"], str)
            assert task["title"]

    def test_task_status_values(self, client):
        """Test that tasks have valid status values."""
        response = client.get("/api/tasks")
        data = response.json()

        valid_statuses = ["pending", "completed"]

        for task in data:
            assert task["status"].lower() in valid_statuses

    def test_task_priority_values(self, client):
        """Test that tasks have valid priority values."""
        response = client.get("/api/tasks")
        data = response.json()

        valid_priorities = ["high", "medium", "low"]

        for task in data:
            assert task["priority"].lower() in valid_priorities

    def test_task_due_date_format(self, client):
        """Test that task due dates are in YYYY-MM-DD format."""
        response = client.get("/api/tasks")
        data = response.json()

        for task in data:
            parts = task["dueDate"].split("-")
            assert len(parts) == 3, f"Unexpected date format: {task['dueDate']}"
            assert all(part.isdigit() for part in parts)

    def test_task_ids_are_unique(self, client):
        """Test that no two tasks share an id."""
        response = client.get("/api/tasks")
        data = response.json()

        ids = [task["id"] for task in data]
        assert len(ids) == len(set(ids))

    def test_create_task(self, client, reset_tasks):
        """Test creating a task."""
        response = client.post("/api/tasks", json={
            "title": "Audit Tokyo safety stock",
            "priority": "high",
            "dueDate": "2025-11-03"
        })
        assert response.status_code == 201

        task = response.json()
        assert task["title"] == "Audit Tokyo safety stock"
        assert task["priority"] == "high"
        assert task["dueDate"] == "2025-11-03"
        assert task["status"] == "pending"
        assert task["id"]

    def test_create_task_appears_in_list(self, client, reset_tasks):
        """Test that a created task is returned by the list endpoint."""
        before = len(client.get("/api/tasks").json())

        created = client.post("/api/tasks", json={
            "title": "Recount Warehouse B",
            "priority": "low",
            "dueDate": "2025-11-10"
        }).json()

        data = client.get("/api/tasks").json()
        assert len(data) == before + 1
        assert any(task["id"] == created["id"] for task in data)

    def test_create_task_applies_defaults(self, client, reset_tasks):
        """Test that priority and status fall back to defaults."""
        response = client.post("/api/tasks", json={
            "title": "Draft Q1 reorder plan",
            "dueDate": "2025-12-01"
        })
        assert response.status_code == 201

        task = response.json()
        assert task["priority"] == "medium"
        assert task["status"] == "pending"

    def test_create_task_requires_title(self, client, reset_tasks):
        """Test that creating a task without a title is rejected."""
        response = client.post("/api/tasks", json={"dueDate": "2025-11-03"})
        assert response.status_code == 422

    def test_create_task_assigns_unique_ids(self, client, reset_tasks):
        """Test that sequential creates never reuse an id."""
        first = client.post("/api/tasks", json={
            "title": "First", "dueDate": "2025-11-03"
        }).json()
        second = client.post("/api/tasks", json={
            "title": "Second", "dueDate": "2025-11-04"
        }).json()

        assert first["id"] != second["id"]

    def test_create_task_never_collides_with_a_live_id(self, client, reset_tasks):
        """Test that a create after a delete cannot reuse an id still in use."""
        keep = client.post("/api/tasks", json={
            "title": "Keep me", "dueDate": "2025-11-03"
        }).json()
        remove = client.post("/api/tasks", json={
            "title": "Remove me", "dueDate": "2025-11-04"
        }).json()

        # Delete the older of the two, leaving a gap below the highest id.
        client.delete(f"/api/tasks/{keep['id']}")

        created = client.post("/api/tasks", json={
            "title": "Replacement", "dueDate": "2025-11-05"
        }).json()

        assert created["id"] != remove["id"]

        data = client.get("/api/tasks").json()
        ids = [task["id"] for task in data]
        assert len(ids) == len(set(ids))

    def test_toggle_task(self, client, reset_tasks):
        """Test toggling a task between pending and completed."""
        created = client.post("/api/tasks", json={
            "title": "Verify cycle counts", "dueDate": "2025-11-03"
        }).json()
        assert created["status"] == "pending"

        response = client.patch(f"/api/tasks/{created['id']}")
        assert response.status_code == 200
        assert response.json()["status"] == "completed"

        response = client.patch(f"/api/tasks/{created['id']}")
        assert response.status_code == 200
        assert response.json()["status"] == "pending"

    def test_toggle_task_persists(self, client, reset_tasks):
        """Test that a toggled status is reflected in the list endpoint."""
        created = client.post("/api/tasks", json={
            "title": "Confirm supplier lead times", "dueDate": "2025-11-03"
        }).json()

        client.patch(f"/api/tasks/{created['id']}")

        data = client.get("/api/tasks").json()
        stored = next(task for task in data if task["id"] == created["id"])
        assert stored["status"] == "completed"

    def test_toggle_nonexistent_task(self, client):
        """Test toggling a task that doesn't exist."""
        response = client.patch("/api/tasks/nonexistent-task-999")
        assert response.status_code == 404

        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()

    def test_delete_task(self, client, reset_tasks):
        """Test deleting a task."""
        created = client.post("/api/tasks", json={
            "title": "Obsolete task", "dueDate": "2025-11-03"
        }).json()

        response = client.delete(f"/api/tasks/{created['id']}")
        assert response.status_code == 200
        assert response.json()["deleted"] is True

        data = client.get("/api/tasks").json()
        assert all(task["id"] != created["id"] for task in data)

    def test_delete_nonexistent_task(self, client):
        """Test deleting a task that doesn't exist."""
        response = client.delete("/api/tasks/nonexistent-task-999")
        assert response.status_code == 404

        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()

    def test_delete_task_leaves_others_intact(self, client, reset_tasks):
        """Test that deleting one task does not remove the rest."""
        keep = client.post("/api/tasks", json={
            "title": "Keep me", "dueDate": "2025-11-03"
        }).json()
        remove = client.post("/api/tasks", json={
            "title": "Remove me", "dueDate": "2025-11-04"
        }).json()

        client.delete(f"/api/tasks/{remove['id']}")

        data = client.get("/api/tasks").json()
        assert any(task["id"] == keep["id"] for task in data)
        assert all(task["id"] != remove["id"] for task in data)
