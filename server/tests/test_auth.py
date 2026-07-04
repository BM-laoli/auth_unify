"""Tests for auth endpoints: user login, token verify, health check."""

import time
import pytest
import jwt
from app.config import SECRET_KEY


class TestUserLogin:
    """POST /api/auth/login"""

    def test_login_success(self, client, seeded_user):
        resp = client.post("/api/auth/login", json={"username": "testuser", "password": "user123"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["role"] == "user"
        assert "token" in data
        assert data["user"]["username"] == "testuser"
        assert data["user"]["email"] == "test@example.com"

    def test_login_wrong_password(self, client, seeded_user):
        resp = client.post("/api/auth/login", json={"username": "testuser", "password": "wrong"})
        assert resp.status_code == 401
        assert resp.json()["detail"]["error"]["code"] == "INVALID_CREDENTIALS"

    def test_login_inactive_user(self, client, seeded_user, admin_token):
        """Disabled users cannot log in."""
        # Disable the user first
        client.put(
            f"/api/users/{seeded_user.id}",
            json={"is_active": False},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        resp = client.post("/api/auth/login", json={"username": "testuser", "password": "user123"})
        assert resp.status_code == 401

    def test_login_nonexistent_user(self, client):
        resp = client.post("/api/auth/login", json={"username": "nobody", "password": "x"})
        assert resp.status_code == 401

    def test_login_returns_user_info(self, client, seeded_user):
        resp = client.post("/api/auth/login", json={"username": "testuser", "password": "user123"})
        user = resp.json()["user"]
        assert user["id"] == seeded_user.id
        assert user["username"] == "testuser"
        assert user["email"] == "test@example.com"


class TestVerifyToken:
    """GET /api/auth/verify"""

    def test_verify_valid_token(self, client, user_token, seeded_user):
        resp = client.get(
            "/api/auth/verify",
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["valid"] is True
        assert data["role"] == "user"
        assert data["username"] == "testuser"
        assert data["reason"] is None

    def test_verify_invalid_token(self, client):
        resp = client.get(
            "/api/auth/verify",
            headers={"Authorization": "Bearer invalid.token.here"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["valid"] is False
        assert data["reason"] == "invalid_token"

    def test_verify_missing_header(self, client):
        resp = client.get("/api/auth/verify")
        assert resp.status_code == 200
        assert resp.json()["valid"] is False
        assert resp.json()["reason"] == "missing_token"

    def test_verify_malformed_header(self, client):
        resp = client.get("/api/auth/verify", headers={"Authorization": "NoBearer token"})
        assert resp.status_code == 200
        assert resp.json()["valid"] is False

    def test_verify_expired_token(self, client, seeded_user):
        """Verify that an expired token returns valid=False."""
        from app.services.auth import create_token
        import datetime

        # Create a token that's already expired
        now = datetime.datetime.now(datetime.timezone.utc)
        payload = {
            "sub": str(seeded_user.id),
            "username": seeded_user.username,
            "role": "user",
            "iat": now - datetime.timedelta(hours=10),
            "exp": now - datetime.timedelta(hours=2),
        }
        expired_token = jwt.encode(payload, SECRET_KEY, algorithm="HS256")

        resp = client.get(
            "/api/auth/verify",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["valid"] is False
        assert resp.json()["reason"] == "expired"

    def test_verify_inactive_user(self, client, user_token, seeded_user, admin_token):
        """After disabling a user, their token should verify as invalid."""
        # First, token should be valid
        resp1 = client.get(
            "/api/auth/verify",
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert resp1.json()["valid"] is True

        # Disable the user
        client.put(
            f"/api/users/{seeded_user.id}",
            json={"is_active": False},
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        # Same token should now be invalid
        resp2 = client.get(
            "/api/auth/verify",
            headers={"Authorization": f"Bearer {user_token}"},
        )
        assert resp2.json()["valid"] is False
        assert resp2.json()["reason"] == "user_inactive"

    def test_verify_deleted_user(self, client, admin_token, db):
        """After deleting a user, their token should verify as user_not_found."""
        from app.services import user as user_service
        u = user_service.create_user(db, "tempuser", "pass123")

        token_resp = client.post("/api/auth/login", json={"username": "tempuser", "password": "pass123"})
        token = token_resp.json()["token"]

        # Verify token is valid
        resp = client.get("/api/auth/verify", headers={"Authorization": f"Bearer {token}"})
        assert resp.json()["valid"] is True

        # Delete user
        client.delete(f"/api/users/{u.id}", headers={"Authorization": f"Bearer {admin_token}"})

        # Token should now be invalid
        resp = client.get("/api/auth/verify", headers={"Authorization": f"Bearer {token}"})
        assert resp.json()["valid"] is False
        assert resp.json()["reason"] == "user_not_found"

    def test_verify_admin_token(self, client, admin_token):
        """Admin tokens are NOT valid via /api/auth/verify —
        verify only checks the users table, admins are in a separate table.
        Admin tokens work on admin endpoints (JWT middleware), not the verify endpoint."""
        resp = client.get(
            "/api/auth/verify",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["valid"] is False
        assert resp.json()["reason"] == "user_not_found"


class TestHealthCheck:
    """GET /api/auth/health"""

    def test_health(self, client):
        resp = client.get("/api/auth/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"
        assert resp.json()["db"] == "connected"


class TestRoleIsolation:
    """Ensure admin token cannot be used for user login and vice versa."""

    def test_admin_token_not_from_user_login(self, client, seeded_admin):
        """Admin credentials should NOT work on /api/auth/login."""
        resp = client.post("/api/auth/login", json={"username": "joney", "password": "admin123"})
        assert resp.status_code == 401

    def test_user_token_not_for_admin_endpoints(self, client, user_token):
        """User token should not access admin endpoints."""
        resp = client.get("/api/users", headers={"Authorization": f"Bearer {user_token}"})
        assert resp.status_code == 403
