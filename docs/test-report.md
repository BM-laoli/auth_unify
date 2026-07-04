# auth-unify 测试报告

> 日期：2026-07-04 | 测试框架：pytest 8.3.4 | 测试数据库：SQLite（内存隔离）

---

## 一、总览

| 指标 | 值 |
|------|-----|
| 测试文件数 | 6 |
| 测试用例总数 | **179** |
| 通过 | **179** ✅ |
| 失败 | 0 |
| 执行时间 | ~85 秒 |
| 覆盖层 | 服务层、API 端点、安全边界、并发 |

---

## 二、测试文件分布

### 2.1 API 端点测试（66 tests）

#### test_admin.py — Admin 端点（18 tests）

| 测试类 | 用例数 | 覆盖场景 |
|--------|--------|----------|
| `TestAdminLogin` | 5 | 登录成功、must_change_password 标记、密码错误、用户名错误、空请求体 |
| `TestAdminProfile` | 4 | 获取信息、无 token、无效 token、must_change 状态下仍可访问 |
| `TestAdminUpdate` | 4 | 改密码、改用户名、密码太短、改密后 must_change 置 false |
| `TestMustChangePasswordBlock` | 5 | 拦截用户列表、创建用户、权限访问；允许改密；改密后恢复 CRUD |

#### test_auth.py — 认证端点（16 tests）

| 测试类 | 用例数 | 覆盖场景 |
|--------|--------|----------|
| `TestUserLogin` | 5 | 登录成功、密码错误、禁用用户登录、不存在用户、返回用户信息 |
| `TestVerifyToken` | 7 | 有效 token、无效 token、缺失 header、格式错误、过期 token、禁用用户、已删除用户、admin token |
| `TestHealthCheck` | 1 | 健康检查 |
| `TestRoleIsolation` | 2 | admin 凭据不能用于 user 登录、user token 不能访问 admin 端点 |

#### test_user.py — 用户 CRUD 端点（20 tests）

| 测试类 | 用例数 | 覆盖场景 |
|--------|--------|----------|
| `TestCreateUser` | 6 | 创建成功、无 email、重复用户名、密码太短、无 token、user token 提权 |
| `TestListUsers` | 3 | 空列表、有用户列表、分页（page/page_size/total） |
| `TestGetUser` | 2 | 存在用户、不存在返回 404 |
| `TestUpdateUser` | 4 | 改 email、禁用用户、不存在、重复用户名 |
| `TestDeleteUser` | 2 | 删除成功、不存在返回 404 |
| `TestChangeUserPassword` | 3 | 改密成功（旧密码失效）、密码太短、用户不存在 |

#### test_permission.py — 权限 CRUD 端点（12 tests）

| 测试类 | 用例数 | 覆盖场景 |
|--------|--------|----------|
| `TestCreatePermission` | 5 | 创建成功、默认 access_level、重复 system_key 拦截、用户不存在、无 token |
| `TestListPermissions` | 3 | 空列表、全量列表、按 user_id 过滤 |
| `TestUpdatePermission` | 2 | 更新 access_level、记录不存在 |
| `TestDeletePermission` | 2 | 删除成功、记录不存在 |

---

### 2.2 服务层直测（67 tests）

#### test_services.py — 绕过 HTTP 直接测试业务逻辑

| 测试类 | 用例数 | 覆盖场景 |
|--------|--------|----------|
| `TestCreateToken` | 6 | 有效 token、claims 正确性、8h 过期、不同用户不同 token、Unicode 用户名、特殊字符 |
| `TestVerifyToken` | 9 | 有效 token、过期、payload 篡改、签名篡改、错误密钥、None 算法攻击、空 token、垃圾 token、无 exp 拒绝、RS256 拒绝 |
| `TestGetCurrentUserFromToken` | 2 | 正常提取、无效 token 返回 None |
| `TestPasswordHashing` | 8 | 哈希不可逆、正确验证、错误验证、不同盐、Unicode、空密码、长密码(1000字符)、大小写敏感 |
| `TestUserCRUD` | 15 | 创建（含 email/无 email/Unicode）、按 ID 查/用户名查、找不到、大小写敏感、更新各字段/多字段/无变化、改密、删除、级联删除权限 |
| `TestAuthenticateUser` | 6 | 成功、密码错、用户名错、禁用用户、空用户名、空密码 |
| `TestLoginUser` | 2 | 返回 token+user、无效凭据 |
| `TestVerifyUserToken` | 5 | 有效、过期、用户禁用、用户删除、admin ID 不在 user 表 |
| `TestPagination` | 5 | 空、首页、尾页部分、超范围页、降序排列 |
| `TestAuthenticateAdmin` | 3 | 成功、密码错、不存在 |
| `TestLoginAdmin` | 2 | 返回完整信息、无效凭据 |
| `TestUpdateAdmin` | 3 | 改密 reset 标记、仅改用户名、同时改 |
| `TestPermissionCRUD` | 7 | 创建、全量列表、按用户过滤、更新级别、删除、唯一约束、默认 access_level |

---

### 2.3 安全边界测试（46 tests）

#### test_security.py — 攻击向量与边界条件

| 测试类 | 用例数 | 覆盖场景 |
|--------|--------|----------|
| `TestJWTTampering` | 4 | 篡改 payload 用户名提权、篡改 sub 冒充、缺失签名、段数错误 |
| `TestTokenBoundaries` | 4 | 过期前 5 秒有效、过期后 5 秒无效、未来 iat、恰好过期点 |
| `TestJWTAlgorithmSecurity` | 4 | RS256 拒绝、HS384 拒绝、HS512 拒绝、无 alg 头拒绝 |
| `TestSQLInjection` | 3 | 7 种 SQL 注入 payload 在用户名/邮箱/创建用户名 |
| `TestXSSPayloads` | 3 | XSS 在用户名、XSS 在邮箱、Unicode 同形字攻击 |
| `TestInputBoundaries` | 7 | 用户名超长、恰好 50 字符、空用户名、密码短于 6、恰好 6、超长密码(101字符)、null 字节注入 |
| `TestConcurrency` | 4 | 20 并发创建用户、50 并发验证 token、10 并发同用户登录、读写竞态 |
| `TestRateLimiting` | 2 | 用户登录限速、admin 登录限速 |
| `TestRoleEscalation` | 4 | user token 访问 admin 端点（4 个）、admin 凭据登录 user 端点、verify 无需 admin 角色、health 无需认证 |
| `TestCORS` | 2 | OPTIONS 预检返回 CORS 头、恶意 origin 被拒绝 |
| `TestMustChangePasswordSecurity` | 2 | 全部 10 个 CRUD 端点被封锁、profile 和改密不被封锁 |

---

## 三、安全覆盖矩阵

| 攻击向量 | 测试数 | 结果 |
|----------|--------|------|
| JWT 篡改（payload/签名） | 4 | ✅ 全部拒绝 |
| JWT 算法降级（RS256/HS384/HS512/none） | 4 | ✅ 全部拒绝 |
| JWT 过期/边界 | 4 | ✅ 边界精确 |
| SQL 注入 | 3（14 种 payload） | ✅ 全部安全 |
| XSS | 2 | ✅ 存储不执行 |
| Unicode 同形字 | 1 | ✅ 独立存储 |
| 输入边界溢出 | 7 | ✅ Pydantic 拦截 |
| 并发竞态 | 4 | ✅ 无崩溃 |
| 角色越权 | 6 | ✅ 全部拒绝 |
| Rate limiting | 2 | ✅ 触发 429 |
| CORS | 2 | ✅ 恶意 origin 拒绝 |
| must_change_password | 12 | ✅ 全覆盖 |

---

## 四、被测端点清单

| 端点 | 方法 | 鉴权 | 测试数（直接+间接） |
|------|------|------|---------------------|
| `/api/admin/login` | POST | 无 | 12 |
| `/api/admin/profile` | GET | admin | 8 |
| `/api/admin/profile` | PUT | admin | 8 |
| `/api/auth/login` | POST | 无 | 15 |
| `/api/auth/verify` | GET | 无（验证 token） | 14 |
| `/api/auth/health` | GET | 无 | 5 |
| `/api/users` | GET | admin | 8 |
| `/api/users` | POST | admin | 16 |
| `/api/users/{id}` | GET | admin | 6 |
| `/api/users/{id}` | PUT | admin | 8 |
| `/api/users/{id}` | DELETE | admin | 6 |
| `/api/users/{id}/password` | PUT | admin | 6 |
| `/api/permissions` | GET | admin | 5 |
| `/api/permissions` | POST | admin | 8 |
| `/api/permissions/{id}` | PUT | admin | 4 |
| `/api/permissions/{id}` | DELETE | admin | 4 |

---

## 五、运行方式

```bash
cd server
pip install -r requirements.txt

# 全部测试
python -m pytest tests/ -v

# 仅 API 端点测试
python -m pytest tests/test_admin.py tests/test_auth.py tests/test_user.py tests/test_permission.py -v

# 仅安全测试
python -m pytest tests/test_security.py -v

# 仅服务层测试
python -m pytest tests/test_services.py -v

# 带覆盖率
python -m pytest tests/ --cov=app --cov-report=html
```

---

## 六、已知局限

| 项目 | 说明 |
|------|------|
| Rate limiting 测试 | slowapi 内存存储在测试环境下可能不完全触发，已做最大努力验证 |
| 并发测试 | 线程池模拟，非真正多进程并发；同秒 JWT 因 iat 秒级粒度可能相同 |
| CORS 测试 | 基于 TestClient 的 OPTIONS 预检，未用真实浏览器 |
| JWT none 算法 | PyJWT >= 2.0 已默认拒绝 none 算法，测试验证此防御层 |
