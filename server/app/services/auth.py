"""JWT token service: create, verify, and decode tokens."""

from datetime import datetime, timedelta, timezone

import jwt

from app.config import SECRET_KEY, TOKEN_EXPIRE_HOURS

ALGORITHM = "HS256"


def create_token(user_id: int, username: str, role: str) -> str:
    """Create a JWT token with user info and role claim."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "iat": now,
        "exp": now + timedelta(hours=TOKEN_EXPIRE_HOURS),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str) -> dict | None:
    """Decode and verify a JWT token. Returns payload dict or None if invalid.
    Requires 'exp' claim — tokens without expiration are rejected."""
    try:
        payload = jwt.decode(
            token, SECRET_KEY, algorithms=[ALGORITHM],
            options={"require": ["exp"]},
        )
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def get_current_user_from_token(token: str) -> dict | None:
    """Extract user info from a valid token. Returns None if token is invalid."""
    payload = verify_token(token)
    if payload is None:
        return None
    return {
        "user_id": int(payload["sub"]),
        "username": payload["username"],
        "role": payload["role"],
    }
