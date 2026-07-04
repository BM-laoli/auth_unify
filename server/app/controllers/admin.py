"""Admin controller: login, profile read, profile update."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.admin import AdminLogin, AdminLoginResponse, AdminOut, AdminUpdate
from app.schemas.error import ErrorResponse
from app.services.admin import login_admin, get_admin_by_id, update_admin
from app.middleware.auth import get_current_admin, get_current_admin_allow_password_change

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post(
    "/login",
    response_model=AdminLoginResponse,
    responses={
        200: {"description": "登录成功"},
        401: {"model": ErrorResponse, "description": "用户名或密码错误"},
        429: {"description": "请求过于频繁"},
    },
    summary="管理员登录",
    description="管理员登录。成功返回 admin JWT token（role=admin，有效期 8 小时）。"
                "\n\n`must_change_password` 为 `true` 表示首次登录，需先调用 `PUT /api/admin/profile` 修改密码。",
)
def admin_login(body: AdminLogin, db: Session = Depends(get_db)):
    """管理员登录。"""
    result = login_admin(db, body.username, body.password)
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
    "/profile",
    response_model=AdminOut,
    responses={
        200: {"description": "当前管理员信息"},
        401: {"model": ErrorResponse, "description": "Token 无效或已过期"},
        404: {"model": ErrorResponse, "description": "管理员不存在"},
    },
    summary="获取管理员信息",
    description="返回当前登录管理员的 id、用户名、must_change_password 状态、创建时间。"
                "即使 must_change_password 为 true 也可访问。",
)
def get_admin_profile(
    current: dict = Depends(get_current_admin_allow_password_change),
    db: Session = Depends(get_db),
):
    """获取当前管理员信息。"""
    admin = get_admin_by_id(db, current["user_id"])
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "USER_NOT_FOUND", "message": "管理员不存在"}},
        )
    return admin


@router.put(
    "/profile",
    response_model=AdminOut,
    responses={
        200: {"description": "修改成功"},
        400: {"model": ErrorResponse, "description": "参数校验失败"},
        403: {"model": ErrorResponse, "description": "权限不足"},
    },
    summary="修改管理员信息",
    description="修改当前管理员的用户名或密码。仅提交需要修改的字段即可。"
                "\n\n修改密码后 `must_change_password` 自动置为 `false`。"
                "即使当前处于 must_change_password 状态也可调用此端点。",
)
def put_admin_profile(
    body: AdminUpdate,
    current: dict = Depends(get_current_admin_allow_password_change),
    db: Session = Depends(get_db),
):
    """修改管理员用户名或密码。首次改密后 must_change_password 置为 false。"""
    admin = get_admin_by_id(db, current["user_id"])
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "USER_NOT_FOUND", "message": "管理员不存在"}},
        )
    admin = update_admin(db, admin, body.username, body.password)
    return admin
