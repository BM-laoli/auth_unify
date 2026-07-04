# auth-unify 使用文档

> 版本 0.1.0 | 2026-07-04

---

## 目录

- [1. 快速开始](#1-快速开始)
- [2. 管理员后台](#2-管理员后台)
- [3. iframe 用户登录集成](#3-iframe-用户登录集成)
- [4. API 直接调用（后端验证 Token）](#4-api-直接调用后端验证-token)
- [5. 配置参考](#5-配置参考)
- [6. 常见问题](#6-常见问题)

---

## 1. 快速开始

### 1.1 环境要求

| 组件 | 版本要求 |
|------|----------|
| Python | 3.10+ |
| Node.js | 16+ |
| 包管理器 | pip + npm |

### 1.2 启动后端

```bash
cd server

# 1. 安装依赖
pip install -r requirements.txt

# 2. 设置管理员默认密码（可选，不设则 fallback 123456）
# Windows:
set ADMIN_DEFAULT_PASSWORD=your_secure_password
# Linux/Mac:
export ADMIN_DEFAULT_PASSWORD=your_secure_password

# 3. 初始化数据库 + 种子数据
python seed.py

# 4. 启动服务
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

启动后访问：
- API 服务：http://localhost:8000
- Swagger UI：http://localhost:8000/docs
- ReDoc：http://localhost:8000/redoc
- 健康检查：http://localhost:8000/api/auth/health

### 1.3 启动前端

```bash
cd client

# 1. 安装依赖
npm install

# 2. 配置环境变量（可选）
# 创建 .env 文件：
#   VITE_ALLOWED_ORIGINS=https://your-host-domain.com
#   VITE_API_BASE_URL=http://localhost:8000

# 3. 启动开发服务器
npm run dev
```

前端页面：
- 管理员登录：http://localhost:5173/admin/login
- 用户登录（iframe 用）：http://localhost:5173/login-user
- iframe 集成演示：http://localhost:5173/demo-host
- 管理后台：http://localhost:5173/dashboard

### 1.4 生产部署

**后端**：
```bash
# 生产环境务必设置强密码
export ADMIN_DEFAULT_PASSWORD="$(openssl rand -base64 24)"
export SECRET_KEY="$(openssl rand -base64 48)"
export CORS_ORIGINS="https://your-domain.com"

# 使用 gunicorn 运行（Linux）
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

**前端**：
```bash
# 构建
npm run build

# dist/ 目录即为静态文件，部署到 Nginx / CDN
# Nginx 配置示例：
# location /api/ { proxy_pass http://backend:8000; }
# location / { root /path/to/dist; try_files $uri /index.html; }
```

---

## 2. 管理员后台

### 2.1 首次登录

1. 打开 `http://localhost:5173/admin/login`
2. 输入用户名 `joney`，密码为 `ADMIN_DEFAULT_PASSWORD` 设置的值（或默认 `123456`）
3. 系统检测到 `must_change_password=true`，自动跳转到改密页
4. 设置新密码（至少 6 位）
5. 改密成功后进入管理后台

```
首次登录流程：
┌──────────┐     ┌──────────────┐     ┌──────────┐
│ /admin/login   │ ──→ │ /change-     │ ──→ │ /dashboard│
│ 输入凭据  │     │ password    │     │ 管理后台   │
│          │     │ 修改默认密码  │     │          │
└──────────┘     └──────────────┘     └──────────┘
   must_change_password = true  →  强制改密  →  must_change_password = false
```

### 2.2 管理用户

登录后左侧菜单选择「用户」：

| 操作 | 说明 |
|------|------|
| 查看列表 | 分页展示所有用户，显示用户名、邮箱、状态、创建时间 |
| 创建用户 | 点击「新增」按钮，填写用户名（必填）、密码（必填，≥6位）、邮箱（可选） |
| 编辑用户 | 点击「编辑」，可修改用户名、邮箱、启用/禁用状态 |
| 删除用户 | 点击「删除」，确认后删除（级联删除该用户的所有权限记录） |
| 重置密码 | 点击「改密」，设置新密码（无需用户原密码） |

### 2.3 管理权限

左侧菜单选择「权限」：

| 操作 | 说明 |
|------|------|
| 查看列表 | 展示所有权限记录，可按用户过滤 |
| 创建权限 | 选择用户 → 输入系统标识（如 `erp`）→ 设置访问级别（`read`/`write`/`admin`） |
| 修改级别 | 点击编辑图标，修改 `access_level` |
| 删除权限 | 点击删除图标 |

**权限模型**：每条记录 = 用户 + 外部系统 + 访问级别。同一用户在同一系统只能有一条记录。

### 2.4 管理员自身

Header 右侧下拉菜单：
- **个人信息**：查看/修改管理员用户名
- **修改密码**：修改自己的登录密码
- **退出登录**：清除 token 返回登录页

---

## 3. iframe 用户登录集成

auth-unify 提供 iframe 登录组件，宿主系统嵌入后即可获得用户登录能力，无需自建登录页面。

### 3.1 通信流程

```
┌─ 宿主系统页面 ─────────────────────────────────────┐
│                                                     │
│  ┌─────────────────────┐                            │
│  │ iframe               │                            │
│  │ /login-user          │                            │
│  │   ↓ 用户输入凭据      │                            │
│  │   ↓ POST /api/auth/login                         │
│  │   ↓ 拿到 token       │                            │
│  └───────┬─────────────┘                            │
│          │ postMessage({                             │
│          │   type: 'AUTH_LOGIN_SUCCESS',             │
│          │   payload: { token, user }                │
│          │ })                                        │
│          ▼                                           │
│  宿主前端收到 token                                   │
│    → 发送给宿主后端                                    │
│    → 宿主后端 GET /api/auth/verify → 放行/拒绝        │
└─────────────────────────────────────────────────────┘
```

### 3.2 方式一：直接监听 postMessage（推荐）

```html
<!-- 1. 嵌入 iframe，通过 ?origin= 告诉 iframe 宿主是谁 -->
<iframe
  id="auth-iframe"
  src="http://auth-service:5173/login-user?origin=https://你的域名"
  title="用户登录"
  style="width:400px; height:320px; border:none;"
></iframe>

<script>
  const AUTH_ORIGIN = 'http://auth-service:5173'; // iframe 服务的 origin

  window.addEventListener('message', (event) => {
    // ⚠️ 必须校验 origin，防止恶意页面伪造
    if (event.origin !== AUTH_ORIGIN) return;

    const { type, payload } = event.data;

    if (type === 'AUTH_LOGIN_SUCCESS') {
      const { token, user } = payload;
      console.log('用户登录成功:', user.username);

      // 将 token 发给宿主后端保存（用于后续请求）
      fetch('/api/auth/save-session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token, user_id: user.id }),
      });

      // 然后跳转或刷新页面
      // window.location.href = '/dashboard';
    }

    if (type === 'AUTH_LOGIN_FAILURE') {
      const { error } = payload;
      console.error('登录失败:', error.message);
      // 自行展示错误提示
      alert('登录失败：' + error.message);
    }
  });
</script>
```

### 3.3 方式二：使用轻量 Host SDK

auth-unify 提供了一份单文件 JS，可简化集成：

```html
<!-- 嵌入 iframe -->
<iframe
  id="auth-iframe"
  src="http://auth-service:5173/login-user?origin=https://你的域名"
  style="width:400px; height:320px; border:none;"
></iframe>

<!-- 引入 SDK -->
<script src="http://auth-service:5173/sdk/auth-unify-host.js"></script>
<script>
  AuthUnify.init({
    iframeOrigin: 'http://auth-service:5173',  // 必填，安全校验
    onSuccess: function(token, user) {
      console.log('登录成功:', user.username);
      // 将 token 发送给宿主后端
    },
    onFailure: function(error) {
      console.error('登录失败:', error.message);
      alert('登录失败：' + error.message);
    },
  });
</script>
```

SDK 提供的方法：

| 方法 | 说明 |
|------|------|
| `AuthUnify.init({ iframeOrigin, onSuccess, onFailure })` | 初始化监听 |
| `AuthUnify.destroy()` | 移除监听器 |

### 3.4 事件类型

| 事件 | 方向 | payload |
|------|------|---------|
| `AUTH_LOGIN_SUCCESS` | iframe → 宿主 | `{ token: string, user: { id, username, email } }` |
| `AUTH_LOGIN_FAILURE` | iframe → 宿主 | `{ error: { code: string, message: string } }` |

### 3.5 React 宿主集成

```jsx
import { useEffect } from 'react';
import { listenAuthMessages } from 'auth-unify-client/src/utils/iframe-host';

function LoginPage() {
  useEffect(() => {
    const cleanup = listenAuthMessages({
      iframeOrigin: 'http://auth-service:5173',
      onSuccess: (token, user) => {
        // 保存 token，跳转页面
        localStorage.setItem('auth_token', token);
        navigate('/dashboard');
      },
      onFailure: (error) => {
        message.error(error.message);
      },
    });
    return cleanup; // 组件卸载时自动移除监听
  }, []);

  return (
    <iframe
      src="http://auth-service:5173/login-user?origin=https://我的域名"
      style={{ width: 400, height: 320, border: 'none' }}
      title="登录"
    />
  );
}
```

### 3.6 DemoHost 调试

启动前端后访问 `http://localhost:5173/demo-host`，可以直观查看 iframe 集成的完整流程——左侧是嵌入的登录 iframe，右侧实时显示 postMessage 回调结果。

---

## 4. API 直接调用（后端验证 Token）

如果不需要 iframe 登录 UI，也可以直接调用 API：

### 4.1 用户登录

```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "secret123"}'
```

成功响应：
```json
{
  "token": "eyJhbGciOiJIUzI1NiIs...",
  "role": "user",
  "user": { "id": 1, "username": "alice", "email": "alice@example.com", "is_active": true }
}
```

### 4.2 验证 Token（外部后端调用）

```bash
curl http://localhost:8000/api/auth/verify \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIs..."
```

有效时：
```json
{ "valid": true, "role": "user", "username": "alice", "reason": null }
```

无效时：
```json
{ "valid": false, "role": null, "username": null, "reason": "expired" }
```

### 4.3 获取用户权限

外部系统需要知道用户在自己系统中的权限级别时：

```bash
# 获取指定用户在指定系统中的权限
curl http://localhost:8000/api/permissions?user_id=1 \
  -H "Authorization: Bearer <admin_token>"
```

---

## 5. 配置参考

### 5.1 后端环境变量 (`server/.env`)

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `SECRET_KEY` | JWT 签名密钥 | `dev-secret-key-change-in-production` |
| `ADMIN_DEFAULT_PASSWORD` | 种子管理员初始密码 | `123456`（打印 WARNING） |
| `DATABASE_URL` | 数据库连接串 | `sqlite:///./auth.db` |
| `CORS_ORIGINS` | 允许的跨域来源，逗号分隔 | `http://localhost:5173` |
| `RATE_LIMIT` | 全局限速 | `5/minute` |

### 5.2 前端环境变量 (`client/.env`)

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `VITE_ALLOWED_ORIGINS` | iframe postMessage 允许的宿主 origin，逗号分隔 | —（fallback `*`，控制台 WARNING） |
| `VITE_API_BASE_URL` | 后端 API 地址 | `http://localhost:8000` |

### 5.3 JWT Token 参数

| 参数 | 值 |
|------|-----|
| 算法 | HS256 |
| 有效期 | 8 小时 |
| Payload 字段 | `sub`（用户ID）、`role`（admin/user）、`exp`、`iat` |

---

## 6. 常见问题

### Q: 忘记管理员密码怎么办？

重新运行 `python seed.py` 会提示管理员已存在并跳过。要重置密码，手动更新数据库：

```bash
python -c "
import bcrypt
from app.database import SessionLocal
from app.models.admin import Admin
db = SessionLocal()
admin = db.query(Admin).first()
admin.password_hash = bcrypt.hashpw('newpassword'.encode(), bcrypt.gensalt(12)).decode()
admin.must_change_password = True
db.commit()
print('密码已重置，首次登录需改密')
"
```

### Q: 如何更换为 PostgreSQL？

修改环境变量：

```bash
export DATABASE_URL="postgresql://user:pass@host:5432/auth_unify"
```

SQLAlchemy 抽象层保证无需修改代码。不要忘记 `pip install psycopg2-binary`。

### Q: iframe 中登录后 token 没收到？

检查：
1. iframe URL 是否带了 `?origin=` 参数，且值与宿主页面 origin 完全一致（含协议+端口）
2. 宿主监听 `message` 事件时是否正确校验了 `event.origin`
3. 浏览器控制台是否有 CORS 或 CSP 相关报错

### Q: 用户被禁用后，已签发的 token 还能用吗？

`GET /api/auth/verify` 会查询数据库确认 `is_active` 状态。禁用用户后，下一次 verify 调用立即返回 `{ valid: false, reason: "user_inactive" }`。管理端点（admin token）不受影响。

### Q: 如何扩容？

当前设计为单实例 + SQLite。如需扩容：
1. 切换为 PostgreSQL（改连接串即可）
2. 后端为无状态设计（JWT），可以水平扩展多实例
3. Rate limiting 需切换为 Redis 后端（当前 slowapi 使用内存存储）

### Q: 支持 SSO/OAuth 吗？

当前版本不支持。auth-unify 定位为轻量级内部认证服务，JWT + bcrypt 满足基本需求。

---

## 附：目录速查

```
auth-unify/
├── server/                    # FastAPI 后端
│   ├── app/
│   │   ├── main.py            # 入口 + OpenAPI 元数据 + CORS + 限速
│   │   ├── config.py          # 环境变量配置
│   │   ├── database.py        # SQLAlchemy 引擎 + 会话
│   │   ├── controllers/       # API 路由层
│   │   ├── services/          # 业务逻辑层
│   │   ├── models/            # ORM 模型
│   │   ├── schemas/           # Pydantic 校验
│   │   └── middleware/        # JWT 鉴权依赖
│   ├── tests/                 # pytest 测试（179 个）
│   ├── seed.py                # 初始化管理员
│   └── requirements.txt
├── client/                    # React 前端
│   ├── src/
│   │   ├── pages/             # 页面组件
│   │   ├── components/        # 通用组件
│   │   ├── utils/             # iframe 工具
│   │   │   ├── iframe.js      # iframe 侧 postMessage
│   │   │   └── iframe-host.js # 宿主侧 postMessage 监听
│   │   └── api/               # axios 实例
│   ├── public/
│   │   └── sdk/
│   │       └── auth-unify-host.js  # 宿主 SDK（独立脚本）
│   └── package.json
└── docs/
    ├── design.md              # 设计文档
    ├── design-grilled.md      # Grill-Me 审阅报告
    ├── api-reference.md       # API 完整参考
    ├── test-report.md         # 测试报告
    └── usage.md               # 本文档
```
