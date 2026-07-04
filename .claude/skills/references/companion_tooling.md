# Grill Me — Companion Tooling

> 三个 Python 脚本的协作关系和使用说明。

## 工具链概览

```
方案文本 (plan.md)
    │
    ▼
┌─────────────────────────────┐
│ decision_tree_extractor.py  │  提取：找出所有决策点
└─────────────────────────────┘
    │  JSON 决策树
    ▼
┌─────────────────────────────┐
│ question_generator.py       │  转化：决策点 → 拷打问题
└─────────────────────────────┘
    │  JSON 问题队列
    ▼
┌─────────────────────────────┐
│ grill_session_tracker.py    │  执行：一问一答，追踪进度
└─────────────────────────────┘
    │  会话状态文件
    ▼
  拷打完成 / 决策锁定
```

## 三步工作流

### Step 1: 提取决策树

```bash
# 从方案文件提取
python scripts/decision_tree_extractor.py docs/my-plan.md > /tmp/decision_tree.json

# 或从 stdin
cat docs/my-plan.md | python scripts/decision_tree_extractor.py > /tmp/decision_tree.json

# 或直接在对话中传入方案文本
echo "我们要做一个用户认证系统。应该用 JWT，数据库用 PostgreSQL..." | \
  python scripts/decision_tree_extractor.py
```

输出为 JSON 决策树，包含：
- `root.children[]` — 按章节分组的决策分支
- 每个决策点有 `id`, `type`, `raw_text`, `confidence`
- `by_type` — 按类型统计（explicit / implicit / vague）

### Step 2: 生成问题

```bash
python scripts/question_generator.py /tmp/decision_tree.json > /tmp/questions.json
```

输出为 JSON 问题队列，包含：
- `questions[]` — 按深度优先排列的问题列表
- 每题有 `question`（拷打式问题）+ `recommended_answer`（推荐答案）
- `tone` 标记问题风格：direct / challenge / risk / operational / adversarial / accountability / future / process

### Step 3: 执行拷打会话

```bash
# 创建会话
python scripts/grill_session_tracker.py --action start \
  --questions /tmp/questions.json
# → 返回 session_id

# 获取下一个问题
python scripts/grill_session_tracker.py --action next \
  --session-id <session_id>

# 记录答案
python scripts/grill_session_tracker.py --action answer \
  --session-id <session_id> \
  --question-id d3 \
  --answer "选择 Redis 而不是 Memcached，因为：(1) 需要持久化 (2) 团队更熟悉 (3) 支持更多数据结构"

# 查看进度
python scripts/grill_session_tracker.py --action status \
  --session-id <session_id>

# 查看最终总结
python scripts/grill_session_tracker.py --action summary \
  --session-id <session_id>
```

## 在 Claude Code 中的使用

当用户输入 `/grill-me <方案文本或文件路径>` 时，Claude 会自动：

1. 运行 extractor → 得到决策树
2. 运行 generator → 得到问题队列
3. 运行 `session start` → 创建会话
4. 逐题提问（每题一问，深度优先）
5. 每收到答案后运行 `session answer` 记录
6. 全部回答完毕后运行 `session summary` → 输出锁定的决策

## 决策类型说明

| Type | 含义 | 拷打策略 |
|---|---|---|
| `explicit` | 显式决策（"应该用XX"） | 逼出备选方案和选择理由 |
| `problem` | 描述的问题 | 逼出数据支撑和严重程度 |
| `risk` | 识别的风险 | 逼出概率、影响、缓解措施 |
| `conditional` | 条件假设 | 逼出假设验证和 Plan B |
| `tech_choice` | 隐式技术选型 | 逼出竞品对比和迁移成本 |
| `arch_choice` | 架构决策 | 逼出 ADR 和规模上限 |
| `deploy_choice` | 部署方案 | 逼出回滚方案和止损流程 |
| `vague_quality` | 模糊质量目标 | 逼出具体数字和测量方法 |
| `vague_action` | 模糊行动项 | 逼出负责人、截止日期、验收标准 |
| `deferred` | 延迟决策 | 逼出触发条件和跟进机制 |
| `context_dependent` | 看情况 | 逼出决策矩阵和切换阈值 |

## 会话文件位置

默认存储在 `.claude/skills/sessions/` 目录下。可通过环境变量覆盖：

```bash
export GRILL_SESSION_DIR=/tmp/grill-sessions
```

## 会话 ID 传递

Claude Code 每个 turn 是无状态的，会话 ID 通过对话上下文传递。Claude 需要在每轮对话中记住 session_id，并在调用 tracker 时传入。