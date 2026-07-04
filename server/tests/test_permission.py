"""Tests for permission CRUD endpoints (admin-only)."""

import pytest


class TestCreatePermission:
    """POST /api/permissions"""

    def test_create_success(self, client, admin_token, seeded_user):
        resp = client.post(
            "/api/permissions",
            json={"user_id": seeded_user.id, "system_key": "erp", "access_level": "admin"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["user_id"] == seeded_user.id
        assert data["system_key"] == "erp"
        assert data["access_level"] == "admin"

    def test_create_default_access_level(self, client, admin_token, seeded_user):
        resp = client.post(
            "/api/permissions",
            json={"user_id": seeded_user.id, "system_key": "crm"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 201
        assert resp.json()["access_level"] == "read"

    def test_create_duplicate_same_system(self, client, admin_token, seeded_user):
        client.post(
            "/api/permissions",
            json={"user_id": seeded_user.id, "system_key": "erp"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        resp = client.post(
            "/api/permissions",
            json={"user_id": seeded_user.id, "system_key": "erp", "access_level": "read"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 400
        assert "已有权限记录" in resp.json()["detail"]["error"]["message"]

    def test_create_user_not_found(self, client, admin_token):
        resp = client.post(
            "/api/permissions",
            json={"user_id": 9999, "system_key": "erp"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 404

    def test_create_no_token(self, client):
        resp = client.post("/api/permissions", json={"user_id": 1, "system_key": "erp"})
        assert resp.status_code == 403


class TestListPermissions:
    """GET /api/permissions"""

    def test_list_empty(self, client, admin_token):
        resp = client.get("/api/permissions", headers={"Authorization": f"Bearer {admin_token}"})
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_all(self, client, admin_token, seeded_user, db):
        from app.services import permission as perm_service
        perm_service.create_permission(db, seeded_user.id, "erp", "admin")
        perm_service.create_permission(db, seeded_user.id, "crm", "read")

        resp = client.get("/api/permissions", headers={"Authorization": f"Bearer {admin_token}"})
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    def test_filter_by_user(self, client, admin_token, seeded_user, db):
        from app.services import user as user_service
        from app.services import permission as perm_service
        user2 = user_service.create_user(db, "user2", "pass123")
        perm_service.create_permission(db, seeded_user.id, "erp", "admin")
        perm_service.create_permission(db, user2.id, "crm", "read")

        resp = client.get(
            f"/api/permissions?user_id={seeded_user.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["system_key"] == "erp"


class TestUpdatePermission:
    """PUT /api/permissions/{id}"""

    def test_update_access_level(self, client, admin_token, seeded_user, db):
        from app.services import permission as perm_service
        perm = perm_service.create_permission(db, seeded_user.id, "erp", "read")

        resp = client.put(
            f"/api/permissions/{perm.id}",
            json={"access_level": "admin"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["access_level"] == "admin"

    def test_update_not_found(self, client, admin_token):
        resp = client.put(
            "/api/permissions/9999",
            json={"access_level": "admin"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 404


class TestDeletePermission:
    """DELETE /api/permissions/{id}"""

    def test_delete_success(self, client, admin_token, seeded_user, db):
        from app.services import permission as perm_service
        perm = perm_service.create_permission(db, seeded_user.id, "erp")

        resp = client.delete(
            f"/api/permissions/{perm.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 204

        # Verify deleted
        resp2 = client.get("/api/permissions", headers={"Authorization": f"Bearer {admin_token}"})
        assert resp2.json() == []

    def test_delete_not_found(self, client, admin_token):
        resp = client.delete(
            "/api/permissions/9999",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 404
