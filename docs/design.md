# auth-unify 设计文档

> 状态：待开发 | 最后更新：2026-07-04 | 审阅：[grill-me 报告](design-grilled.md)

---

## 一、项目概述

一个轻量级认证服务，提供两个独立场景：

1. **管理员后台** — 管理员登录后管理用户和权限（Ant Design 单页应用）
2. **iframe 登录页** — 普通用户登录组件，嵌入其他系统，通过 `postMessage` 回传登录结果

取消 SDK 层（过度设计），其他后端服务直接 HTTP 调用 `/api/auth/verify` 验证 token 即可。

**设计前提（已确认）：**
- 部署环境：**公网可达**，因此安全措施为必需项（见 §九）
- 单实例 + 低并发写入（< 100 QPS），SQLite 完全满足
- 两个场景不拆分独立服务，保持简单
- 仅单 admin 账号（通过 seed 创建），不设 admin 注册/列表接口
- admin 首次登录强制修改密码

---

## 二、架构图

```
┌─ 管理员场景 ─────────────────────────────────────┐
│  Browser                                         │
│  http://localhost:5173/login  (Admin Login)       │
│        ↓ 登录成功                                 │
│  http://localhost:5173/dashboard  (管理后台)       │
│        ↓ CRUD                                    │
│  POST /api/admin/login                           │
│  GET/PUT/DELETE /api/users/*                      │
│  GET/POST/PUT/DELETE /api/permissions/*            │
└──────────────────────────────────────────────────┘

┌─ 普通用户场景 (iframe 嵌入) ──────────────────────┐
│  宿主系统页面                                     │
│  ┌─────────────────────────┐                     │
│  │ iframe                   │                     │
│  │ /login-user              │                     │
│  │   ↓ POST /api/auth/login │                     │
│  │   ↓ 拿到 token           │                     │
│  └──────────┬──────────────┘                     │
│             │ postMessage({type, token, user})     │
│             ▼                                     │
│  宿主前端拿到 token → 发给宿主后端                 │
│  宿主后端 → GET /api/auth/verify → 放行/拒绝      │
└──────────────────────────────────────────────────┘

错误路径（补充）：
- 登录失败 → POST /api/auth/login 返回 401 + 统一错误格式
- iframe 登录失败 → postMessage AUTH_LOGIN_FAILURE 事件给宿主
- Token 过期 → /api/auth/verify 返回 { valid: false, reason: "expired" }
```

---

## 三、技术选型

| 层         | 选型                                                |
| ---------- | --------------------------------------------------- |
| 后端       | Python 3.10+ / FastAPI                              |
| ORM        | SQLAlchemy + SQLite（单实例低并发前提，换 PG 仅改连接串） |
| 密码加密   | bcrypt（cost factor=12）                             |
| 认证       | JWT (HS256)，access token 8h，无 refresh token       |
| 前端       | React 18 + Vite + Ant Design 5                      |
| 前端路由   | React Router v6                                    |

**选型备注：**
- SQLite：明确假设为单实例 + 低并发写入。SQLAlchemy 抽象层保证将来切换 PostgreSQL 只需改连接字符串
- JWT 8h 无 refresh：权衡了便利性和安全性。管理员可随时禁用用户使 token 在下次 verify 时失效（见 §4.4）。不设 token 黑名单/撤销机制
- bcrypt cost factor：12，避免登录耗时过长
- Ant Design 5：内网/管理后台场景，包体积非关键指标

---

## 四、后端设计

### 4.1 目录结构

```
server/
├── app/
│   ├── __init__.py
│   ├── main.py                # FastAPI 入口 + CORS + 路由注册 + rate limit 中间件
│   ├── config.py              # SECRET_KEY, DB_URL, CORS_ORIGINS, RATE_LIMIT 等配置
│   ├── database.py            # engine + SessionLocal + get_db 依赖
│   │
│   ├── models/                # SQLAlchemy ORM
│   │   ├── __init__.py
│   │   ├── admin.py           # Admin 模型（含 must_change_password 字段）
│   │   ├── user.py            # User 模型
│   │   └── permission.py      # Permission 模型（关联 user_id）
│   │
│   ├── schemas/               # Pydantic 入参/出参
│   │   ├── __init__.py
│   │   ├── admin.py           # AdminLogin, AdminOut, AdminUpdate
│   │   ├── user.py            # UserCreate, UserUpdate, UserOut, UserPasswordChange
│   │   ├── permission.py      # PermissionCreate, PermissionUpdate, PermissionOut
│   │   ├── auth.py            # UserLogin, TokenVerify, TokenResponse
│   │   └── error.py           # ErrorResponse 统一错误格式
│   │
│   ├── services/              # 业务逻辑
│   │   ├── __init__.py
│   │   ├── admin.py           # login, get, update（含首次改密校验）
│   │   ├── user.py            # CRUD + bcrypt
│   │   ├── permission.py      # CRUD
│   │   └── auth.py            # create_token, verify_token, get_current_user
│   │
│   ├── controllers/           # 路由（薄层，ORM↔Schema 转换在此层完成）
│   │   ├── __init__.py
│   │   ├── admin.py           # /api/admin/*
│   │   ├── user.py            # /api/users/*
│   │   ├── permission.py      # /api/permissions/*
│   │   └── auth.py            # /api/auth/*
│   │
│   └── middleware/
│       └── auth.py            # JWT Depends 依赖：提取 header → 解密 → 角色校验 → 注入 current_user
│
├── requirements.txt
└── seed.py                    # 初始化默认 admin（密码从环境变量 ADMIN_DEFAULT_PASSWORD 读取）
```

### 4.2 数据库表

```sql
-- 管理员表（单 admin，通过 seed 创建）
CREATE TABLE admins (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    username            VARCHAR(50) UNIQUE NOT NULL,
    password_hash       VARCHAR(255) NOT NULL,
    must_change_password BOOLEAN DEFAULT 1,   -- 首次登录强制改密码
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 普通用户表
CREATE TABLE users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    username    VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    email       VARCHAR(100),
    is_active   BOOLEAN DEFAULT 1,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 权限表：记录某个用户在某个外部宿主系统中拥有的权限
CREATE TABLE permissions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    system_key  VARCHAR(100) NOT NULL,          -- 外部宿主系统标识
    access_level VARCHAR(255) NOT NULL DEFAULT 'read',  -- 权限级别
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, system_key)
);
```

**种子数据：**
- 默认 admin：`username=joney`，密码从环境变量 `ADMIN_DEFAULT_PASSWORD` 读取（未设置则 fallback `123456`）
- `must_change_password = true`，首次登录后强制修改

### 4.3 API 设计

#### 统一错误格式

所有错误响应使用统一格式：

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "人类可读的错误描述"
  }
}
```

常用错误码：`INVALID_CREDENTIALS`、`TOKEN_EXPIRED`、`USER_NOT_FOUND`、`PERMISSION_DENIED`、`VALIDATION_ERROR`、`RATE_LIMITED`、`MUST_CHANGE_PASSWORD`。

#### Admin 端点（需要 admin token）

| Method | Path                     | 说明                                           |
| ------ | ------------------------ | ---------------------------------------------- |
| POST   | `/api/admin/login`       | 管理员登录，返回 `{ token, role, username, must_change_password }` |
| GET    | `/api/admin/profile`     | 获取当前管理员信息                             |
| PUT    | `/api/admin/profile`     | 修改管理员用户名/密码；首次改密后 `must_change_password` 置 0 |

**Admin 首次登录流程：**
1. `POST /api/admin/login` → 返回 `must_change_password: true`
2. 前端检测到此标记 → 跳转强制改密页面
3. `PUT /api/admin/profile` 提交新密码 → 后端将 `must_change_password` 置 0
4. 在 `must_change_password` 为 true 期间，admin token 仅能访问 `/api/admin/login` 和 `/api/admin/profile`，访问其他端点返回 `MUST_CHANGE_PASSWORD` 错误

#### 用户 CRUD 端点（需要 admin token）

| Method | Path                         | 说明           |
| ------ | ---------------------------- | -------------- |
| GET    | `/api/users`                 | 用户列表（分页：`?page=1&page_size=20`，返回 `{ items, total, page, page_size }`） |
| POST   | `/api/users`                 | 创建用户       |
| GET    | `/api/users/{id}`            | 获取单个用户   |
| PUT    | `/api/users/{id}`            | 更新用户       |
| DELETE | `/api/users/{id}`            | 删除用户       |
| PUT    | `/api/users/{id}/password`   | 修改用户密码   |

#### 权限 CRUD 端点（需要 admin token）

| Method | Path                         | 说明           |
| ------ | ---------------------------- | -------------- |
| GET    | `/api/permissions`           | 权限列表（按 user_id 过滤：`?user_id=1`） |
| POST   | `/api/permissions`           | 创建权限（绑定 user_id + system_key） |
| PUT    | `/api/permissions/{id}`      | 更新权限       |
| DELETE | `/api/permissions/{id}`      | 删除权限       |

#### 公开端点（用户登录 + token 验证）

| Method | Path                   | 说明                                                     |
| ------ | ---------------------- | -------------------------------------------------------- |
| POST   | `/api/auth/login`      | 普通用户登录，成功返回 `{ token, role: "user", user: { id, username, email } }`；失败返回 401 + `INVALID_CREDENTIALS` |
| GET    | `/api/auth/verify`     | 验证 token：校验签名+过期 → 查库确认 `user.is_active == true` → 返回 `{ valid, role, username }` |
| GET    | `/api/health`          | 健康检查：`{ status: "ok", db: "connected" }`             |

### 4.4 JWT Token 区分

JWT payload 中包含 `role` 字段：

- `role: "admin"` — 管理员 token，可访问 `/api/admin/*`、`/api/users/*`、`/api/permissions/*`
- `role: "user"` — 普通用户 token，仅通过 `/api/auth/verify` 验证是否有效

**验证规则：**
- Admin 端点 → 要求 `role == "admin"`
- User 端点 → 要求 `role == "admin"`
- Permission 端点 → 要求 `role == "admin"`
- `/api/auth/verify` → 校验签名 + 过期 → **查 `users` 表确认 `is_active == true`** → 返回结果
- `/api/health` → 无鉴权

**重要：admin token 不能通过 `/api/auth/login` 获取，user token 不能访问管理端点。两套登录完全隔离。**

**Token 设计权衡（已确认）：**
- Access token 8h，无 refresh token
- 无 token 黑名单/撤销机制
- 管理员禁用用户（`is_active=false`）后，已签发的 token 在下次 `/api/auth/verify` 调用时即失效（因为 verify 会查库）
- 管理员修改自己的密码后，旧的 admin token 在管理端点仍然有效（无状态 JWT 的固有限制）。这是可接受的风险——单 admin + 改密后手动等待旧 token 过期

---

## 五、前端设计

### 5.1 目录结构

```
client/
├── index.html
├── package.json
├── vite.config.js             # proxy /api → localhost:8000
├── src/
│   ├── main.jsx               # ReactDOM.createRoot
│   ├── App.jsx                # Router: /login, /login-user, /dashboard, /dashboard/users, /dashboard/permissions
│   ├── api/
│   │   └── index.js           # axios 实例 + 拦截器（统一错误处理）
│   ├── pages/
│   │   ├── AdminLogin.jsx     # 管理员登录页 (/login)
│   │   ├── AdminChangePassword.jsx  # 首次登录强制改密页
│   │   ├── UserLogin.jsx      # 普通用户登录页 (/login-user)，iframe 嵌入
│   │   ├── Dashboard.jsx      # 管理后台布局 (/dashboard)
│   │   └── DemoHost.jsx       # 开发调试用宿主模拟页（非生产路由）
│   ├── components/
│   │   ├── AdminInfo.jsx      # 管理员信息修改
│   │   ├── UserTable.jsx      # 用户列表 + CRUD 操作（含分页）
│   │   ├── UserFormModal.jsx  # 用户新增/编辑弹窗
│   │   ├── PermissionTable.jsx
│   │   └── PermissionFormModal.jsx
│   └── utils/
│       └── iframe.js          # postMessage 封装（含 origin 白名单校验）
```

### 5.2 页面说明

#### AdminLogin (`/login`)

- Ant Design `Form` 组件，username + password
- 调用 `POST /api/admin/login`
- 登录成功 → token 存入 `localStorage`
- 检查 `must_change_password`：若为 true → `navigate('/change-password')`；否则 → `navigate('/dashboard')`
- 已登录状态 → 自动跳转 `/dashboard`

#### AdminChangePassword (`/change-password`)

- 首次登录后强制修改密码
- 提交 `PUT /api/admin/profile` 更新密码
- 修改成功后 → `navigate('/dashboard')`

#### UserLogin (`/login-user`)

- 轻量登录表单，**无导航栏/侧边栏**，适合嵌入 iframe
- 调用 `POST /api/auth/login`
- 登录成功：
  ```js
  // 如果在 iframe 中
  if (window.self !== window.top) {
    window.parent.postMessage({
      type: 'AUTH_LOGIN_SUCCESS',
      payload: { token, user: { id, username, email } }
    }, targetOrigin);  // targetOrigin 来自 allowedOrigins 白名单配置
  }
  // 非 iframe（开发调试）→ 展示成功提示
  ```
- 登录失败：
  ```js
  // 通知宿主系统登录失败，宿主自行决定如何处理
  if (window.self !== window.top) {
    window.parent.postMessage({
      type: 'AUTH_LOGIN_FAILURE',
      payload: { error: { code: 'INVALID_CREDENTIALS', message: '用户名或密码错误' } }
    }, targetOrigin);
  }
  ```
- **`targetOrigin` 安全策略**：从 iframe URL 参数 `?origin=https://宿主域名` 读取，或使用配置的 `allowedOrigins` 白名单。**不使用 `'*'`**，防止 token 泄露给恶意嵌入方

#### Dashboard (`/dashboard`)

- 登录保护：无 admin token → 跳转 `/login`
- Ant Design `Layout`：Sider + Header + Content
- 子路由：`/dashboard/users` 和 `/dashboard/permissions`
- 点击 Sider 中的"用户"/"权限"切换 Content 区域
- 管理员信息修改 + 密码修改在 Header 下拉菜单中

```
┌─────────────────────────────────────┐
│ Header: 管理员信息 / 修改密码 / 退出  │
├────────┬────────────────────────────┤
│ Sider  │ Content                    │
│ · 用户  │ ┌─ 用户管理 ────────────┐  │
│ · 权限  │ │ Table + 新增/编辑弹窗  │  │
│         │ │ （分页）              │  │
│         │ └────────────────────┘  │  │
│         │ ┌─ 权限管理 ────────────┐  │
│         │ │ Table + 新增/编辑弹窗  │  │
│         │ └────────────────────┘  │  │
└────────┴────────────────────────────┘
```

---

## 六、iframe 通信协议

### postMessage 事件类型

| 事件类型               | 方向        | 说明                     |
| ---------------------- | ----------- | ------------------------ |
| `AUTH_LOGIN_SUCCESS`   | iframe → 宿主 | 用户登录成功，携带 token + user |
| `AUTH_LOGIN_FAILURE`   | iframe → 宿主 | 用户登录失败，携带 error 信息   |

### 宿主集成步骤

1. 嵌入 iframe：`<iframe src="http://auth-service:5173/login-user?origin=https://宿主域名"></iframe>`
2. 监听 `message` 事件：

```js
window.addEventListener('message', (event) => {
  // 校验 origin（必须！）
  if (event.origin !== 'http://auth-service:5173') return;

  if (event.data.type === 'AUTH_LOGIN_SUCCESS') {
    const { token, user } = event.data.payload;
    // 将 token 发给自己的后端存储
  }
  if (event.data.type === 'AUTH_LOGIN_FAILURE') {
    const { error } = event.data.payload;
    // 宿主自行决定如何处理（展示错误 / 记录日志 / 忽略）
  }
});
```

3. 宿主后端验证 token：

```bash
curl http://auth-service:8000/api/auth/verify \
  -H "Authorization: Bearer <token>"
# 有效 → { "valid": true, "role": "user", "username": "zhangsan" }
# 过期 → { "valid": false, "reason": "expired" }
# 用户被禁用 → { "valid": false, "reason": "user_inactive" }
```

---

## 七、开发计划

| 阶段 | 内容                                    | 估时   |
| ---- | --------------------------------------- | ------ |
| 1    | 后端骨架：FastAPI 项目初始化 + DB + 模型 | 0.5h   |
| 2    | 后端：admin 登录 + JWT 中间件 + 首次改密 | 1h     |
| 3    | 后端：用户 CRUD + 密码加密               | 0.5h   |
| 4    | 后端：权限 CRUD + /api/auth/login/verify + rate limiting | 1h     |
| 5    | 前端骨架：Vite + React Router + AntD     | 0.5h   |
| 6    | 前端：AdminLogin + AdminChangePassword + UserLogin 页面 | 1h     |
| 7    | 前端：Dashboard + 用户管理               | 1h     |
| 8    | 前端：权限管理 + 管理员信息修改           | 0.5h   |
| 9    | 后端单元测试：auth + user + permission   | 2h     |
| 10   | 安全冒烟测试 + 端到端联调                | 1h     |

**总计：约 9h**（原估 5h，因安全措施 + 首次改密 + 测试增加 4h）

---

## 八、安全措施

> 部署环境为**公网可达**，以下措施为必需项。

| 措施             | 方案                                                                                     | 优先级 |
| ---------------- | ---------------------------------------------------------------------------------------- | ------ |
| Rate limiting    | slowapi 或手写 middleware：`/api/auth/login` 和 `/api/admin/login` 限制为 **5 次/分钟/IP** | 必须   |
| CORS             | 生产环境：白名单 origin（通过环境变量 `CORS_ORIGINS` 配置）；开发环境：`localhost:5173`    | 必须   |
| HTTPS            | 生产环境强制（反向代理层面处理）；开发环境明文 OK                                        | 必须   |
| 密码最小长度     | 6 字符，前后端均校验                                                                     | 必须   |
| Token 传输       | 仅通过 `Authorization: Bearer` header，不接受 cookie/query string                        | 必须   |
| postMessage      | `targetOrigin` 必须为白名单值，**不使用 `'*'`**                                           | 必须   |
| 默认 admin 密码  | 通过环境变量 `ADMIN_DEFAULT_PASSWORD` 设置，未设置则 fallback `123456` 并打印 WARNING    | 必须   |
| Admin 首次改密   | `must_change_password` 标记强制修改，改前不能操作其他端点                                | 必须   |
| verify 端点      | 校验 JWT 后**查库确认 `user.is_active == true`**                                          | 必须   |
| CSP headers      | 前端 build 配置 Content-Security-Policy（纵深防御）                                      | 建议   |
| 输入校验         | Pydantic schema 定义 min_length/max_length；SQLAlchemy ORM 防注入                        | 必须   |

---

## 九、运维相关

### 健康检查

`GET /api/health` → `{ "status": "ok", "db": "connected" }`

### 日志

- 结构化为 JSON 行（timestamp, level, action, result, ip, user_agent）
- 登录成功/失败：INFO
- 管理员敏感操作（创建/删除用户、修改权限）：INFO
- Token 验证失败：WARNING

### 数据库迁移

- 初版开发阶段：`Base.metadata.create_all()` 自动建表
- 生产部署后：启用 Alembic 管理 schema 变更（技术债务，记录在 README）

---

## 十、已确认决策记录

- ✅ 取消 SDK，直接 HTTP 调用 `/api/auth/verify`
- ✅ admin 和 user 分表，登录完全隔离
- ✅ admin token 不能当 user token 用，反之亦然
- ✅ 前端 Ant Design + React Router v6
- ✅ user 保留 email 字段
- ✅ 权限管理为用户级 key-value：`user_id → system_key → access_level`
- ✅ 单 admin 账号，通过 seed 创建，不设 admin CRUD
- ✅ admin 首次登录强制修改密码
- ✅ 单实例 + 低并发，SQLite 适用
- ✅ 不拆分独立服务，保持简单
- ✅ JWT 8h，无 refresh token，无 token 黑名单
- ✅ 无 token 单独撤销机制（禁用用户 → verify 时查库即可拦截）
- ✅ 公网可达，安全措施为必需项
- ✅ 先生成设计文档，确认后再开发
