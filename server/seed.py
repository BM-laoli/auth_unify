"""Seed the database with a default admin account.

Password is read from .env / environment variable ADMIN_DEFAULT_PASSWORD.
If unset, prints a WARNING and falls back to '123456'.
"""

import warnings

import bcrypt

from app.config import ADMIN_DEFAULT_PASSWORD
from app.database import engine, SessionLocal, Base
from app.models.admin import Admin


DEFAULT_PASSWORD = ADMIN_DEFAULT_PASSWORD
if DEFAULT_PASSWORD == "__UNSET__":
    warnings.warn(
        "⚠️  ADMIN_DEFAULT_PASSWORD is not set in .env. Using '123456' as default. "
        "CHANGE THIS IN PRODUCTION!",
        RuntimeWarning,
    )
    DEFAULT_PASSWORD = "123456"


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing = db.query(Admin).filter(Admin.username == "joney").first()
        if existing:
            print("[seed] Admin 'joney' already exists, skipping.")
            return

        password_hash = bcrypt.hashpw(
            DEFAULT_PASSWORD.encode("utf-8"), bcrypt.gensalt(rounds=12)
        ).decode("utf-8")

        admin = Admin(
            username="joney",
            password_hash=password_hash,
            must_change_password=True,
        )
        db.add(admin)
        db.commit()
        print("[seed] Default admin 'joney' created. must_change_password=True")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
