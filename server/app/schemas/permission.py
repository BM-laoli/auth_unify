from datetime import datetime

from pydantic import BaseModel, Field, field_serializer


class PermissionCreate(BaseModel):
    user_id: int = Field(..., description="用户 ID")
    system_key: str = Field(..., min_length=1, max_length=100, description="外部宿主系统标识（如 erp、crm）")
    access_level: str = Field(default="read", max_length=255, description="访问级别：read / write / admin 等")


class PermissionUpdate(BaseModel):
    access_level: str = Field(..., min_length=1, max_length=255, description="新访问级别")


class PermissionOut(BaseModel):
    id: int = Field(..., description="权限记录 ID")
    user_id: int = Field(..., description="关联的用户 ID")
    system_key: str = Field(..., description="外部宿主系统标识")
    access_level: str = Field(..., description="访问级别")
    created_at: datetime | None = Field(None, description="创建时间 (ISO 8601)")

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime | None) -> str | None:
        if value is None:
            return None
        return value.isoformat()

    class Config:
        from_attributes = True
