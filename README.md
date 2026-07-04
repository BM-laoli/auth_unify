# auth-unify

轻量级认证服务 — 管理员后台 + iframe 用户登录，开箱即用。

[![Python](https://img.shields.io/badge/Python-3.10+-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB)](https://react.dev/)
[![Tests](https://img.shields.io/badge/Tests-179%20passed-brightgreen)](docs/test-report.md)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

---

## 是什么

两个独立场景，一个服务搞定：

| 场景 | 说明 |
|------|------|
| **管理员后台** | React SPA，登录后管理用户和权限（Ant Design） |
| **iframe 用户登录** | 轻量登录组件，嵌入其他系统，`postMessage` 回传登录结果 |

外部系统集成：宿主嵌入 iframe → 用户登录 → iframe postMessage 回传 token → 宿主后端调 `/api/auth/verify` 验证。

---

## 快速开始（开发环境）

### 1. 启动后端

```bash
cd server
pip install -r requirements.txt
python seed.py              # 初始化数据库 + 管理员
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. 启动前端

```bash
cd client
npm install
npm run dev
```

### 3. 访问

| 地址 | 用途 |
|------|------|
| http://localhost:5173/admin/login | 管理员登录 |
| http://localhost:5173/demo-host | iframe 集成演示 |
| http://localhost:8000/docs | Swagger API 文档 |

**默认管理员**：`joney` / `123456`（首次登录强制改密）

---

## Docker 部署（生产环境）

### 1. 构建分发包

```bash
# 一键构建：前端 → Docker 镜像 → tar 包
python scripts/build.py

# 指定版本号
python scripts/build.py --tag v1.2.0
```

产物在 `build/` 目录：

```
build/
├── auth-unify-docker.tar   # Docker 镜像 (~66 MB)
├── docker-compose.yml      # 部署编排文件
└── .env.example            # 环境变量模板
```

### 2. 传到服务器并部署

```bash
# 1. 将 build/ 目录复制到服务器
scp -r build/ user@your-server:/opt/auth-unify/

# 2. 在服务器上导入镜像
cd /opt/auth-unify
docker load -i auth-unify-docker.tar

# 3. 配置环境变量
cp .env.example .env
# 编辑 .env，填入实际值（见下方配置说明）

# 4. 启动
docker compose up -d
```

### 3. 配置环境变量

部署前务必修改 `build/docker-compose.yml` 中的环境变量：

| 变量 | 说明 | 示例 |
|------|------|------|
| `SECRET_KEY` | JWT 签名密钥，**必须改为随机长字符串** | `openssl rand -base64 48` |
| `ADMIN_DEFAULT_PASSWORD` | 初始管理员密码，**首次登录后立即修改** | `your-secure-password` |
| `CORS_ORIGINS` | 跨域白名单，逗号分隔多个。同源部署可删掉此行 | `https://demo.example.com,https://admin.example.com` |

### 4. 验证部署

```bash
# 健康检查
curl http://your-server:9000/api/auth/health

# 管理员登录（首次登录 must_change_password=true）
curl -X POST http://your-server:9000/api/admin/login \
  -H "Content-Type: application/json" \
  -d '{"username":"joney","password":"你的密码"}'
```

### 5. 跨域部署场景

如果前端 SPA 和 API 不在同一域名（例如 demo 站嵌入 iframe 登录），需要两处配置：

**后端 docker-compose.yml** — 放行前端域名：
```yaml
environment:
  - CORS_ORIGINS=https://demo.example.com
```

**前端构建时设置 API 地址**（暂不支持运行时配置，需在构建镜像前设环境变量）：
```bash
# client/.env.production
VITE_API_BASE=https://auth.example.com
```

然后重新构建：
```bash
python scripts/build.py --tag latest
```

### 6. 更新部署

```bash
# 本地构建新版本
python scripts/build.py --tag v1.3.0

# 上传并导入
scp build/auth-unify-docker.tar user@server:/opt/auth-unify/
ssh user@server "
  cd /opt/auth-unify &&
  docker load -i auth-unify-docker.tar &&
  docker compose down &&
  docker compose up -d
"
```

数据（SQLite 数据库）通过 volume `./data:/app/data` 持久化，更新不会丢失。

---

## 项目结构

```
auth-unify/
├── server/                      # FastAPI 后端
│   ├── app/
│   │   ├── main.py              # 入口：CORS + 限速 + OpenAPI 元数据
│   │   ├── config.py            # 环境变量配置
│   │   ├── database.py          # SQLAlchemy 引擎（SQLite FK PRAGMA）
│   │   ├── controllers/         # 路由层 — 薄层，参数校验 + 调用 service
│   │   │   ├── auth.py          # /api/auth/*  用户登录、token 验证、健康检查
│   │   │   ├── admin.py         # /api/admin/* 管理员登录、个人信息、改密
│   │   │   ├── user.py          # /api/users/* 用户 CRUD（分页）
│   │   │   └── permission.py    # /api/permissions/* 权限 CRUD
│   │   ├── services/            # 业务逻辑层
│   │   │   ├── auth.py          # JWT 签发/验证（HS256，8h）
│   │   │   ├── user.py          # 用户 CRUD + bcrypt 密码
│   │   │   ├── admin.py         # 管理员登录/更新
│   │   │   └── permission.py    # 权限 CRUD
│   │   ├── models/              # SQLAlchemy ORM：Admin / User / Permission
│   │   ├── schemas/             # Pydantic 校验：输入输出模型，含 Field 描述
│   │   └── middleware/
│   │       └── auth.py          # JWT 鉴权依赖（admin / must_change 两种强度）
│   ├── tests/                   # pytest — 179 测试
│   │   ├── conftest.py          # 共享 fixtures（自动建/删表，种子数据）
│   │   ├── test_admin.py        # Admin 端点 18 + must_change 封锁 5
│   │   ├── test_auth.py         # 认证端点 16 + 角色隔离
│   │   ├── test_user.py         # 用户 CRUD 端点 20
│   │   ├── test_permission.py   # 权限端点 12
│   │   ├── test_services.py     # 服务层直测 67
│   │   └── test_security.py     # 安全边界 46（JWT 篡改/SQL注入/XSS/并发）
│   ├── seed.py                  # 初始化管理员 joney
│   └── requirements.txt
├── client/                      # React 前端
│   ├── src/
│   │   ├── pages/
│   │   │   ├── AdminLogin.jsx        # 管理员登录
│   │   │   ├── AdminChangePassword.jsx # 首次改密页
│   │   │   ├── UserLogin.jsx         # 用户登录（iframe 嵌入用）
│   │   │   ├── Dashboard.jsx         # 管理后台布局（Sider + Content）
│   │   │   └── DemoHost.jsx          # iframe 集成演示页
│   │   ├── components/
│   │   │   ├── UserTable.jsx         # 用户管理表格（含分页、创建/编辑/删除/改密）
│   │   │   ├── UserFormModal.jsx     # 用户新增/编辑弹窗
│   │   │   ├── PermissionTable.jsx   # 权限管理表格
│   │   │   └── PermissionFormModal.jsx
│   │   ├── utils/
│   │   │   ├── iframe.js             # iframe 侧 postMessage 发送
│   │   │   └── iframe-host.js        # 宿主侧 postMessage 监听（React 用）
│   │   └── api/index.js              # axios 实例 + 拦截器
│   └── public/sdk/
│       └── auth-unify-host.js        # 宿主 SDK（独立脚本，<script> 引入）
├── docs/
│   ├── design.md                     # 设计文档（含架构图、API 设计、安全措施）
│   ├── design-grilled.md             # Grill-Me 审阅报告（29 个疑问点）
│   ├── api-reference.md              # API 完整参考（16 端点 + 示例）
│   ├── test-report.md                # 测试报告（179 用例 + 安全覆盖矩阵）
│   └── usage.md                      # 使用文档（部署 + 集成 + FAQ）
├── README.md                         # 本文件
└── README.old.md                     # 原始需求文档（备份）
```

---

## API 一览

### 公开端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/auth/login` | 用户登录 → `{ token, role, user }` |
| GET | `/api/auth/verify` | 验证 token → `{ valid, role, username, reason }` |
| GET | `/api/auth/health` | 健康检查 → `{ status, db }` |

### 管理员端点（需要 admin token）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/admin/login` | 管理员登录 → `{ token, must_change_password }` |
| GET | `/api/admin/profile` | 获取管理员信息 |
| PUT | `/api/admin/profile` | 修改用户名/密码 |

### 用户管理（需要 admin token + 已改密）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/users` | 用户列表（分页） |
| POST | `/api/users` | 创建用户 |
| GET | `/api/users/{id}` | 获取用户 |
| PUT | `/api/users/{id}` | 更新用户 |
| DELETE | `/api/users/{id}` | 删除用户 |
| PUT | `/api/users/{id}/password` | 修改用户密码 |

### 权限管理（需要 admin token + 已改密）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/permissions` | 权限列表（支持 `?user_id=` 过滤） |
| POST | `/api/permissions` | 创建权限 |
| PUT | `/api/permissions/{id}` | 更新权限 |
| DELETE | `/api/permissions/{id}` | 删除权限 |

所有错误响应统一格式：`{ "error": { "code": "...", "message": "..." } }`

---

## iframe 集成

```html
<!-- 宿主系统中嵌入 3 行代码即可 -->
<iframe src="http://auth:5173/login-user?origin=https://你的域名"
        style="width:400px;height:320px;border:none;"></iframe>

<script src="http://auth:5173/sdk/auth-unify-host.js"></script>
<script>
AuthUnify.init({
  iframeOrigin: 'http://auth:5173',
  onSuccess: (token, user) => { /* 发给自己后端验证 */ },
  onFailure: (error)   => { /* 显示错误 */ },
});
</script>
```

详细集成文档 → [docs/usage.md](docs/usage.md)，演示页 → `http://localhost:5173/demo-host`

---

## 技术栈

| 层 | 选型 |
|----|------|
| 后端框架 | FastAPI (Python 3.10+) |
| ORM | SQLAlchemy + SQLite（换 PG 只改连接串） |
| 密码 | bcrypt (cost=12) |
| 认证 | JWT HS256，8h 有效期 |
| 限速 | slowapi — 5 req/min/IP |
| 前端 | React 18 + Vite + Ant Design 5 + React Router v6 |
| 测试 | pytest — 179 用例，~76 秒 |

---

## 配置

### 后端环境变量

| 变量 | 说明 | 默认 |
|------|------|------|
| `SECRET_KEY` | JWT 签名密钥 | `dev-secret-key...` |
| `ADMIN_DEFAULT_PASSWORD` | 种子管理员初始密码 | `123456` ⚠️ |
| `DATABASE_URL` | 数据库连接串 | `sqlite:///./auth.db` |
| `CORS_ORIGINS` | 允许的跨域来源 | `http://localhost:5173` |
| `RATE_LIMIT` | 全局限速 | `5/minute` |

⚠️ 生产环境务必设置 `SECRET_KEY` 和 `ADMIN_DEFAULT_PASSWORD`。

---

## 运行测试

```bash
cd server
python -m pytest tests/ -v          # 全部 179 测试
python -m pytest tests/ --cov=app   # 带覆盖率
```

---

## 文档索引

| 文档 | 说明 |
|------|------|
| [docs/design.md](docs/design.md) | 完整设计（架构图、API 表、安全措施、技术决策） |
| [docs/design-grilled.md](docs/design-grilled.md) | Grill-Me 审阅（29 个疑问 + 11 个阻断项已解决） |
| [docs/api-reference.md](docs/api-reference.md) | API 参考（16 端点 + 请求/响应示例 + 错误码） |
| [docs/usage.md](docs/usage.md) | 使用文档（部署、管理员操作、iframe 集成、FAQ） |
| [docs/test-report.md](docs/test-report.md) | 测试报告（覆盖矩阵、端点清单、已知局限） |
| [README.old.md](README.old.md) | 原始需求文档 |
