"""Tests for user CRUD endpoints (admin-only)."""

import pytest


class TestCreateUser:
    """POST /api/users"""

    def test_create_success(self, client, admin_token):
        resp = client.post(
            "/api/users",
            json={"username": "newuser", "password": "pass123", "email": "a@b.com"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["username"] == "newuser"
        assert data["email"] == "a@b.com"
        assert data["is_active"] is True
        assert "id" in data
        # password must not be in response
        assert "password" not in data
        assert "password_hash" not in data

    def test_create_without_email(self, client, admin_token):
        resp = client.post(
            "/api/users",
            json={"username": "noemail", "password": "pass123"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 201
        assert resp.json()["email"] is None

    def test_create_duplicate_username(self, client, admin_token, seeded_user):
        resp = client.post(
            "/api/users",
            json={"username": "testuser", "password": "pass123"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 400
        assert resp.json()["detail"]["error"]["code"] == "VALIDATION_ERROR"

    def test_create_password_too_short(self, client, admin_token):
        resp = client.post(
            "/api/users",
            json={"username": "user", "password": "12345"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 422

    def test_create_no_token(self, client):
        resp = client.post("/api/users", json={"username": "x", "password": "pass123"})
        assert resp.status_code == 403

    def test_create_user_token_not_allowed(self, client, user_token):
        """User token cannot create users (only admin can)."""
        resp = client.post(
            "/api/users",
            json={"username": "x", "password": "pass123"},
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert resp.status_code == 403


class TestListUsers:
    """GET /api/users"""

    def test_list_empty(self, client, admin_token):
        resp = client.get("/api/users", headers={"Authorization": f"Bearer {admin_token}"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []
        assert data["total"] == 0
        assert data["page"] == 1

    def test_list_with_users(self, client, admin_token, seeded_user):
        resp = client.get("/api/users", headers={"Authorization": f"Bearer {admin_token}"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert len(data["items"]) == 1
        assert data["items"][0]["username"] == "testuser"

    def test_list_pagination(self, client, admin_token, db):
        """Create 5 users and test pagination."""
        from app.services import user as user_service
        for i in range(5):
            user_service.create_user(db, f"user{i}", "pass123")

        resp = client.get(
            "/api/users?page=1&page_size=2",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 5
        assert len(data["items"]) == 2
        assert data["page"] == 1
        assert data["page_size"] == 2

        resp2 = client.get(
            "/api/users?page=3&page_size=2",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert len(resp2.json()["items"]) == 1


class TestGetUser:
    """GET /api/users/{id}"""

    def test_get_existing(self, client, admin_token, seeded_user):
        resp = client.get(
            f"/api/users/{seeded_user.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["username"] == "testuser"

    def test_get_not_found(self, client, admin_token):
        resp = client.get("/api/users/9999", headers={"Authorization": f"Bearer {admin_token}"})
        assert resp.status_code == 404
        assert resp.json()["detail"]["error"]["code"] == "USER_NOT_FOUND"


class TestUpdateUser:
    """PUT /api/users/{id}"""

    def test_update_email(self, client, admin_token, seeded_user):
        resp = client.put(
            f"/api/users/{seeded_user.id}",
            json={"email": "new@test.com"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["email"] == "new@test.com"

    def test_disable_user(self, client, admin_token, seeded_user):
        resp = client.put(
            f"/api/users/{seeded_user.id}",
            json={"is_active": False},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["is_active"] is False

    def test_update_not_found(self, client, admin_token):
        resp = client.put(
            "/api/users/9999",
            json={"email": "x@y.com"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 404

    def test_update_duplicate_username(self, client, admin_token, seeded_user, db):
        """Cannot change username to one that already exists."""
        from app.services import user as user_service
        user_service.create_user(db, "other", "pass123")

        resp = client.put(
            f"/api/users/{seeded_user.id}",
            json={"username": "other"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 400


class TestDeleteUser:
    """DELETE /api/users/{id}"""

    def test_delete_success(self, client, admin_token, seeded_user):
        resp = client.delete(
            f"/api/users/{seeded_user.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 204

        # Verify deleted
        resp2 = client.get(
            f"/api/users/{seeded_user.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp2.status_code == 404

    def test_delete_not_found(self, client, admin_token):
        resp = client.delete("/api/users/9999", headers={"Authorization": f"Bearer {admin_token}"})
        assert resp.status_code == 404


class TestChangeUserPassword:
    """PUT /api/users/{id}/password"""

    def test_change_password_success(self, client, admin_token, seeded_user):
        resp = client.put(
            f"/api/users/{seeded_user.id}/password",
            json={"password": "newpass123"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200

        # Old password should fail
        resp2 = client.post("/api/auth/login", json={"username": "testuser", "password": "user123"})
        assert resp2.status_code == 401

        # New password should work
        resp3 = client.post("/api/auth/login", json={"username": "testuser", "password": "newpass123"})
        assert resp3.status_code == 200

    def test_change_password_too_short(self, client, admin_token, seeded_user):
        resp = client.put(
            f"/api/users/{seeded_user.id}/password",
            json={"password": "12345"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 422

    def test_change_password_user_not_found(self, client, admin_token):
        resp = client.put(
            "/api/users/9999/password",
            json={"password": "newpass123"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 404
