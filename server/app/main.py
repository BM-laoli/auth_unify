"""FastAPI application entry point — auth-unify 轻量级认证服务."""

import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.config import CORS_ORIGINS, RATE_LIMIT
from app.controllers import admin, user, permission, auth

limiter = Limiter(key_func=get_remote_address, default_limits=[RATE_LIMIT])

DESCRIPTION = """
## auth-unify — 轻量级认证服务

提供两个独立场景：

- **管理员后台** — 管理员登录后管理用户和权限（Ant Design 单页应用）
- **iframe 登录页** — 普通用户登录组件，嵌入其他系统，通过 `postMessage` 回传登录结果

### 认证方式

- **Admin 端点**：`Authorization: Bearer <admin_token>`（`POST /api/admin/login` 获取）
- **User 端点**：`Authorization: Bearer <user_token>`（`POST /api/auth/login` 获取）
- **公开端点**：`/api/auth/login`、`/api/auth/verify`、`/api/auth/health`、`/`

### 角色隔离

| 角色 | JWT `role` | 可访问 |
|------|-----------|--------|
| admin | `"admin"` | `/api/admin/*` `/api/users/*` `/api/permissions/*` |
| user | `"user"` | 仅通过 `/api/auth/verify` 验证 |

**admin 和 user 登录完全隔离**：admin 凭据不能登录 `/api/auth/login`，user token 不能访问管理端点。

### 统一错误格式

```json
{ "error": { "code": "ERROR_CODE", "message": "人类可读描述" } }
```

### 速率限制

所有端点默认 **5 次/分钟/IP**（429 Too Many Requests）。

### 更多

- [Grill-Me 审阅报告](design-grilled.md)
- [测试报告](test-report.md)
"""

tags_metadata = [
    {
        "name": "auth",
        "description": "用户登录、Token 验证、健康检查 — 无需鉴权的公开端点。",
    },
    {
        "name": "admin",
        "description": "管理员登录、信息查看、密码修改。首次登录必须修改默认密码。",
    },
    {
        "name": "users",
        "description": "用户 CRUD — 需 admin token，且 admin 必须已完成首次改密。",
    },
    {
        "name": "permissions",
        "description": "权限 CRUD — 记录用户在各外部宿主系统中的访问级别。需 admin token。",
    },
]

app = FastAPI(
    title="auth-unify",
    version="0.1.0",
    description=DESCRIPTION,
    openapi_tags=tags_metadata,
    docs_url="/docs",
    redoc_url="/redoc",
    contact={
        "name": "auth-unify",
    },
    license_info={
        "name": "MIT",
    },
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all: return unified error format for unhandled exceptions."""
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "服务器内部错误",
            }
        },
    )


# Register API routers
app.include_router(admin.router)
app.include_router(user.router)
app.include_router(permission.router)
app.include_router(auth.router)


# ── Root / SPA static files ───────────────────────────────
_STATIC_DIR = "/app/static"

if os.path.isdir(_STATIC_DIR):
    # ── Docker / production mode: serve built frontend ──

    app.mount("/sdk", StaticFiles(directory=f"{_STATIC_DIR}/sdk"), name="sdk")

    # SPA fallback — any non-API path returns index.html
    # (API routes are registered first, so /api/* /docs /openapi.json take priority)
    @app.get("/{full_path:path}", response_class=HTMLResponse, include_in_schema=False)
    async def serve_spa(full_path: str):
        file_path = os.path.join(_STATIC_DIR, full_path)
        if os.path.isfile(file_path):
            return FileResponse(file_path)
        # SPA fallback: React Router handles client-side routing
        return FileResponse(os.path.join(_STATIC_DIR, "index.html"))

else:
    # ── Local dev mode: API only, frontend served by Vite ──

    @app.get("/", tags=["root"])
    def root():
        """服务根路径 — 返回服务名称和版本。"""
        return {"service": "auth-unify", "version": "0.1.0"}
