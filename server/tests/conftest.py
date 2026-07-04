"""Shared test fixtures for auth-unify."""

import os
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Ensure app is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import Base, get_db
from app.main import app
from app.models.admin import Admin
from app.models.user import User
from app.models.permission import Permission
from app.services import admin as admin_service
from app.services import user as user_service

# In-memory SQLite for tests
TEST_DB_URL = "sqlite:///./test_auth_unify.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})

# Enable SQLite foreign key constraints (CASCADE, etc.)
@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_db():
    """Recreate all tables before each test."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    """TestClient with overridden DB."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db():
    """Direct DB session for seeding."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def seeded_admin(db):
    """Create a default admin with must_change_password=False (ready for CRUD)."""
    import bcrypt
    pw = bcrypt.hashpw("admin123".encode(), bcrypt.gensalt(rounds=12)).decode()
    admin = Admin(username="joney", password_hash=pw, must_change_password=False)
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


@pytest.fixture
def seeded_admin_must_change(db):
    """Create a default admin with must_change_password=True."""
    import bcrypt
    pw = bcrypt.hashpw("admin123".encode(), bcrypt.gensalt(rounds=12)).decode()
    admin = Admin(username="joney", password_hash=pw, must_change_password=True)
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


@pytest.fixture
def admin_token(client, seeded_admin):
    """Login and return admin JWT token."""
    resp = client.post("/api/admin/login", json={"username": "joney", "password": "admin123"})
    assert resp.status_code == 200
    return resp.json()["token"]


@pytest.fixture
def seeded_user(db):
    """Create a normal user."""
    return user_service.create_user(db, "testuser", "user123", "test@example.com")


@pytest.fixture
def user_token(client, seeded_user):
    """Login as normal user and return token."""
    resp = client.post("/api/auth/login", json={"username": "testuser", "password": "user123"})
    assert resp.status_code == 200
    return resp.json()["token"]
