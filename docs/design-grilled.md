# auth-unify 设计文档 — Grill-Me 审阅报告

> 审阅日期：2026-07-04 | 审阅方法：[grill-me](../.claude/skills/grill-me.md) | 原文档：[design.md](design.md)

---

## 审阅方法论

按 grill-me 规则执行：**一题一问、每题给推荐答案、深度优先走完整棵决策树、先查代码库再问人**。由于项目尚未有代码，所有"探索代码库"步骤均返回空——以下问题全部来自对设计文档的文本拷打。

每个问题标注：
- 🔴 **阻塞级** — 不改会导致安全漏洞、数据丢失或架构返工
- 🟡 **重要** — 影响可维护性、可运维性或用户体验
- 🟢 **建议** — 锦上添花，但值得在开发前想清楚

---

## 分支一：项目概述

### Q1/总：为什么要分"管理员后台"和"iframe 登录页"两个独立场景？
**类型**：隐式架构决策 | **来源**：§一 项目概述 | **严重度**：🟡

文档说"两个独立场景"，但没有解释**为什么它们是同一个服务的两个场景，而不是两个独立服务**。管理员后台（CRUD 用户/权限）和普通用户登录（iframe + postMessage）在功能上没有交集——它们甚至用不同的数据库表（admins vs users）。

**推荐答案**：如果理由是"轻量级，不想维护两个服务"，那这个理由需要被明确写下来。同时要回答：当用户量增长到需要单独扩容登录服务时，这个"统一服务"的决策还能 hold 住吗？建议在文档中加一句设计意图（1-2 行即可）。

> ⚠️ **需确认**：这两个场景是否有可能在未来拆分为独立服务？如果是，现在就应该把 `controllers/` 和 `services/` 的边界划清楚。

---

### Q2/总：取消 SDK 层，直接 HTTP 调 `/api/auth/verify`——宿主后端拿什么鉴权去调这个接口？
**类型**：显式决策 | **来源**：§一 项目概述 | **严重度**：🔴

文档说"其他后端服务直接 HTTP 调用 `/api/auth/verify` 验证 token"。但 `/api/auth/verify` 被设计为**公开端点**（§4.3 表格），仅需 Bearer token（被验证的 user token）即可访问。

这意味着：**任何人都可以拿一个 user token 来调 `/api/auth/verify` 确认它有效**。这里有两个问题：

1. **verify 端点本身没有访问控制**——这是设计意图吗？还是说宿主后端应该用自己的 server-to-server 凭证来调？
2. 如果 auth-unify 部署在内网，所有内网服务都可达，那没问题。但如果暴露在公网，verify 端点就成了一个**token 枚举器**（攻击者可以暴力尝试 token 并观察返回）。

**推荐答案**：明确写入文档——
- verify 端点的威胁模型是什么（内网 only？公网可达？）
- 如果公网可达，至少加上 **rate limiting**（见 Q24）
- 确认 verify 端点不需要额外的 service-to-service 认证（如果部署环境本身有网络策略隔离，写清楚这个前提）

> ⚠️ **需确认**：auth-unify 的部署环境是什么？内网隔离还是公网可达？

---

## 分支二：架构图

### Q3/总：架构图只画了 happy path。登录失败、token 过期、网络超时这些路径画在哪儿？
**类型**：问题/遗漏 | **来源**：§二 架构图 | **严重度**：🟡

当前架构图完全是 happy path（登录成功 → 拿到 token → 放行）。没有体现：
- 登录失败时返回什么？（HTTP 401？错误码格式？）
- Token 过期后宿主系统怎么知道要重新引导用户登录？
- iframe 中登录失败怎么通知宿主？（只定义了 `AUTH_LOGIN_SUCCESS`，没有 `AUTH_LOGIN_FAILURE`？）

**推荐答案**：不一定要画完整的 UML 时序图，但至少在文档中加一个**错误流程说明**小节，覆盖：
- 登录失败 → HTTP 401 + 统一错误格式
- Token 过期 → `/api/auth/verify` 返回 `{ valid: false, reason: "expired" }`
- iframe 登录失败 → 同样通过 `postMessage` 发送 `AUTH_LOGIN_FAILURE` 事件

---

### Q4/总：postMessage 的 message 格式定义了 `AUTH_LOGIN_SUCCESS`，但没有 `AUTH_LOGIN_FAILURE`？
**类型**：遗漏 | **来源**：§二 架构图 + §五 UserLogin | **严重度**：🔴

§5.2 UserLogin 的代码示例只有成功分支。如果用户在 iframe 中输错密码，宿主系统完全不知道发生了什么——iframe 内部展示了一个错误提示，但宿主页面不知道用户尝试登录了但失败了。

**推荐答案**：在 iframe 通信协议中增加 `AUTH_LOGIN_FAILURE` 和 `AUTH_LOGIN_CANCEL`（用户关闭了 iframe）事件类型。宿主可以据此决定是展示全局错误提示还是静默忽略。

> ⚠️ **需确认**：宿主系统是否需要在用户登录失败时做出反应（比如记录失败次数、展示全局提示）？还是宿主完全不管，让 iframe 自己展示错误？

---

## 分支三：技术选型

### Q5/总：为什么 SQLite 而不是 PostgreSQL？
**类型**：隐式技术选型 | **来源**：§三 技术选型 | **严重度**：🟡

SQLite 对于"轻量级认证服务"在某些场景是合理的。但它有已知的限制：
- **并发写入**：SQLite 只支持单 writer。如果管理员在后台批量创建用户 + 同时有人在登录（读），在高并发下会触发 `SQLITE_BUSY`。
- **网络访问**：SQLite 是嵌入式数据库，不支持远程连接。如果将来需要多实例部署 auth-unify，SQLite 会成为瓶颈。

**推荐答案**：如果确认这个服务**永远单实例 + 低并发（< 100 QPS 写入）**，SQLite 完全 OK。但必须在文档中明确写清楚这个前提假设。同时建议用 SQLAlchemy 的抽象层——如果将来要换 PostgreSQL，只需改连接字符串。

---

### Q6/总：JWT HS256，access token 8h——为什么是 8 小时？没有 refresh token 机制？
**类型**：隐式技术选型 | **来源**：§三 技术选型 | **严重度**：🟡

8 小时的 access token 是一个很长的窗口期。如果 token 被窃取，攻击者有 8 小时的时间窗口。行业常见做法：
- Access token：15min–1h
- Refresh token：7–30 天，可撤销

当前方案没有 refresh token，意味着：
- Token 无法主动撤销（没有黑名单机制）
- 用户密码被修改后，旧的 token 仍然有效长达 8 小时
- Admin 修改用户 `is_active=false` 后，已登录用户的 token 不受影响

**推荐答案**：
- 对于**管理员**：考虑更短的 token 有效期（1-2h），因为管理操作风险更高
- 对于**普通用户**：8h 对于 iframe 嵌入场景可能合理（用户在一个工作日内不需要重新登录），但文档应该写清楚这个 trade-off
- 至少提供一个 **token 黑名单/撤销机制**（可以用内存 set + 定时清理，或 SQLite 表），让管理员在禁用用户时能让其 token 立即失效

> ⚠️ **需确认**：是否需要 token 撤销能力？如果需要，在 Q18 中继续讨论。

---

### Q7/总：bcrypt——work factor 多少？密码强度有要求吗？
**类型**：隐式技术选型 | **来源**：§三 技术选型 | **严重度**：🟡

文档只说"bcrypt"，没有指定：
- **Work factor（cost factor）**：默认通常是 12。太高会导致登录变慢（特别是在低配服务器上），太低容易被暴力破解。
- **密码强度策略**：用户名最短长度？密码最小长度？是否需要数字+字母+特殊字符？这些在前端和后端都要校验。

**推荐答案**：bcrypt cost factor 用 12（当前行业推荐值）。密码策略：最少 6 字符，建议包含字母和数字。前后端各校验一次（前端为了 UX，后端为了安全）。

---

### Q8/总：React 18 + Vite + Ant Design 5——Ant Design 5 的包体积对 iframe 场景的影响考虑过吗？
**类型**：隐式技术选型 | **来源**：§三 技术选型 | **严重度**：🟢

§5.2 的 UserLogin 是"轻量登录表单，无导航栏/侧边栏，适合嵌入 iframe"。但整个前端项目依赖 Ant Design 5，这意味着 iframe 页面也会加载完整的 Ant Design JS bundle（~400KB+ gzipped ~100KB+）。

对于一个只有 username + password + 登录按钮的轻量表单来说，这是否过重？

**推荐答案**：如果首屏加载时间不是问题（内网环境，缓存友好），Ant Design 完全 OK。但如果宿主系统对外网用户开放且对首屏速度敏感，考虑对 `/login-user` 路由做代码分割（`React.lazy` + 按需加载 antd 组件），或者这个页面直接用原生 HTML/CSS。

---

## 分支四：后端设计

### 4.1 目录结构

### Q9/总：`services/` 和 `controllers/` 的分层边界是否清晰？auth service 的 `get_current_user` 怎么被 controller 调用？
**类型**：架构决策 | **来源**：§4.1 目录结构 | **严重度**：🟡

目录结构中 `services/auth.py` 包含 `create_token, verify_token, get_current_user`。但 `get_current_user` 通常是作为 FastAPI dependency 注入到路由中的，而不是在 controller 里显式调用。

当前分层看起来是：
- `controllers/` → 薄层路由
- `services/` → 业务逻辑
- `middleware/auth.py` → JWT 中间件 + 角色校验

这里有一个问题：**middleware 和 service 的职责怎么划分？** `middleware/auth.py` 做 JWT 解密 + 角色校验，那 `services/auth.py` 的 `get_current_user` 做什么？

**推荐答案**：
- `middleware/auth.py` → FastAPI `Depends` 依赖：从 header 中提取 token → 解密 → 校验角色 → 注入 `current_user` 到 request context
- `services/auth.py` → 纯业务逻辑：`create_token()` / `verify_token()` 是对 JWT 库的封装，可被 middleware 调用
- 在文档中加一个调用链说明（1 行即可）

---

### Q10/总：`schemas/` 和 `models/` 的映射关系怎么维护？
**类型**：遗漏 | **来源**：§4.1 目录结构 | **严重度**：🟢

SQLAlchemy ORM model 和 Pydantic schema 之间需要互相转换（`model → schema` 用于出参，`schema → model` 用于入参）。当前目录结构没有体现这个转换逻辑放哪。

**推荐答案**：在 `schemas/` 的每个文件中加 `from_orm()` 方法或独立的 converter 函数。如果不想增加复杂度，可以直接在 controller 里做转换（因为 controller 是薄层，这是合理的做法）。在文档中提一句即可："ORM model 与 Pydantic schema 的转换在 controller 层完成"。

---

### 4.2 数据库表

### Q11/总：`permissions` 表是孤立的——它不关联用户，也不关联 admin。它的用途是什么？
**类型**：设计问题 | **来源**：§4.2 数据库表 + §八 待确认项 | **严重度**：🔴

权限表结构：
```sql
CREATE TABLE permissions (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    key   VARCHAR(100) UNIQUE NOT NULL,
    value VARCHAR(255) NOT NULL
);
```

这是一个孤立的 key-value 表。§八 "待确认项" 说"权限管理为简单 key-value CRUD，不做复杂 RBAC"。但 key-value 存在哪里？它没有被任何其他表引用。

可能的解释：
1. 这是一个**配置项/系统参数表**（只是名字叫 permission，实际存储的是系统配置）
2. 这是给宿主系统用的**权限定义表**（宿主系统自己维护一套权限 key，auth-unify 只是存储）
3. 这是一个**功能开关表**（admin 可以动态开关某些功能）

**推荐答案**：如果这真的是"权限管理"，它需要回答：谁拥有什么权限？当前表结构无法表达这个关系。建议要么：
- 明确它就是个**系统配置 key-value 表**（改名为 `settings`）
- 要么增加关联：`permissions` 需要关联到 `users` 表（至少加 `user_id` 外键）

> ⚠️ **需确认**：`permissions` 表的真实用途是什么？

---

### Q12/总：admin 和 user 用不同的表——登录逻辑完全隔离。那如果将来需要一个"超级管理员既能登录后台也能作为普通用户登录 iframe"怎么办？
**类型**：未来扩展 | **来源**：§4.2 数据库表 + §4.4 JWT 区分 | **严重度**：🟢

当前设计 admin 和 user 完全隔离，在物理上就是两张表。这保证了安全边界清晰，但也意味着**一个真实的人如果有两个角色，需要两个账号**。

**推荐答案**：这个决策是合理的（KISS 原则），但建议在文档中记录这个设计 trade-off："Admin 和 User 分表是刻意设计，不追求统一身份。如果将来需要统一，通过外键关联而非合并表。"

---

### Q13/总：`users` 表的 `is_active` 字段——禁用用户后，已有的 token 怎么处理？
**类型**：设计遗漏 | **来源**：§4.2 数据库表 | **严重度**：🔴

`is_active = false` 禁用用户后，如果这个用户已经持有一个有效期为 8h 的 JWT，这个 token 在 `/api/auth/verify` 验证时仍然会返回 `{ valid: true }`。因为 JWT 是无状态的，verify 只检查签名+过期，不会查数据库。

**推荐答案**（与 Q6 联动）：`/api/auth/verify` 在校验 JWT 签名+过期后，**必须额外查一次数据库**确认用户 `is_active == true`。或者引入 token 黑名单。二选一，但必须选一个。建议方案是 verify 时查库（简单、正确、对于认证服务的 QPS 来说性能完全够）。

---

### 4.3 API 设计

### Q14/总：`POST /api/admin/login` 和 `POST /api/auth/login`——admin 登录成功后也返回 JWT 吗？
**类型**：显式决策 | **来源**：§4.3 + §4.4 | **严重度**：🔴

§4.4 说 admin token 的 role 是 `"admin"`，user token 的 role 是 `"user"`。但 §4.3 的表格中 `POST /api/admin/login` 说明只是"管理员登录"，没有明确说返回格式。

**推荐答案**：明确 `/api/admin/login` 的返回格式应与 `/api/auth/login` 一致：
```json
{ "token": "<jwt>", "role": "admin", "username": "joney" }
```
否则前端 admin 登录后不知道 token 字段叫什么。

---

### Q15/总：API 错误响应有没有统一格式？
**类型**：遗漏 | **来源**：§4.3 API 设计 | **严重度**：🟡

文档完全没有定义错误响应的格式。FastAPI 默认会返回：
```json
{"detail": "Not found"}
```

但这个格式对前端不够友好。建议统一为：
```json
{
  "error": { "code": "USER_NOT_FOUND", "message": "用户不存在" }
}
```

**推荐答案**：定义一个 `ErrorResponse` schema，所有接口的错误都走这个格式。前端 axios 拦截器可以统一处理。

---

### Q16/总：用户列表 `GET /api/users` 是否需要分页？
**类型**：遗漏 | **来源**：§4.3 API 设计 | **严重度**：🟡

文档没有提到分页。如果用户量增长到几百上千，一次性返回全量数据会有性能问题。

**推荐答案**：加上分页参数 `?page=1&page_size=20`，返回格式：
```json
{ "items": [...], "total": 150, "page": 1, "page_size": 20 }
```
Ant Design Table 组件原生支持这种分页格式，前端改动量为零。

---

### Q17/总：`GET /api/auth/verify`——现在是 GET 方法，但最佳实践是 POST 或 GET with header？
**类型**：技术细节 | **来源**：§4.3 API 设计 | **严重度**：🟢

Token 放在 `Authorization: Bearer <token>` header 中，GET 请求是可接受的。但如果将来需要支持 token 在 request body 中（某些反向代理会 strip Authorization header），POST 会更灵活。

**推荐答案**：保持 GET（语义上更准确——这是一个"查询"操作）。如果宿主后端遇到 Authorization header 被 strip 的问题，再考虑支持 POST。

---

### 4.4 JWT Token 区分

### Q18/总：Token 撤销/黑名单机制——有还是没有？
**类型**：设计遗漏 | **来源**：§4.4 JWT Token 区分 | **严重度**：🔴

这是 Q6 + Q13 的汇总，也是整份文档最大的遗漏。当前设计中：
- 管理员修改密码后 → 旧 token 继续有效 8h
- 管理员禁用用户后 → 用户 token 继续有效 8h
- 无法主动"踢掉"一个用户

**推荐答案**：在 `services/auth.py` 的 `verify_token` 中增加数据库查询步骤——校验 JWT 后，查 `users` 表确认 `is_active == true`（或查 `admins` 表确认管理员仍存在）。这样可以覆盖 90% 的场景而不需要完整的 token 黑名单。

> ⚠️ **需确认**：是否有场景需要在不禁用用户的情况下单独撤销某个 token？（比如用户报告 token 泄露）

---

## 分支五：前端设计

### 5.2 页面说明

### Q19/总：Admin token 存在 `localStorage` 中——XSS 风险考虑过吗？
**类型**：安全 | **来源**：§5.2 AdminLogin | **严重度**：🔴

`localStorage` 可以被同一域名下的任何 JS 代码读取。如果 Ant Design 或任何第三方依赖有 XSS 漏洞，admin token 就会被窃取。

**推荐答案**：
- 对于**管理员后台**（内网场景）：`localStorage` 可以接受，但建议设置较短的 token 有效期（1-2h）
- 在文档中记录"localStorage 的选择是基于内网部署假设"
- 前端 build 时配置 CSP headers（Content-Security-Policy）作为纵深防御

---

### Q20/总：iframe 的 `postMessage` origin 用 `'*'`——"可选，初版用 `*`"。什么时候变成"必选"？
**类型**：安全/延期决策 | **来源**：§5.2 UserLogin | **严重度**：🔴

`window.parent.postMessage(data, '*')` 意味着**任何嵌入这个 iframe 的页面都能收到登录成功的 token**。如果恶意网站嵌入你的 iframe 并诱导用户登录，token 就会泄露给攻击者。

**推荐答案**：
- 即使是"初版"，也应该实现 `allowedOrigins` 白名单校验。做法很简单：
  1. 在 iframe 中检查 `window.parent.location.origin`（如果同源可读）
  2. 或者要求宿主系统在 iframe URL 中传入 `?origin=https://example.com`
  3. `postMessage` 的 targetOrigin 参数使用这个值，不要用 `*`
- 这不是"可选"的功能，是安全基线

---

### Q21/总：`UserLogin` 页面在非 iframe 场景下展示什么？
**类型**：设计遗漏 | **来源**：§5.2 UserLogin | **严重度**：🟢

文档说"非 iframe（开发调试）→ 展示成功提示"。但开发调试时如何模拟宿主系统？是否需要提供一个简单的宿主模拟页面（`/demo-host`）用于开发测试？

**推荐答案**：在 `client/` 下加一个 `src/pages/DemoHost.jsx` 调试页面，嵌入 `<iframe src="/login-user">` 并展示 `postMessage` 的接收结果。不暴露给生产环境即可（通过路由守卫或环境变量控制）。

---

### 5.2 Dashboard

### Q22/总：Dashboard 的 Sider 切换"用户"/"权限"——是前端路由切换还是组件条件渲染？
**类型**：技术细节 | **来源**：§5.2 Dashboard | **严重度**：🟢

文档说"点击 Sider 中的'用户'/'权限'切换 Content 区域"。有两种实现方式：
1. 子路由：`/dashboard/users` 和 `/dashboard/permissions`
2. 状态切换：同一个路由，用 state 控制显示哪个组件

**推荐答案**：用子路由（方案 1）。因为 React Router 已经在依赖中了，子路由让 URL 可收藏、可刷新、可前进/后退。而且后续如果要把某个管理页面嵌入其他系统，有独立 URL 会更方便。

---

## 分支六：接口调用方（宿主系统）集成指南

### Q23/总：集成指南缺少安全性指导——宿主系统拿到 token 后存在哪？
**类型**：遗漏 | **来源**：§六 集成指南 | **严重度**：🟡

文档的示例代码中，宿主前端拿到 token 后只有一个注释"将 token 发给自己的后端存储"。但宿主前端也可能直接存储 token（`localStorage` / `sessionStorage`），然后每次请求带上。

**推荐答案**：在集成指南中加一段安全建议：
- 推荐：token 由宿主后端管理（httpOnly cookie 或服务端 session）
- 如果宿主前端必须存储 token，使用 `sessionStorage` 而非 `localStorage`（页面关闭即清除）
- 明确说明 auth-unify 的 token 有效期是 8h，宿主系统应据此设计自己的刷新策略

---

## 分支七：缺失项（整体拷打）

以下问题不是针对文档的某一节，而是整份文档缺失的 topic。

### Q24/总：没有任何安全措施——rate limiting、CORS 详细配置、输入校验、HTTPS？
**类型**：整体遗漏 | **严重度**：🔴

这可能是整份文档最需要补全的 section。当前完全没有涉及：
- **Rate limiting**：`/api/auth/login` 和 `/api/admin/login` 如果没有 rate limiting，攻击者可以暴力破解密码
- **CORS 配置**：文档提到 `main.py` 里有 CORS，但没有说允许哪些 origin
- **HTTPS**：生产环境是否强制 HTTPS？token 在 HTTP 明文传输 = 裸奔
- **输入校验**：username/password 的长度限制、字符限制、SQL 注入防护（虽然 SQLAlchemy ORM 天然防注入）——但没有说明最小校验标准

**推荐答案**：在文档中增加一个**安全措施**章节，至少覆盖：

| 措施 | 方案 | 优先级 |
|------|------|--------|
| Rate limiting | slowapi 或直接写 middleware，`/api/*/login` 每分钟 5 次/IP | 🔴 必须 |
| CORS | 生产环境：白名单 origin；开发环境：`localhost:5173` | 🔴 必须 |
| HTTPS | 生产环境强制；开发环境明文 OK | 🔴 必须 |
| 密码长度 | 最少 6 字符，前后端都校验 | 🟡 重要 |
| Token 传输 | 仅通过 `Authorization: Bearer` header，不接受 cookie/query string | 🟡 重要 |

---

### Q25/总：没有日志和监控方案
**类型**：整体遗漏 | **严重度**：🟡

文档完全没有提到：
- 登录成功/失败是否记录日志？
- 管理员操作（创建/删除用户）是否有审计日志？
- 服务健康检查端点（`/health`）？

**推荐答案**：至少加上：
- 结构化日志（JSON 格式，包含 timestamp、action、result、ip）
- `/health` 端点（返回 `{"status": "ok", "db": "connected"}`）
- 管理员敏感操作（创建/删除用户、修改权限）打 INFO 日志

---

### Q26/总：没有数据库迁移策略
**类型**：整体遗漏 | **严重度**：🟡

SQLAlchemy 可以自动 `create_all()`，但对于一个会演进的服务，数据库 schema 变更需要迁移工具。文档没有提到 Alembic 或 `sqlalchemy-migrate`。

**推荐答案**：初版用 `Base.metadata.create_all()` 直接建表可以接受（开发阶段）。但在文档中加一句"生产部署后启用 Alembic 管理迁移"作为技术债务记录。

---

### Q27/总：`seed.py` 初始化的默认 admin 密码 `123456` 硬编码——生产环境怎么办？
**类型**：安全/运维 | **来源**：§4.2 + §4.1 | **严重度**：🔴

文档明确写了种子数据 `username=joney, password=123456 (bcrypt)`。这个默认密码硬编码在 `seed.py` 中。如果部署到生产环境时忘记改密码，后果很严重。

**推荐答案**：
- `seed.py` 应该从环境变量读取默认 admin 密码：`os.getenv("ADMIN_DEFAULT_PASSWORD", "123456")`
- 文档加一句："生产部署前必须修改默认密码"
- admin 首次登录后**强制修改密码**（在 §4.3 的 `PUT /api/admin/profile` 基础上，增加首次登录标记）

> ⚠️ **需确认**：是否需要 admin 首次登录强制改密码的功能？如果初版不做，至少有环境变量覆盖作为底线。

---

### Q28/总：测试策略——"联调 + 测试 0.5h"真的够吗？
**类型**：开发计划 | **来源**：§七 开发计划 | **严重度**：🟡

阶段 9 是"联调 + 测试，估时 0.5h"。对于一个认证服务（涉及登录、JWT、权限校验、CRUD、iframe 通信），0.5h 的测试时间明显不足。而且文档没有提到：
- 单元测试
- 集成测试
- auth verify 的边界条件测试（过期 token、伪造 token、篡改 role）

**推荐答案**：不要试图在 0.5h 内完成所有测试。初版优先级：
1. 后端核心路径的 pytest 单元测试：`auth.create_token` / `auth.verify_token` / `user CRUD` — **2h**
2. 手动端到端验证：iframe postMessage 流程 + admin 管理流程 — **0.5h**
3. 安全冒烟测试：过期 token / 伪造 token / role 越权 — **0.5h**
总测试时间调整为 **3h**。

---

### Q29/总：没有定义 Admin 的 CRUD——admin 怎么创建第二个管理员？
**类型**：遗漏 | **来源**：§4.3 API 设计 | **严重度**：🟡

当前 Admin 端点只有 `login` / `profile` (GET+PUT)。没有创建、列表、删除 admin 的 API。`seed.py` 只能创建一个默认 admin。如果需要一个团队共享管理后台，需要多个 admin 账号。

**推荐答案**：取决于设计意图：
- 如果**永远只有一个 admin**（单人运维），当前设计 OK，但写入文档说明"单 admin 是刻意设计"
- 如果需要多 admin，增加 `POST /api/admin/register`（仅已有 admin 可调用）

> ⚠️ **需确认**：是否需要多 admin？

---

## 汇总

### 统计

| 严重度 | 数量 | 涉及章节 |
|--------|------|----------|
| 🔴 阻塞级 | 11 | Q2, Q4, Q11, Q13, Q14, Q18, Q19, Q20, Q24, Q27 |
| 🟡 重要 | 13 | Q1, Q3, Q5, Q6, Q7, Q9, Q15, Q16, Q23, Q25, Q26, Q28, Q29 |
| 🟢 建议 | 5 | Q8, Q10, Q12, Q17, Q21, Q22 |

### 最重要的事情（如果不做可能要返工）

1. **Token 撤销机制**（Q6 + Q13 + Q18）：`verify` 时必须查数据库确认用户状态
2. **postMessage origin 校验**（Q20）：`'*'` 不能用，必须实现白名单
3. **Rate limiting**（Q24）：登录端点没有频率限制 = 可以被暴力破解
4. **默认 admin 密码**（Q27）：环境变量覆盖，避免生产事故
5. **permissions 表的真实用途**（Q11）：如果不知道它干什么，就不要建
6. **统一错误格式**（Q15）：前后端约定，早定早省心
7. **安全措施章节**（Q24）：需要补充一个完整的安全方案

### 需要你确认的问题汇总

| 编号 | 问题 |
|------|------|
| Q1 | 两个场景未来是否可能拆分为独立服务？ |
| Q2 | auth-unify 的部署环境：内网隔离还是公网可达？ |
| Q4 | 宿主系统是否需要在用户登录失败时做出反应？ |
| Q5 | 确认永远单实例 + 低并发（SQLite 的前提）？ |
| Q6 | 是否需要 token 撤销能力？ |
| Q11 | `permissions` 表的真实用途？ |
| Q18 | 是否需要单独撤销某个 token（而非禁用用户）？ |
| Q27 | 是否需要 admin 首次登录强制改密码？ |
| Q29 | 是否需要多 admin 账号？ |

---

## 推荐行动

1. **先回答 9 个确认项**（上面表格），然后我可以更新设计文档
2. **补充安全章节**：rate limiting + CORS + HTTPS + 输入校验
3. **补全错误处理**：统一错误格式 + iframe 失败消息 + token 过期处理
4. **调整开发计划**：测试时间从 0.5h 调整到 3h

---

*Grill-Me 审阅完成。共享理解尚未达成——以上 9 个问题等你确认后，我可以更新原设计文档。*
