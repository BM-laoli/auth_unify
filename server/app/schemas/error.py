from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    code: str = Field(..., description="机器可读错误码，如 INVALID_CREDENTIALS、USER_NOT_FOUND")
    message: str = Field(..., description="人类可读错误描述（中文）")


class ErrorResponse(BaseModel):
    error: ErrorDetail = Field(..., description="统一错误对象")
