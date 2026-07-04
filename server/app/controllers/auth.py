"""Auth controller: user login, token verify, health check (public endpoints)."""

from fastapi import APIRouter, Depends, HTTPException, Header, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.auth import UserLogin, TokenResponse, VerifyResponse
from app.schemas.error import ErrorResponse
from app.services import user as user_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={
        200: {"description": "登录成功，返回 JWT token + 用户信息"},
        401: {"model": ErrorResponse, "description": "用户名或密码错误"},
        429: {"description": "请求过于频繁"},
    },
    summary="普通用户登录",
    description="使用用户名和密码登录，成功返回 JWT token（role=user，有效期 8 小时）。"
                "禁用用户无法登录。此端点不接受 admin 凭据。",
)
def user_login(body: UserLogin, db: Session = Depends(get_db)):
    """普通用户登录，返回 user token 和基本信息。"""
    result = user_service.login_user(db, body.username, body.password)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {
                    "code": "INVALID_CREDENTIALS",
                    "message": "用户名或密码错误",
                }
            },
        )
    return result


@router.get(
    "/verify",
    response_model=VerifyResponse,
    responses={
        200: {"description": "验证结果（valid 字段表示是否有效）"},
    },
    summary="验证 Token",
    description="校验 JWT 签名和过期时间，并查询数据库确认用户存在且未禁用。"
                "Token 通过 `Authorization: Bearer <token>` header 传入。"
                "\n\n返回的 `reason` 可能值：`null`（有效）、`expired`、`invalid_token`、"
                "`missing_token`、`user_not_found`、`user_inactive`。",
)
def verify_token(
    authorization: str = Header(None, description="Bearer <token>"),
    db: Session = Depends(get_db),
):
    """验证 token 是否有效。Token 通过 Authorization: Bearer <token> 传入。"""
    if authorization is None or not authorization.startswith("Bearer "):
        return {"valid": False, "role": None, "username": None, "reason": "missing_token"}

    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        return {"valid": False, "role": None, "username": None, "reason": "missing_token"}

    return user_service.verify_user_token(db, token)


@router.get(
    "/health",
    responses={200: {"description": "服务健康状态"}},
    summary="健康检查",
    description="返回服务和数据库连接状态。可用于 Kubernetes liveness/readiness probe。",
)
def health_check(db: Session = Depends(get_db)):
    """健康检查：验证数据库连通性。"""
    try:
        from sqlalchemy import text
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception:
        db_status = "disconnected"
    return {"status": "ok" if db_status == "connected" else "degraded", "db": db_status}
