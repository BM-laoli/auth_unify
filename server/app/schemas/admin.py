from datetime import datetime

from pydantic import BaseModel, Field, field_serializer

from app.config import PASSWORD_MIN_LENGTH


class AdminLogin(BaseModel):
    username: str = Field(..., min_length=1, max_length=50, description="管理员用户名")
    password: str = Field(..., min_length=1, max_length=100, description="管理员密码")


class AdminOut(BaseModel):
    id: int = Field(..., description="管理员 ID")
    username: str = Field(..., description="管理员用户名")
    must_change_password: bool = Field(..., description="是否需要修改默认密码（true 时所有 CRUD 被封锁）")
    created_at: datetime | None = Field(None, description="创建时间 (ISO 8601)")

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime | None) -> str | None:
        if value is None:
            return None
        return value.isoformat()

    class Config:
        from_attributes = True


class AdminUpdate(BaseModel):
    username: str | None = Field(None, min_length=1, max_length=50, description="新用户名（不传则不修改）")
    password: str | None = Field(None, min_length=PASSWORD_MIN_LENGTH, max_length=100, description=f"新密码，{PASSWORD_MIN_LENGTH}-100 字符。修改后 must_change_password 自动置为 false")


class AdminLoginResponse(BaseModel):
    token: str = Field(..., description="JWT token，role=admin，有效期 8 小时")
    role: str = Field(default="admin", description="角色，固定为 admin")
    username: str = Field(..., description="管理员用户名")
    must_change_password: bool = Field(..., description="true 表示首次登录，需先改密才能使用 CRUD")
