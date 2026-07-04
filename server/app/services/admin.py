"""Admin service: login, profile retrieval, profile update."""

import bcrypt
from sqlalchemy.orm import Session

from app.models.admin import Admin
from app.services.auth import create_token


def authenticate_admin(db: Session, username: str, password: str) -> Admin | None:
    """Verify admin credentials. Returns Admin or None."""
    admin = db.query(Admin).filter(Admin.username == username).first()
    if admin is None:
        return None
    if not bcrypt.checkpw(
        password.encode("utf-8"), admin.password_hash.encode("utf-8")
    ):
        return None
    return admin


def login_admin(db: Session, username: str, password: str) -> dict | None:
    """Admin login: returns token + profile info, or None if credentials invalid."""
    admin = authenticate_admin(db, username, password)
    if admin is None:
        return None
    token = create_token(admin.id, admin.username, "admin")
    return {
        "token": token,
        "role": "admin",
        "username": admin.username,
        "must_change_password": admin.must_change_password,
    }


def get_admin_by_id(db: Session, admin_id: int) -> Admin | None:
    return db.query(Admin).filter(Admin.id == admin_id).first()


def update_admin(
    db: Session, admin: Admin, username: str | None, password: str | None
) -> Admin:
    """Update admin username and/or password. Resets must_change_password on password change."""
    if username is not None:
        admin.username = username
    if password is not None:
        admin.password_hash = bcrypt.hashpw(
            password.encode("utf-8"), bcrypt.gensalt(rounds=12)
        ).decode("utf-8")
        admin.must_change_password = False
    db.commit()
    db.refresh(admin)
    return admin
