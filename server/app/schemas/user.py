from datetime import datetime

from pydantic import BaseModel, Field, field_serializer

from app.config import PASSWORD_MIN_LENGTH


class UserCreate(BaseModel):
    username: str = Field(..., min_length=1, max_length=50, description="用户名，1-50 字符，不可重复")
    password: str = Field(..., min_length=PASSWORD_MIN_LENGTH, max_length=100, description=f"密码，{PASSWORD_MIN_LENGTH}-100 字符")
    email: str | None = Field(None, max_length=100, description="邮箱，可选")


class UserUpdate(BaseModel):
    username: str | None = Field(None, min_length=1, max_length=50, description="新用户名（不传则不修改）")
    email: str | None = Field(None, max_length=100, description="新邮箱（不传则不修改）")
    is_active: bool | None = Field(None, description="启用/禁用用户")


class UserPasswordChange(BaseModel):
    password: str = Field(..., min_length=PASSWORD_MIN_LENGTH, max_length=100, description=f"新密码，{PASSWORD_MIN_LENGTH}-100 字符")


class UserOut(BaseModel):
    id: int = Field(..., description="用户 ID")
    username: str = Field(..., description="用户名")
    email: str | None = Field(None, description="邮箱")
    is_active: bool = Field(..., description="是否启用")
    created_at: datetime | None = Field(None, description="创建时间 (ISO 8601)")
    updated_at: datetime | None = Field(None, description="更新时间 (ISO 8601)")

    @field_serializer("created_at", "updated_at")
    def serialize_datetime(self, value: datetime | None) -> str | None:
        if value is None:
            return None
        return value.isoformat()

    class Config:
        from_attributes = True


class UserListResponse(BaseModel):
    items: list[UserOut] = Field(..., description="当前页用户列表")
    total: int = Field(..., description="符合条件的总用户数")
    page: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页条数")
