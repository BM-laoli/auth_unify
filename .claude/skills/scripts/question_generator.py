#!/usr/bin/env python3
"""
问题生成器 —— 将决策树转化为拷打式问题队列。

输入：决策树 JSON（来自 decision_tree_extractor.py 的输出，或 stdin）
输出：按深度优先排列的问题列表，每题附带推荐答案

拷打风格：
  - 不用"你怎么看？"，用"给出三个理由证明 X 比 Y 好"
  - 模糊词要逼出具体数字："高性能 → QPS 目标？P99 延迟上限？"
  - 隐式决策要被挑明："你说用 Redis，为什么不是 Memcached？"
  - 依赖关系要被拷问："如果 X 不可用，你的方案还能成立吗？"

Usage:
  python decision_tree_extractor.py plan.md | python question_generator.py
  python question_generator.py tree.json
  python question_generator.py --stdin
"""

import sys
import json
import re


# ── Question templates per decision type ──────────────────────────────────

QUESTION_TEMPLATES = {
    "explicit": [
        {
            "template": "关于「{raw_text}」——你选哪个方案？列出至少 2 个备选，并给出选择理由。",
            "tone": "direct",
        },
        {
            "template": "「{raw_text}」这个决策的前置条件是什么？如果前置条件不成立，你打算怎么办？",
            "tone": "challenge",
        },
        {
            "template": "「{raw_text}」——有人反对这个选择吗？反对的理由可能是什么？你怎么反驳？",
            "tone": "adversarial",
        },
        {
            "template": "「{raw_text}」——这个决策的失败模式是什么？最坏情况下会怎样？",
            "tone": "risk",
        },
    ],

    "problem": [
        {
            "template": "你提到「{raw_text}」。这个问题到底有多严重？用数据说话，别用形容词。",
            "tone": "direct",
        },
        {
            "template": "「{raw_text}」——这个问题如果不解决，最坏的后果是什么？你有过真实案例吗？",
            "tone": "risk",
        },
    ],

    "risk": [
        {
            "template": "你识别了风险「{raw_text}」。概率多大？影响多大？你做了什么来缓解？够吗？",
            "tone": "direct",
        },
        {
            "template": "「{raw_text}」——如果这个风险真的发生了，你多久能发现？多久能恢复？",
            "tone": "operational",
        },
    ],

    "conditional": [
        {
            "template": "「{raw_text}」——这个假设成立的概率有多大？你验证过吗？怎么验证的？",
            "tone": "challenge",
        },
        {
            "template": "如果「{raw_text}」不成立，你的方案哪些部分会崩塌？有没有 Plan B？",
            "tone": "risk",
        },
    ],

    "tech_choice": [
        {
            "template": "你说用「{raw_text}」。为什么是它而不是它的主要竞品？给出 3 个具体理由。",
            "tone": "direct",
        },
        {
            "template": "「{raw_text}」最让你担心的坑是什么？你踩过吗？团队有人熟悉吗？",
            "tone": "risk",
        },
        {
            "template": "「{raw_text}」在你的场景下不够用的那一天，你怎么迁移？迁移成本多大？",
            "tone": "future",
        },
        {
            "template": "选「{raw_text}」是你自己决定的还是团队共识？有没有人提出过异议？",
            "tone": "process",
        },
    ],

    "arch_choice": [
        {
            "template": "「{raw_text}」这个架构决策的依据是什么？你排除了哪些方案？为什么？",
            "tone": "direct",
        },
        {
            "template": "「{raw_text}」架构在什么规模下会撑不住？你的下一步演化路径是什么？",
            "tone": "future",
        },
    ],

    "deploy_choice": [
        {
            "template": "部署方案「{raw_text}」——回滚一次要多久？有没有对回滚做过演练？",
            "tone": "operational",
        },
        {
            "template": "「{raw_text}」——如果部署过程中出问题，你的止损流程是什么？",
            "tone": "risk",
        },
    ],

    "vague_quality": [
        {
            "template": "你说「{raw_text}」。具体数字是多少？没有数字就是没有目标。给出可衡量的指标。",
            "tone": "direct",
        },
        {
            "template": "「{raw_text}」——什么时候算达标？什么时候算失败？划一条明确的线。",
            "tone": "challenge",
        },
        {
            "template": "「{raw_text}」——你打算怎么测量它？用什么工具？什么频率？谁来看？",
            "tone": "operational",
        },
    ],

    "vague_action": [
        {
            "template": "你说要「{raw_text}」。具体怎么做？第一步是什么？谁来做？什么时候做完？",
            "tone": "direct",
        },
        {
            "template": "「{raw_text}」——如果没做到，后果是什么？谁来负责？有问责机制吗？",
            "tone": "accountability",
        },
    ],

    "deferred": [
        {
            "template": "你打算「后续再 {raw_text}」。什么是'后续'？给一个具体的触发条件或截止日期。",
            "tone": "direct",
        },
        {
            "template": "「{raw_text}」推迟到后面，万一忘了怎么办？有没有 tracking issue？谁负责跟进？",
            "tone": "accountability",
        },
    ],

    "context_dependent": [
        {
            "template": "你说「{raw_text}」。具体是什么情况走哪条路？别用'看情况'糊弄过去，写出决策矩阵。",
            "tone": "direct",
        },
        {
            "template": "「{raw_text}」——有没有明确的阈值？什么条件下切换方案？谁来喊停？",
            "tone": "operational",
        },
    ],
}


def generate_recommendation(decision: dict, q: dict) -> str:
    """为每个问题生成推荐答案（基于常见最佳实践的启发式回答）"""
    dtype = decision["type"]
    raw = decision["raw_text"]

    recommendations = {
        "explicit": "建议选择业界最成熟、团队最熟悉的方案，优先考虑维护成本和社区活跃度，其次才是性能。做决策时明确写下 trade-off 和决策日期。",
        "problem": "用具体数据描述问题的严重程度和影响范围。如果拿不出数据，先花时间测量再回来做决策。",
        "risk": "对每个风险分配概率（高/中/低）和影响（高/中/低），只对高概率+高影响的风险做主动缓解，其他的做好监控和告警即可。",
        "conditional": "假设不成立的概率如果 >20%，必须有 Plan B。Plan B 不需要是完整的备用方案，但至少要知道'如果不行我们往哪个方向跑'。",
        "tech_choice": "建议选择团队已有经验的、社区活跃的、文档完善的技术。在没有压倒性理由的情况下，不引入新的技术栈。如果必须引入，需要明确谁负责 ramp-up 和技术债务。",
        "arch_choice": "好的架构决策记录（ADR）应该包含：背景、决策内容、后果（正面的和负面的）、被排除的方案及原因。写下来，别只放在脑子里。",
        "deploy_choice": "部署方案必须包含：回滚步骤、回滚时间、回滚触发条件。没有演练过的回滚方案等于没有方案。",
        "vague_quality": "用 SMART 原则重写：Specific（具体）、Measurable（可衡量）、Achievable（可达）、Relevant（相关）、Time-bound（有时限）。没有数字 = 没有目标。",
        "vague_action": "每个行动项必须包含：负责人、截止日期、验收标准。缺一不可。",
        "deferred": "不要只说'后续'。要么现在决定不做了（明确记录原因），要么给一个具体的触发条件（'当 X 达到 Y 时开始做 Z'）。",
        "context_dependent": "画出决策矩阵：行是场景，列是方案。每个格子填'可行'或'不可行'。模棱两可的格子就是你需要进一步调研的地方。",
    }

    return recommendations.get(dtype, "明确回答，不要回避。如果你不确定，说出来，然后给出你打算搞清楚的时间。")


def pick_best_template(decision: dict) -> dict:
    """根据决策类型和上下文选择最合适的拷问模板"""
    dtype = decision["type"]
    templates = QUESTION_TEMPLATES.get(dtype, QUESTION_TEMPLATES["explicit"])

    # 根据置信度选择不同风格：置信度低 → 更直接；置信度高 → 更 adversarial
    confidence = decision.get("confidence", 0.5)

    if confidence < 0.5:
        # 低置信度 → 先确认是否存在这个决策
        preferred_tones = ["direct"]
    else:
        # 高置信度 → 可以用更具挑战性的问题
        preferred_tones = ["direct", "challenge", "risk", "adversarial"]

    for tone in preferred_tones:
        for t in templates:
            if t["tone"] == tone:
                return t

    return templates[0]


def generate_questions(tree: dict) -> dict:
    """将决策树转化为问题队列"""
    if tree.get("error"):
        return tree

    questions = []
    total = tree.get("total_decisions", 0)

    # 遍历每个分支（深度优先）
    root = tree.get("root", {})
    branches = root.get("children", [])

    q_index = 0
    for branch in branches:
        branch_decisions = branch.get("decisions", [])

        for decision in branch_decisions:
            q_index += 1
            best_q = pick_best_template(decision)
            question_text = best_q["template"].format(raw_text=decision["raw_text"])
            recommendation = generate_recommendation(decision, best_q)

            questions.append({
                "index": q_index,
                "total": total,
                "id": decision["id"],
                "branch": branch["title"],
                "type": decision["type"],
                "raw_text": decision["raw_text"],
                "confidence": decision["confidence"],
                "question": question_text,
                "recommended_answer": recommendation,
                "tone": best_q["tone"],
            })

    return {
        "total_questions": len(questions),
        "by_branch": {b["title"]: sum(1 for q in questions if q["branch"] == b["title"]) for b in branches},
        "by_type": tree.get("by_type", {}),
        "questions": questions,
    }


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--stdin":
        raw = sys.stdin.read()
    elif len(sys.argv) > 1:
        with open(sys.argv[1], "r", encoding="utf-8") as f:
            raw = f.read()
    else:
        raw = sys.stdin.read()

    try:
        tree = json.loads(raw)
    except json.JSONDecodeError as e:
        print(json.dumps({"error": f"JSON 解析失败: {e}"}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)

    result = generate_questions(tree)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()