from pydantic import BaseModel, Field


class UserLogin(BaseModel):
    username: str = Field(..., min_length=1, max_length=50, description="用户名")
    password: str = Field(..., min_length=1, max_length=100, description="密码")


class TokenResponse(BaseModel):
    token: str = Field(..., description="JWT token，role=user，有效期 8 小时")
    role: str = Field(default="user", description="角色，固定为 user")
    user: dict = Field(..., description="用户基本信息（id, username, email, is_active）")


class VerifyResponse(BaseModel):
    valid: bool = Field(..., description="token 是否有效")
    role: str | None = Field(None, description="角色（user/admin），token 无效时为 null")
    username: str | None = Field(None, description="用户名，token 无效时为 null")
    reason: str | None = Field(
        None,
        description="无效原因：expired / invalid_token / missing_token / user_not_found / user_inactive。有效时为 null",
    )
