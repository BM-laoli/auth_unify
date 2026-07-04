"""Tests for admin endpoints: login, profile, password change, must_change_password."""

import pytest


class TestAdminLogin:
    """POST /api/admin/login"""

    def test_login_success(self, client, seeded_admin):
        resp = client.post("/api/admin/login", json={"username": "joney", "password": "admin123"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["role"] == "admin"
        assert data["username"] == "joney"
        assert "token" in data
        assert data["must_change_password"] is False

    def test_login_must_change_password(self, client, seeded_admin_must_change):
        resp = client.post("/api/admin/login", json={"username": "joney", "password": "admin123"})
        assert resp.status_code == 200
        assert resp.json()["must_change_password"] is True

    def test_login_wrong_password(self, client, seeded_admin):
        resp = client.post("/api/admin/login", json={"username": "joney", "password": "wrong"})
        assert resp.status_code == 401
        assert resp.json()["detail"]["error"]["code"] == "INVALID_CREDENTIALS"

    def test_login_wrong_username(self, client, seeded_admin):
        resp = client.post("/api/admin/login", json={"username": "nobody", "password": "admin123"})
        assert resp.status_code == 401
        assert resp.json()["detail"]["error"]["code"] == "INVALID_CREDENTIALS"

    def test_login_empty_body(self, client):
        resp = client.post("/api/admin/login", json={})
        assert resp.status_code == 422  # validation error from pydantic


class TestAdminProfile:
    """GET /api/admin/profile"""

    def test_get_profile(self, client, admin_token, seeded_admin):
        resp = client.get("/api/admin/profile", headers={"Authorization": f"Bearer {admin_token}"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == seeded_admin.id
        assert data["username"] == "joney"
        assert "created_at" in data

    def test_get_profile_no_token(self, client):
        resp = client.get("/api/admin/profile")
        assert resp.status_code == 403  # HTTPBearer returns 403 when no header

    def test_get_profile_invalid_token(self, client):
        resp = client.get("/api/admin/profile", headers={"Authorization": "Bearer invalid"})
        assert resp.status_code == 401

    def test_get_profile_with_must_change(self, client, seeded_admin_must_change):
        """Profile should be accessible even if must_change_password is True."""
        resp = client.post("/api/admin/login", json={"username": "joney", "password": "admin123"})
        token = resp.json()["token"]
        resp2 = client.get("/api/admin/profile", headers={"Authorization": f"Bearer {token}"})
        assert resp2.status_code == 200


class TestAdminUpdate:
    """PUT /api/admin/profile"""

    def test_change_password(self, client, admin_token, seeded_admin):
        resp = client.put(
            "/api/admin/profile",
            json={"password": "newpassword"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["must_change_password"] is False

        # Verify old password no longer works
        resp2 = client.post("/api/admin/login", json={"username": "joney", "password": "admin123"})
        assert resp2.status_code == 401

        # Verify new password works
        resp3 = client.post("/api/admin/login", json={"username": "joney", "password": "newpassword"})
        assert resp3.status_code == 200
        assert resp3.json()["must_change_password"] is False

    def test_change_username(self, client, admin_token):
        resp = client.put(
            "/api/admin/profile",
            json={"username": "newadmin"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["username"] == "newadmin"

    def test_change_password_too_short(self, client, admin_token):
        resp = client.put(
            "/api/admin/profile",
            json={"password": "12345"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 422

    def test_must_change_becomes_false_after_password_change(
        self, client, seeded_admin_must_change
    ):
        """After changing password, must_change_password must be False."""
        resp = client.post("/api/admin/login", json={"username": "joney", "password": "admin123"})
        token = resp.json()["token"]
        assert resp.json()["must_change_password"] is True

        resp2 = client.put(
            "/api/admin/profile",
            json={"password": "newpassword"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp2.status_code == 200
        assert resp2.json()["must_change_password"] is False


class TestMustChangePasswordBlock:
    """Verify CRUD endpoints are blocked when must_change_password is True."""

    def test_block_user_list(self, client, seeded_admin_must_change):
        resp = client.post("/api/admin/login", json={"username": "joney", "password": "admin123"})
        token = resp.json()["token"]
        resp2 = client.get("/api/users", headers={"Authorization": f"Bearer {token}"})
        assert resp2.status_code == 403
        assert resp2.json()["detail"]["error"]["code"] == "MUST_CHANGE_PASSWORD"

    def test_block_create_user(self, client, seeded_admin_must_change):
        resp = client.post("/api/admin/login", json={"username": "joney", "password": "admin123"})
        token = resp.json()["token"]
        resp2 = client.post(
            "/api/users",
            json={"username": "newuser", "password": "pass123"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp2.status_code == 403

    def test_block_permissions(self, client, seeded_admin_must_change):
        resp = client.post("/api/admin/login", json={"username": "joney", "password": "admin123"})
        token = resp.json()["token"]
        resp2 = client.get("/api/permissions", headers={"Authorization": f"Bearer {token}"})
        assert resp2.status_code == 403

    def test_can_still_change_password_when_must_change(self, client, seeded_admin_must_change):
        """Password change endpoint must be accessible even when blocked from CRUD."""
        resp = client.post("/api/admin/login", json={"username": "joney", "password": "admin123"})
        token = resp.json()["token"]
        resp2 = client.put(
            "/api/admin/profile",
            json={"password": "newpass123"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp2.status_code == 200

    def test_after_password_change_crud_works(self, client, seeded_admin_must_change):
        """After changing password, CRUD endpoints should be accessible."""
        resp = client.post("/api/admin/login", json={"username": "joney", "password": "admin123"})
        token = resp.json()["token"]

        # Change password first
        resp2 = client.put(
            "/api/admin/profile",
            json={"password": "newpass123"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp2.status_code == 200

        # Login again with new password
        resp3 = client.post("/api/admin/login", json={"username": "joney", "password": "newpass123"})
        new_token = resp3.json()["token"]
        assert resp3.json()["must_change_password"] is False

        # CRUD should work now
        resp4 = client.get("/api/users", headers={"Authorization": f"Bearer {new_token}"})
        assert resp4.status_code == 200
