"""Permission controller: CRUD endpoints (admin-only)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.permission import PermissionCreate, PermissionUpdate, PermissionOut
from app.schemas.error import ErrorResponse
from app.services import permission as perm_service
from app.services import user as user_service
from app.middleware.auth import require_password_changed

router = APIRouter(prefix="/api/permissions", tags=["permissions"])


@router.get(
    "",
    response_model=list[PermissionOut],
    responses={
        200: {"description": "权限列表"},
        403: {"model": ErrorResponse, "description": "Admin 尚未修改默认密码"},
    },
    dependencies=[Depends(require_password_changed)],
    summary="获取权限列表",
    description="返回所有权限记录，可选按 `user_id` 过滤。"
                "每个权限记录表示一个用户在某个外部宿主系统中的访问级别。"
                "\n\n需要 `Authorization: Bearer <admin_token>` header。",
)
def list_permissions(
    user_id: int | None = Query(None, description="按用户 ID 过滤，不传则返回全部"),
    db: Session = Depends(get_db),
):
    """获取权限列表，可按 user_id 过滤。"""
    perms = perm_service.get_permissions(db, user_id=user_id)
    return [PermissionOut.model_validate(p) for p in perms]


@router.post(
    "",
    response_model=PermissionOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "权限创建成功"},
        400: {"model": ErrorResponse, "description": "同一用户+系统已有记录"},
        404: {"model": ErrorResponse, "description": "用户不存在"},
        403: {"model": ErrorResponse, "description": "Admin 尚未修改默认密码"},
    },
    dependencies=[Depends(require_password_changed)],
    summary="创建权限",
    description="为用户创建一条权限记录，绑定 `user_id` + `system_key`。"
                "同一用户在同一系统只能有一条记录。"
                "\n\n- `user_id`：用户 ID"
                "\n- `system_key`：外部宿主系统的标识（如 `erp`、`crm`）"
                "\n- `access_level`：访问级别，默认 `read`，可选 `read` / `write` / `admin` 等"
                "\n\n需要 `Authorization: Bearer <admin_token>` header。",
)
def create_permission(body: PermissionCreate, db: Session = Depends(get_db)):
    """创建权限（绑定 user_id + system_key）。"""
    # Verify user exists
    user = user_service.get_user_by_id(db, body.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "USER_NOT_FOUND", "message": "用户不存在"}},
        )
    # Check uniqueness
    from app.models.permission import Permission

    existing = (
        db.query(Permission)
        .filter(
            Permission.user_id == body.user_id,
            Permission.system_key == body.system_key,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": f"用户 {body.user_id} 在系统 '{body.system_key}' 中已有权限记录",
                }
            },
        )
    perm = perm_service.create_permission(
        db, body.user_id, body.system_key, body.access_level
    )
    return perm


@router.put(
    "/{permission_id}",
    response_model=PermissionOut,
    responses={
        200: {"description": "更新成功"},
        404: {"model": ErrorResponse, "description": "权限记录不存在"},
        403: {"model": ErrorResponse, "description": "Admin 尚未修改默认密码"},
    },
    dependencies=[Depends(require_password_changed)],
    summary="更新权限",
    description="修改权限记录的 `access_level`。仅此字段可修改，`user_id` 和 `system_key` 不可变。"
                "\n\n需要 `Authorization: Bearer <admin_token>` header。",
)
def update_permission(
    permission_id: int, body: PermissionUpdate, db: Session = Depends(get_db)
):
    """更新权限的 access_level。"""
    perm = perm_service.get_permission_by_id(db, permission_id)
    if perm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "USER_NOT_FOUND", "message": "权限记录不存在"}},
        )
    perm = perm_service.update_permission(db, perm, body.access_level)
    return perm


@router.delete(
    "/{permission_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "删除成功"},
        404: {"model": ErrorResponse, "description": "权限记录不存在"},
        403: {"model": ErrorResponse, "description": "Admin 尚未修改默认密码"},
    },
    dependencies=[Depends(require_password_changed)],
    summary="删除权限",
    description="删除指定权限记录。此操作不可恢复。"
                "\n\n需要 `Authorization: Bearer <admin_token>` header。",
)
def delete_permission(permission_id: int, db: Session = Depends(get_db)):
    """删除权限。"""
    perm = perm_service.get_permission_by_id(db, permission_id)
    if perm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "USER_NOT_FOUND", "message": "权限记录不存在"}},
        )
    perm_service.delete_permission(db, perm)
