"""JWT authentication dependencies for FastAPI."""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.auth import get_current_user_from_token
from app.models.admin import Admin

security = HTTPBearer()


def get_current_admin(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> dict:
    """Dependency: require valid admin token. Returns token payload."""
    token = credentials.credentials
    user_info = get_current_user_from_token(token)
    if user_info is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "TOKEN_EXPIRED", "message": "Token 无效或已过期"}},
        )
    if user_info["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "PERMISSION_DENIED", "message": "需要管理员权限"}},
        )
    return user_info


def get_current_admin_allow_password_change(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> dict:
    """Same as get_current_admin but allows access even if must_change_password is set.
    Used for the change-password endpoint."""
    user_info = get_current_admin(credentials, db)
    return user_info


def require_password_changed(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> dict:
    """Dependency: require valid admin token AND password already changed.
    Blocks access to CRUD endpoints if admin hasn't changed default password."""
    user_info = get_current_admin(credentials, db)
    admin = db.query(Admin).filter(Admin.id == user_info["user_id"]).first()
    if admin and admin.must_change_password:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "MUST_CHANGE_PASSWORD",
                    "message": "首次登录必须修改密码后才能操作",
                }
            },
        )
    return user_info
