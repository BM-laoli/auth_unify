"""User controller: CRUD endpoints (admin-only, must have changed default password)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.user import (
    UserCreate,
    UserUpdate,
    UserOut,
    UserPasswordChange,
    UserListResponse,
)
from app.schemas.error import ErrorResponse
from app.services import user as user_service
from app.middleware.auth import require_password_changed

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get(
    "",
    response_model=UserListResponse,
    responses={
        200: {"description": "分页用户列表"},
        403: {"model": ErrorResponse, "description": "Admin 尚未修改默认密码"},
    },
    dependencies=[Depends(require_password_changed)],
    summary="获取用户列表（分页）",
    description="返回分页用户列表，每页最多 100 条。"
                "`total` 字段表示符合条件的总用户数，`items` 为当前页数据。"
                "\n\n需要 `Authorization: Bearer <admin_token>` header。",
)
def list_users(
    page: int = Query(1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数，1-100"),
    db: Session = Depends(get_db),
):
    """获取用户列表（分页）。"""
    users, total = user_service.get_users(db, page=page, page_size=page_size)
    return UserListResponse(
        items=[UserOut.model_validate(u) for u in users],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "用户创建成功"},
        400: {"model": ErrorResponse, "description": "用户名已存在"},
        403: {"model": ErrorResponse, "description": "Admin 尚未修改默认密码"},
    },
    dependencies=[Depends(require_password_changed)],
    summary="创建用户",
    description="创建新用户。密码至少 6 位，用户名最长 50 字符，邮箱可选。"
                "\n\n需要 `Authorization: Bearer <admin_token>` header。",
)
def create_user(body: UserCreate, db: Session = Depends(get_db)):
    """创建用户。"""
    existing = user_service.get_user_by_username(db, body.username)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": f"用户名 '{body.username}' 已存在",
                }
            },
        )
    user = user_service.create_user(db, body.username, body.password, body.email)
    return user


@router.get(
    "/{user_id}",
    response_model=UserOut,
    responses={
        200: {"description": "用户详情"},
        404: {"model": ErrorResponse, "description": "用户不存在"},
        403: {"model": ErrorResponse, "description": "Admin 尚未修改默认密码"},
    },
    dependencies=[Depends(require_password_changed)],
    summary="获取单个用户",
    description="根据 ID 获取用户详情。返回 id、username、email、is_active、时间戳。"
                "\n\n需要 `Authorization: Bearer <admin_token>` header。",
)
def get_user(user_id: int, db: Session = Depends(get_db)):
    """获取单个用户。"""
    user = user_service.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "USER_NOT_FOUND", "message": "用户不存在"}},
        )
    return user


@router.put(
    "/{user_id}",
    response_model=UserOut,
    responses={
        200: {"description": "更新成功"},
        400: {"model": ErrorResponse, "description": "用户名已被占用"},
        404: {"model": ErrorResponse, "description": "用户不存在"},
        403: {"model": ErrorResponse, "description": "Admin 尚未修改默认密码"},
    },
    dependencies=[Depends(require_password_changed)],
    summary="更新用户",
    description="更新用户信息。仅提交需要修改的字段即可。"
                "\n\n- `username`：修改用户名（会检查唯一性）"
                "\n- `email`：修改邮箱"
                "\n- `is_active`：启用/禁用用户"
                "\n\n需要 `Authorization: Bearer <admin_token>` header。",
)
def update_user(user_id: int, body: UserUpdate, db: Session = Depends(get_db)):
    """更新用户。"""
    user = user_service.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "USER_NOT_FOUND", "message": "用户不存在"}},
        )
    # Check username uniqueness if changing
    if body.username:
        existing = user_service.get_user_by_username(db, body.username)
        if existing and existing.id != user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "VALIDATION_ERROR",
                        "message": f"用户名 '{body.username}' 已被占用",
                    }
                },
            )
    user = user_service.update_user(
        db, user, body.username, body.email, body.is_active
    )
    return user


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "删除成功"},
        404: {"model": ErrorResponse, "description": "用户不存在"},
        403: {"model": ErrorResponse, "description": "Admin 尚未修改默认密码"},
    },
    dependencies=[Depends(require_password_changed)],
    summary="删除用户",
    description="删除用户及其所有权限记录（CASCADE）。"
                "\n\n需要 `Authorization: Bearer <admin_token>` header。",
)
def delete_user(user_id: int, db: Session = Depends(get_db)):
    """删除用户（级联删除其权限）。"""
    user = user_service.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "USER_NOT_FOUND", "message": "用户不存在"}},
        )
    user_service.delete_user(db, user)


@router.put(
    "/{user_id}/password",
    response_model=UserOut,
    responses={
        200: {"description": "密码修改成功"},
        400: {"model": ErrorResponse, "description": "密码过短"},
        404: {"model": ErrorResponse, "description": "用户不存在"},
        403: {"model": ErrorResponse, "description": "Admin 尚未修改默认密码"},
    },
    dependencies=[Depends(require_password_changed)],
    summary="修改用户密码",
    description="管理员重置指定用户的密码。用户原密码无需提供。"
                "密码至少 6 位，最长 100 字符。"
                "\n\n需要 `Authorization: Bearer <admin_token>` header。",
)
def change_user_password(
    user_id: int, body: UserPasswordChange, db: Session = Depends(get_db)
):
    """修改用户密码。"""
    user = user_service.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "USER_NOT_FOUND", "message": "用户不存在"}},
        )
    user = user_service.change_user_password(db, user, body.password)
    return user
