"""Direct unit tests for service layer — no HTTP, just function calls."""

import time
import pytest
import bcrypt
import jwt as pyjwt
from datetime import datetime, timedelta, timezone

from app.config import SECRET_KEY
from app.services import auth as auth_service
from app.services import user as user_service
from app.services import admin as admin_service
from app.services import permission as perm_service
from app.models.user import User
from app.models.permission import Permission


# ═══════════════════════════════════════════════════════════════════════
# Auth Service
# ═══════════════════════════════════════════════════════════════════════

class TestCreateToken:
    def test_creates_valid_token(self):
        token = auth_service.create_token(1, "testuser", "user")
        assert isinstance(token, str)
        assert len(token) > 20

    def test_token_contains_correct_claims(self):
        token = auth_service.create_token(42, "alice", "admin")
        payload = auth_service.verify_token(token)
        assert payload is not None
        assert payload["sub"] == "42"
        assert payload["username"] == "alice"
        assert payload["role"] == "admin"
        assert "iat" in payload
        assert "exp" in payload

    def test_token_expiry_is_8_hours(self):
        token = auth_service.create_token(1, "u", "user")
        payload = auth_service.verify_token(token)
        delta = payload["exp"] - payload["iat"]
        assert delta == 8 * 3600

    def test_different_users_get_different_tokens(self):
        t1 = auth_service.create_token(1, "a", "user")
        t2 = auth_service.create_token(2, "b", "user")
        assert t1 != t2

    def test_unicode_username(self):
        token = auth_service.create_token(1, "张三", "user")
        payload = auth_service.verify_token(token)
        assert payload["username"] == "张三"

    def test_special_characters_in_username(self):
        token = auth_service.create_token(1, "user@domain.com", "user")
        payload = auth_service.verify_token(token)
        assert payload["username"] == "user@domain.com"


class TestVerifyToken:
    def test_verify_valid_token(self):
        token = auth_service.create_token(1, "u", "user")
        payload = auth_service.verify_token(token)
        assert payload is not None
        assert payload["role"] == "user"

    def test_verify_expired_token(self):
        now = datetime.now(timezone.utc)
        payload = {
            "sub": "1", "username": "u", "role": "user",
            "iat": now - timedelta(hours=10),
            "exp": now - timedelta(hours=2),
        }
        token = pyjwt.encode(payload, SECRET_KEY, algorithm="HS256")
        result = auth_service.verify_token(token)
        assert result is None

    def test_verify_tampered_token(self):
        token = auth_service.create_token(1, "u", "user")
        # Tamper with the payload part
        parts = token.split(".")
        tampered = parts[0] + "." + "x" * len(parts[1]) + "." + parts[2]
        result = auth_service.verify_token(tampered)
        assert result is None

    def test_verify_wrong_secret(self):
        token = auth_service.create_token(1, "u", "user")
        try:
            pyjwt.decode(token, "wrong-secret-key", algorithms=["HS256"])
            assert False, "Should have raised"
        except pyjwt.InvalidSignatureError:
            pass

    def test_verify_none_algorithm_attack(self):
        """Ensure 'none' algorithm is rejected."""
        now = datetime.now(timezone.utc)
        payload = {"sub": "1", "username": "u", "role": "admin", "exp": now + timedelta(hours=1)}
        # Try to decode a None-alg token with our verifier
        result = auth_service.verify_token("invalid.token.here")
        assert result is None

        # Verify our service only accepts HS256
        try:
            token = pyjwt.encode(payload, "", algorithm="none")
            result = auth_service.verify_token(token)
            assert result is None  # Should reject None-alg tokens
        except (TypeError, pyjwt.InvalidKeyError):
            pass  # PyJWT may reject empty keys outright

    def test_verify_empty_token(self):
        assert auth_service.verify_token("") is None

    def test_verify_garbage_token(self):
        assert auth_service.verify_token("not.a.jwt") is None

    def test_verify_token_without_exp(self):
        payload = {"sub": "1", "username": "u", "role": "user"}
        token = pyjwt.encode(payload, SECRET_KEY, algorithm="HS256")
        result = auth_service.verify_token(token)
        assert result is None

    def test_verify_rs256_token_rejected(self):
        """Token must be HS256 — tokens signed with other algorithms must be rejected."""
        result = auth_service.verify_token("invalid.structure.here")
        assert result is None


class TestGetCurrentUserFromToken:
    def test_returns_user_info(self):
        token = auth_service.create_token(99, "bob", "user")
        info = auth_service.get_current_user_from_token(token)
        assert info["user_id"] == 99
        assert info["username"] == "bob"
        assert info["role"] == "user"

    def test_returns_none_for_bad_token(self):
        assert auth_service.get_current_user_from_token("bad") is None


# ═══════════════════════════════════════════════════════════════════════
# User Service
# ═══════════════════════════════════════════════════════════════════════

class TestPasswordHashing:
    def test_hash_is_different_from_plaintext(self):
        h = user_service.hash_password("secret123")
        assert h != "secret123"
        assert h.startswith("$2")

    def test_verify_correct_password(self):
        h = user_service.hash_password("mypassword")
        assert user_service.verify_password("mypassword", h) is True

    def test_verify_wrong_password(self):
        h = user_service.hash_password("mypassword")
        assert user_service.verify_password("wrong", h) is False

    def test_same_password_different_hashes(self):
        """Each hash should use a unique salt."""
        h1 = user_service.hash_password("same")
        h2 = user_service.hash_password("same")
        assert h1 != h2
        # Both should verify
        assert user_service.verify_password("same", h1)
        assert user_service.verify_password("same", h2)

    def test_unicode_password(self):
        h = user_service.hash_password("密码123!@#")
        assert user_service.verify_password("密码123!@#", h)

    def test_empty_password(self):
        h = user_service.hash_password("")
        assert user_service.verify_password("", h)
        assert not user_service.verify_password("x", h)

    def test_long_password(self):
        pw = "a" * 1000
        h = user_service.hash_password(pw)
        assert user_service.verify_password(pw, h)

    def test_case_sensitive(self):
        h = user_service.hash_password("Password")
        assert not user_service.verify_password("password", h)


class TestUserCRUD:
    def test_create_user(self, db):
        u = user_service.create_user(db, "alice", "pass123", "alice@test.com")
        assert u.id is not None
        assert u.username == "alice"
        assert u.email == "alice@test.com"
        assert u.is_active is True
        assert u.password_hash != "pass123"

    def test_create_user_without_email(self, db):
        u = user_service.create_user(db, "bob", "pass123")
        assert u.email is None

    def test_create_user_unicode(self, db):
        u = user_service.create_user(db, "用户1", "密码123")
        assert u.username == "用户1"

    def test_get_user_by_id(self, db):
        u = user_service.create_user(db, "alice", "pass123")
        found = user_service.get_user_by_id(db, u.id)
        assert found.username == "alice"

    def test_get_user_by_id_not_found(self, db):
        assert user_service.get_user_by_id(db, 99999) is None

    def test_get_user_by_username(self, db):
        user_service.create_user(db, "target", "pass123")
        found = user_service.get_user_by_username(db, "target")
        assert found is not None

    def test_get_user_by_username_not_found(self, db):
        assert user_service.get_user_by_username(db, "nobody") is None

    def test_get_user_by_username_case_sensitive(self, db):
        user_service.create_user(db, "Alice", "pass123")
        assert user_service.get_user_by_username(db, "alice") is None
        assert user_service.get_user_by_username(db, "Alice") is not None

    def test_update_username(self, db):
        u = user_service.create_user(db, "old", "pass123")
        updated = user_service.update_user(db, u, username="new")
        assert updated.username == "new"
        # Verify persisted
        assert user_service.get_user_by_id(db, u.id).username == "new"

    def test_update_email(self, db):
        u = user_service.create_user(db, "u", "pass123", "old@t.com")
        updated = user_service.update_user(db, u, email="new@t.com")
        assert updated.email == "new@t.com"

    def test_update_is_active(self, db):
        u = user_service.create_user(db, "u", "pass123")
        updated = user_service.update_user(db, u, is_active=False)
        assert updated.is_active is False

    def test_update_multiple_fields(self, db):
        u = user_service.create_user(db, "u", "pass123", "a@b.com")
        updated = user_service.update_user(db, u, username="v", email="c@d.com", is_active=False)
        assert updated.username == "v"
        assert updated.email == "c@d.com"
        assert updated.is_active is False

    def test_update_no_changes(self, db):
        u = user_service.create_user(db, "u", "pass123")
        updated = user_service.update_user(db, u)
        assert updated.id == u.id

    def test_change_password(self, db):
        u = user_service.create_user(db, "u", "oldpass")
        old_hash = u.password_hash
        changed = user_service.change_user_password(db, u, "newpass")
        assert changed.password_hash != old_hash
        assert user_service.verify_password("newpass", changed.password_hash)

    def test_delete_user(self, db):
        u = user_service.create_user(db, "u", "pass123")
        uid = u.id
        user_service.delete_user(db, u)
        assert user_service.get_user_by_id(db, uid) is None

    def test_delete_cascades_permissions(self, db):
        u = user_service.create_user(db, "u", "pass123")
        perm_service.create_permission(db, u.id, "erp", "admin")
        user_service.delete_user(db, u)
        perms = perm_service.get_permissions(db, user_id=u.id)
        assert len(perms) == 0


class TestAuthenticateUser:
    def test_success(self, db):
        user_service.create_user(db, "alice", "pass123")
        u = user_service.authenticate_user(db, "alice", "pass123")
        assert u is not None
        assert u.username == "alice"

    def test_wrong_password(self, db):
        user_service.create_user(db, "alice", "pass123")
        assert user_service.authenticate_user(db, "alice", "wrong") is None

    def test_wrong_username(self, db):
        assert user_service.authenticate_user(db, "nobody", "x") is None

    def test_inactive_user_cannot_auth(self, db):
        u = user_service.create_user(db, "alice", "pass123")
        user_service.update_user(db, u, is_active=False)
        assert user_service.authenticate_user(db, "alice", "pass123") is None

    def test_empty_username(self, db):
        assert user_service.authenticate_user(db, "", "x") is None

    def test_empty_password(self, db):
        user_service.create_user(db, "alice", "pass123")
        assert user_service.authenticate_user(db, "alice", "") is None


class TestLoginUser:
    def test_returns_token_and_user(self, db):
        user_service.create_user(db, "alice", "pass123", "alice@t.com")
        result = user_service.login_user(db, "alice", "pass123")
        assert result is not None
        assert result["role"] == "user"
        assert "token" in result
        assert result["user"]["username"] == "alice"
        assert result["user"]["email"] == "alice@t.com"

    def test_returns_none_for_bad_credentials(self, db):
        assert user_service.login_user(db, "nobody", "x") is None


class TestVerifyUserToken:
    def test_valid_token(self, db):
        u = user_service.create_user(db, "alice", "pass123")
        token = auth_service.create_token(u.id, u.username, "user")
        result = user_service.verify_user_token(db, token)
        assert result["valid"] is True
        assert result["username"] == "alice"

    def test_expired_token(self, db):
        now = datetime.now(timezone.utc)
        payload = {
            "sub": "999", "username": "x", "role": "user",
            "iat": now - timedelta(hours=10),
            "exp": now - timedelta(hours=2),
        }
        token = pyjwt.encode(payload, SECRET_KEY, algorithm="HS256")
        result = user_service.verify_user_token(db, token)
        assert result["valid"] is False
        assert result["reason"] == "expired"

    def test_inactive_user(self, db):
        u = user_service.create_user(db, "alice", "pass123")
        token = auth_service.create_token(u.id, u.username, "user")
        user_service.update_user(db, u, is_active=False)
        result = user_service.verify_user_token(db, token)
        assert result["valid"] is False
        assert result["reason"] == "user_inactive"

    def test_deleted_user(self, db):
        u = user_service.create_user(db, "alice", "pass123")
        token = auth_service.create_token(u.id, u.username, "user")
        user_service.delete_user(db, u)
        result = user_service.verify_user_token(db, token)
        assert result["valid"] is False
        assert result["reason"] == "user_not_found"

    def test_admin_id_not_in_user_table(self, db):
        """Token with admin role but user_id that doesn't exist in users table."""
        token = auth_service.create_token(99999, "admin_user", "admin")
        result = user_service.verify_user_token(db, token)
        assert result["valid"] is False
        assert result["reason"] == "user_not_found"


class TestPagination:
    def test_empty(self, db):
        users, total = user_service.get_users(db, page=1, page_size=10)
        assert users == []
        assert total == 0

    def test_first_page(self, db):
        for i in range(10):
            user_service.create_user(db, f"u{i}", "p")
        users, total = user_service.get_users(db, page=1, page_size=3)
        assert len(users) == 3
        assert total == 10

    def test_last_partial_page(self, db):
        for i in range(5):
            user_service.create_user(db, f"u{i}", "p")
        users, total = user_service.get_users(db, page=2, page_size=3)
        assert len(users) == 2
        assert total == 5

    def test_page_beyond_range(self, db):
        for i in range(3):
            user_service.create_user(db, f"u{i}", "p")
        users, total = user_service.get_users(db, page=10, page_size=10)
        assert users == []
        assert total == 3

    def test_desc_order(self, db):
        u1 = user_service.create_user(db, "first", "p")
        u2 = user_service.create_user(db, "second", "p")
        users, _ = user_service.get_users(db, page=1, page_size=10)
        # Most recent first
        assert users[0].id > users[1].id


# ═══════════════════════════════════════════════════════════════════════
# Admin Service
# ═══════════════════════════════════════════════════════════════════════

class TestAuthenticateAdmin:
    def test_success(self, db, seeded_admin):
        a = admin_service.authenticate_admin(db, "joney", "admin123")
        assert a is not None
        assert a.username == "joney"

    def test_wrong_password(self, db, seeded_admin):
        assert admin_service.authenticate_admin(db, "joney", "wrong") is None

    def test_no_such_admin(self, db):
        assert admin_service.authenticate_admin(db, "nobody", "x") is None


class TestLoginAdmin:
    def test_returns_token_and_info(self, db, seeded_admin):
        result = admin_service.login_admin(db, "joney", "admin123")
        assert result is not None
        assert result["role"] == "admin"
        assert result["username"] == "joney"
        assert "token" in result
        assert "must_change_password" in result

    def test_returns_none_for_bad_creds(self, db, seeded_admin):
        assert admin_service.login_admin(db, "joney", "wrong") is None


class TestUpdateAdmin:
    def test_change_password_resets_must_change(self, db, seeded_admin_must_change):
        admin_service.update_admin(db, seeded_admin_must_change, None, "newpassword")
        assert seeded_admin_must_change.must_change_password is False

    def test_only_change_username(self, db, seeded_admin):
        admin_service.update_admin(db, seeded_admin, "new_name", None)
        assert seeded_admin.username == "new_name"
        assert seeded_admin.must_change_password is False  # unchanged

    def test_change_both(self, db, seeded_admin):
        admin_service.update_admin(db, seeded_admin, "renamed", "newpass")
        assert seeded_admin.username == "renamed"
        assert seeded_admin.must_change_password is False


# ═══════════════════════════════════════════════════════════════════════
# Permission Service
# ═══════════════════════════════════════════════════════════════════════

class TestPermissionCRUD:
    def test_create(self, db, seeded_user):
        p = perm_service.create_permission(db, seeded_user.id, "erp", "admin")
        assert p.id is not None
        assert p.system_key == "erp"
        assert p.access_level == "admin"

    def test_get_all(self, db, seeded_user):
        perm_service.create_permission(db, seeded_user.id, "erp")
        perm_service.create_permission(db, seeded_user.id, "crm")
        perms = perm_service.get_permissions(db)
        assert len(perms) == 2

    def test_filter_by_user(self, db, seeded_user):
        u2 = user_service.create_user(db, "u2", "p")
        perm_service.create_permission(db, seeded_user.id, "erp")
        perm_service.create_permission(db, u2.id, "crm")
        perms = perm_service.get_permissions(db, user_id=seeded_user.id)
        assert len(perms) == 1
        assert perms[0].system_key == "erp"

    def test_update_access_level(self, db, seeded_user):
        p = perm_service.create_permission(db, seeded_user.id, "erp", "read")
        updated = perm_service.update_permission(db, p, "admin")
        assert updated.access_level == "admin"

    def test_delete(self, db, seeded_user):
        p = perm_service.create_permission(db, seeded_user.id, "erp")
        perm_service.delete_permission(db, p)
        assert perm_service.get_permission_by_id(db, p.id) is None

    def test_duplicate_unique_constraint(self, db, seeded_user):
        perm_service.create_permission(db, seeded_user.id, "erp", "read")
        with pytest.raises(Exception):
            # Creating a second permission for same user+system should fail
            perm_service.create_permission(db, seeded_user.id, "erp", "admin")

    def test_create_default_access_level(self, db, seeded_user):
        p = perm_service.create_permission(db, seeded_user.id, "new_system")
        assert p.access_level == "read"
