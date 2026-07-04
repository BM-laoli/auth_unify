# auth-unify API 参考

> 版本 0.1.0 | 16 个端点 | 基础 URL: `http://localhost:8000`

Swagger UI: http://localhost:8000/docs | ReDoc: http://localhost:8000/redoc

---

## 目录

- [1. 认证说明](#1-认证说明)
- [2. 统一错误格式](#2-统一错误格式)
- [3. 速率限制](#3-速率限制)
- [4. Auth — 用户认证（公开）](#4-auth--用户认证公开)
- [5. Admin — 管理员](#5-admin--管理员)
- [6. Users — 用户管理](#6-users--用户管理)
- [7. Permissions — 权限管理](#7-permissions--权限管理)
- [8. 认证流程](#8-认证流程)
- [9. 错误码速查](#9-错误码速查)

---

## 1. 认证说明

| 端点组 | 鉴权方式 | Token 获取 |
|--------|----------|-----------|
| `/api/auth/*` | 无需鉴权（公开） | — |
| `/api/admin/*` | `Authorization: Bearer <admin_token>` | `POST /api/admin/login` |
| `/api/users/*` | `Authorization: Bearer <admin_token>` + admin 已改密 | `POST /api/admin/login` |
| `/api/permissions/*` | `Authorization: Bearer <admin_token>` + admin 已改密 | `POST /api/admin/login` |

**JWT 配置**：
- 算法：HS256
- 有效期：8 小时
- 声明：`sub`（用户ID）、`role`（admin/user）、`exp`（过期时间）、`iat`（签发时间）

**角色隔离**：
- Admin token（`role=admin`）不可用于 `/api/auth/login`
- User token（`role=user`）不可访问任何管理端点

---

## 2. 统一错误格式

所有 4xx/5xx 响应均采用此格式：

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "人类可读描述"
  }
}
```

| HTTP 状态码 | 含义 |
|------------|------|
| 200 | 成功 |
| 201 | 创建成功 |
| 204 | 删除成功（无响应体） |
| 400 | 请求参数错误 |
| 401 | 认证失败 |
| 403 | 权限不足（如未改密） |
| 404 | 资源不存在 |
| 422 | Pydantic 校验失败 |
| 429 | 速率限制 |
| 500 | 服务器内部错误 |

---

## 3. 速率限制

所有端点默认 **5 次/分钟/IP**。超限返回 429：

```json
{
  "detail": "Rate limit exceeded: 5 per 1 minute"
}
```

---

## 4. Auth — 用户认证（公开）

### `POST /api/auth/login` — 用户登录

普通用户登录，不支持 admin 凭据。

**请求体**：

```json
{
  "username": "alice",
  "password": "secret123"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | string | 是 | 1-50 字符 |
| password | string | 是 | 1-100 字符 |

**成功响应** (200)：

```json
{
  "token": "eyJhbGciOiJIUzI1NiIs...",
  "role": "user",
  "user": {
    "id": 1,
    "username": "alice",
    "email": "alice@example.com",
    "is_active": true
  }
}
```

**错误响应** (401)：

```json
{
  "error": {
    "code": "INVALID_CREDENTIALS",
    "message": "用户名或密码错误"
  }
}
```

**注意事项**：
- 禁用用户（`is_active=false`）登录返回 401
- Admin 凭据在此端点返回 401

---

### `GET /api/auth/verify` — 验证 Token

验证 JWT 签名、过期时间，并查询数据库确认用户状态。

**请求头**：

```
Authorization: Bearer <user_token>
```

**成功响应** (200) — Token 有效：

```json
{
  "valid": true,
  "role": "user",
  "username": "alice",
  "reason": null
}
```

**Token 无效** (200) — 仍返回 200，但 `valid=false`：

```json
{
  "valid": false,
  "role": null,
  "username": null,
  "reason": "expired"
}
```

**`reason` 取值**：

| reason | 说明 |
|--------|------|
| null | Token 有效 |
| expired | Token 已过期 |
| invalid_token | 签名无效、格式错误 |
| missing_token | 未提供 Authorization header |
| user_not_found | 用户已从数据库删除 |
| user_inactive | 用户已禁用 |

---

### `GET /api/auth/health` — 健康检查

**成功响应** (200)：

```json
{
  "status": "ok",
  "db": "connected"
}
```

数据库异常时 `status` 为 `"degraded"`, `db` 为 `"disconnected"`。

---

## 5. Admin — 管理员

### `POST /api/admin/login` — 管理员登录

**请求体**：

```json
{
  "username": "admin",
  "password": "admin123"
}
```

**成功响应** (200)：

```json
{
  "token": "eyJhbGciOiJIUzI1NiIs...",
  "role": "admin",
  "username": "admin",
  "must_change_password": true
}
```

**`must_change_password`**：
- `true`：首次登录或密码被重置，必须调用 `PUT /api/admin/profile` 改密后才能使用用户/权限 CRUD
- `false`：密码已修改，所有功能可用

**错误响应** (401)：

```json
{
  "error": {
    "code": "INVALID_CREDENTIALS",
    "message": "用户名或密码错误"
  }
}
```

---

### `GET /api/admin/profile` — 获取管理员信息

**请求头**：`Authorization: Bearer <admin_token>`

**成功响应** (200)：

```json
{
  "id": 1,
  "username": "admin",
  "must_change_password": false,
  "created_at": "2026-07-04T10:00:00"
}
```

即使 `must_change_password=true` 也可访问此端点。

---

### `PUT /api/admin/profile` — 修改管理员信息

修改用户名或密码。仅提交需修改的字段。

**请求头**：`Authorization: Bearer <admin_token>`

**请求体**：

```json
{
  "username": "new_admin",
  "password": "newpass123"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | string | 否 | 新用户名，不传则不修改 |
| password | string | 否 | 新密码，6-100 字符。修改后 `must_change_password` 置为 false |

**成功响应** (200)：

```json
{
  "id": 1,
  "username": "new_admin",
  "must_change_password": false,
  "created_at": "2026-07-04T10:00:00"
}
```

**典型场景**：首次登录后立即调用此端点改密，"解锁" 所有 CRUD 功能。

---

## 6. Users — 用户管理

> 所有端点需 `Authorization: Bearer <admin_token>` + admin 已完成首次改密。
> 若 admin `must_change_password=true`，返回 403。

### `GET /api/users` — 用户列表（分页）

**查询参数**：

| 参数 | 类型 | 默认 | 说明 |
|------|------|------|------|
| page | int | 1 | 页码，≥1 |
| page_size | int | 20 | 每页条数，1-100 |

**成功响应** (200)：

```json
{
  "items": [
    {
      "id": 1,
      "username": "alice",
      "email": "alice@example.com",
      "is_active": true,
      "created_at": "2026-07-04T10:00:00",
      "updated_at": null
    }
  ],
  "total": 42,
  "page": 1,
  "page_size": 20
}
```

---

### `POST /api/users` — 创建用户

**请求体**：

```json
{
  "username": "bob",
  "password": "secret123",
  "email": "bob@example.com"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | string | 是 | 1-50 字符，不可重复 |
| password | string | 是 | 6-100 字符 |
| email | string | 否 | 最长 100 字符 |

**成功响应** (201)：

```json
{
  "id": 2,
  "username": "bob",
  "email": "bob@example.com",
  "is_active": true,
  "created_at": "2026-07-04T12:00:00",
  "updated_at": null
}
```

**错误** (400) — 用户名重复：

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "用户名 'bob' 已存在"
  }
}
```

---

### `GET /api/users/{user_id}` — 获取用户详情

**路径参数**：

| 参数 | 类型 | 说明 |
|------|------|------|
| user_id | int | 用户 ID |

**成功响应** (200)：

```json
{
  "id": 1,
  "username": "alice",
  "email": "alice@example.com",
  "is_active": true,
  "created_at": "2026-07-04T10:00:00",
  "updated_at": null
}
```

**错误** (404)：

```json
{
  "error": {
    "code": "USER_NOT_FOUND",
    "message": "用户不存在"
  }
}
```

---

### `PUT /api/users/{user_id}` — 更新用户

**请求体**（所有字段可选）：

```json
{
  "username": "alice_new",
  "email": "new@example.com",
  "is_active": false
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | string | 否 | 新用户名，会检查唯一性 |
| email | string | 否 | 新邮箱 |
| is_active | bool | 否 | 启用/禁用用户 |

**成功响应** (200)：同 `GET /api/users/{user_id}`。

**错误** (400) — 用户名被占用：

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "用户名 'alice_new' 已被占用"
  }
}
```

---

### `DELETE /api/users/{user_id}` — 删除用户

级联删除用户的所有权限记录。

**成功响应** (204)：无响应体。

**错误** (404)：同 `GET /api/users/{user_id}` 的 404。

---

### `PUT /api/users/{user_id}/password` — 修改用户密码

管理员重置指定用户的密码，无需用户原密码。

**请求体**：

```json
{
  "password": "newpass123"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| password | string | 是 | 新密码，6-100 字符 |

**成功响应** (200)：同 `GET /api/users/{user_id}`。

---

## 7. Permissions — 权限管理

> 所有端点需 `Authorization: Bearer <admin_token>` + admin 已完成首次改密。

权限表存储用户在各外部宿主系统中的访问级别。

### `GET /api/permissions` — 权限列表

**查询参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| user_id | int | 否 | 按用户 ID 过滤，不传返回全部 |

**成功响应** (200)：

```json
[
  {
    "id": 1,
    "user_id": 1,
    "system_key": "erp",
    "access_level": "write",
    "created_at": "2026-07-04T10:00:00"
  },
  {
    "id": 2,
    "user_id": 1,
    "system_key": "crm",
    "access_level": "read",
    "created_at": "2026-07-04T11:00:00"
  }
]
```

---

### `POST /api/permissions` — 创建权限

**请求体**：

```json
{
  "user_id": 1,
  "system_key": "erp",
  "access_level": "write"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| user_id | int | 是 | 用户 ID |
| system_key | string | 是 | 外部系统标识，1-100 字符 |
| access_level | string | 否 | 访问级别，默认 `"read"` |

| 约束 | 说明 |
|------|------|
| UNIQUE(user_id, system_key) | 同一用户在同一系统只能有一条记录 |
| FK → users.id | 用户必须存在 |

**成功响应** (201)：

```json
{
  "id": 1,
  "user_id": 1,
  "system_key": "erp",
  "access_level": "write",
  "created_at": "2026-07-04T10:00:00"
}
```

**错误** (400) — 重复约束：

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "用户 1 在系统 'erp' 中已有权限记录"
  }
}
```

**错误** (404) — 用户不存在：

```json
{
  "error": {
    "code": "USER_NOT_FOUND",
    "message": "用户不存在"
  }
}
```

---

### `PUT /api/permissions/{permission_id}` — 更新权限

只能修改 `access_level`，`user_id` 和 `system_key` 不可变。

**请求体**：

```json
{
  "access_level": "admin"
}
```

**成功响应** (200)：同创建响应。

---

### `DELETE /api/permissions/{permission_id}` — 删除权限

**成功响应** (204)：无响应体。

---

## 8. 认证流程

### 管理员首次登录

```
1. POST /api/admin/login          → token + must_change_password=true
2. PUT  /api/admin/profile        → 修改密码，must_change_password=false
3. GET  /api/users                → 现在可用，开始管理用户
```

### 用户登录（iframe 嵌入）

```
1. POST /api/auth/login           → token + user 信息
2. 客户端存储 token
3. 宿主可通过 postMessage 收到登录结果
```

### Token 验证（外部系统）

```
1. GET /api/auth/verify           → valid + role + username
   Header: Authorization: Bearer <user_token>
2. 外部系统根据 valid 决定是否放行
```

---

## 9. 错误码速查

| 错误码 | HTTP | 说明 |
|--------|------|------|
| INVALID_CREDENTIALS | 401 | 用户名或密码错误 |
| VALIDATION_ERROR | 400 | 参数校验失败（重复、格式错误） |
| USER_NOT_FOUND | 404 | 目标用户不存在 |
| MUST_CHANGE_PASSWORD | 403 | Admin 必须先改密 |
| INTERNAL_ERROR | 500 | 服务器内部错误 |

---

## 附：本地运行

```bash
cd server
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- OpenAPI JSON: http://localhost:8000/openapi.json
