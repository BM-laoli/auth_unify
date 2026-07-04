"""User service: CRUD operations + bcrypt password hashing."""

import bcrypt
from sqlalchemy.orm import Session

from app.models.user import User
from app.services.auth import create_token, verify_token


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    """Verify user credentials. Returns User or None."""
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        return None
    if not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def login_user(db: Session, username: str, password: str) -> dict | None:
    """User login: returns token + user info, or None."""
    user = authenticate_user(db, username, password)
    if user is None:
        return None
    token = create_token(user.id, user.username, "user")
    return {
        "token": token,
        "role": "user",
        "user": {"id": user.id, "username": user.username, "email": user.email},
    }


def verify_user_token(db: Session, token: str) -> dict:
    """Verify a user token: check signature + expiry, then confirm user is_active.
    Returns {valid, role, username, reason}."""
    payload = verify_token(token)
    if payload is None:
        # Distinguish expired vs invalid
        try:
            import jwt as _jwt
            from app.config import SECRET_KEY
            _jwt.decode(token, SECRET_KEY, algorithms=["HS256"], options={"verify_exp": False})
            return {"valid": False, "role": None, "username": None, "reason": "expired"}
        except Exception:
            return {"valid": False, "role": None, "username": None, "reason": "invalid_token"}

    # Check user still exists and is active
    user_id = int(payload["sub"])
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        return {"valid": False, "role": None, "username": None, "reason": "user_not_found"}
    if not user.is_active:
        return {"valid": False, "role": payload["role"], "username": payload["username"], "reason": "user_inactive"}

    return {"valid": True, "role": payload["role"], "username": payload["username"], "reason": None}


def get_users(db: Session, page: int = 1, page_size: int = 20) -> tuple[list[User], int]:
    """Get paginated user list. Returns (users, total_count)."""
    total = db.query(User).count()
    users = (
        db.query(User)
        .order_by(User.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return users, total


def get_user_by_id(db: Session, user_id: int) -> User | None:
    return db.query(User).filter(User.id == user_id).first()


def get_user_by_username(db: Session, username: str) -> User | None:
    return db.query(User).filter(User.username == username).first()


def create_user(
    db: Session, username: str, password: str, email: str | None = None
) -> User:
    """Create a new user with hashed password."""
    user = User(
        username=username,
        password_hash=hash_password(password),
        email=email,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(
    db: Session,
    user: User,
    username: str | None = None,
    email: str | None = None,
    is_active: bool | None = None,
) -> User:
    """Update user fields. Only updates provided (non-None) values."""
    if username is not None:
        user.username = username
    if email is not None:
        user.email = email
    if is_active is not None:
        user.is_active = is_active
    db.commit()
    db.refresh(user)
    return user


def change_user_password(db: Session, user: User, new_password: str) -> User:
    """Change user password."""
    user.password_hash = hash_password(new_password)
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user: User) -> None:
    """Delete a user."""
    db.delete(user)
    db.commit()
