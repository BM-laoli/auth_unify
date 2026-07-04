#!/usr/bin/env python3
"""
决策树提取器 —— 从方案文本中提取所有决策分支。

输入：方案文本（文件路径 或 stdin）
输出：JSON 决策树

拷打原则：
  - 每个 "应该"、"可以"、"或者" 都是决策点
  - 每个被当作事实陈述的技术选型（"用 Redis"）也是决策
  - 每个模糊描述（"高性能"、"可扩展"）都是待拷问的靶子
  - 每个没说清楚的依赖关系都要挖出来

Usage:
  python decision_tree_extractor.py <plan_file>
  python decision_tree_extractor.py --stdin
  cat plan.md | python decision_tree_extractor.py
"""

import sys
import json
import re
import os
from pathlib import Path


# ── Markers that signal a decision ────────────────────────────────────────

# 显式决策关键词
EXPLICIT_DECISION_PATTERNS = [
    (r"(?:应该|应当|要|需要)\s*(?:用|使用|采用|选择|做|搞)(.+?)(?:[，。；\n]|$)", "explicit"),
    (r"(?:两种|多种|几个|几个)\s*(?:方案|选择|选项|路线|做法)[：:]?(.+?)(?:[。；\n]|$)", "explicit"),
    (r"(?:要么|或者|还是)\s*(.+?)(?:[，。；\n]|$)", "explicit"),
    (r"(?:[Aa]|[Bb]|[Cc])\s*[\.\)、]?\s*(?:方案|选项|路线)[：:]?\s*(.+)", "explicit"),
    (r"(?:权衡|取舍|trade.off)\s*[：:]?\s*(.+?)(?:[。；\n]|$)", "explicit"),
    (r"(?:问题|难题|挑战)\s*(?:是|在于)[：:]?\s*(.+?)(?:[。；\n]|$)", "problem"),
    (r"(?:风险|隐患|危险)\s*(?:是|在于)[：:]?\s*(.+?)(?:[。；\n]|$)", "risk"),
    (r"(?:如果|假如|假设|倘若)\s*(.+?)(?:[，,]\s*(?:那么|就|则)(.+?))?(?:[。；\n]|$)", "conditional"),
]

# 隐式决策模式 —— 被当作事实的技术选型
IMPLICIT_DECISION_PATTERNS = [
    (r"(?:用|使用|采用|基于|借助|通过)\s*([A-Z][a-zA-Z0-9\+\-\.]*(?:\s*[a-zA-Z0-9\+\-\.])*)", "tech_choice"),
    (r"(?:数据库|缓存|队列|网关|代理|框架|库|语言|平台)\s*(?:用|是|选|选择)\s*(.+?)(?:[，。；\n]|$)", "tech_choice"),
    (r"(?:架构|模式|设计)\s*(?:用|是|采用|选择)\s*(.+?)(?:[，。；\n]|$)", "arch_choice"),
    (r"(?:部署|发布|上线)\s*(?:到|在|用)\s*(.+?)(?:[，。；\n]|$)", "deploy_choice"),
]

# 模糊地带 —— 需要具体化的描述
VAGUE_PATTERNS = [
    (r"(?:高性能|高并发|低延迟|可扩展|可维护|容错|弹性|安全|可靠|稳定)", "vague_quality"),
    (r"(?:尽量|尽可能|最大化|最小化|优化|提升|改善)\s*(.+?)(?:[，。；\n]|$)", "vague_action"),
    (r"(?:后续|以后|将来|未来|之后)\s*(?:再|会|可以)\s*(.+?)(?:[，。；\n]|$)", "deferred"),
    (r"(?:根据|视|取决于|看)\s*(?:情况|需求|场景|实际)\s*(?:而定|来定|决定)?", "context_dependent"),
]


def split_sections(text: str) -> list[dict]:
    """按标题层级切分文本，识别章节结构"""
    sections = []
    heading_pattern = re.compile(r'^(#{1,6})\s+(.+)$', re.MULTILINE)
    matches = list(heading_pattern.finditer(text))

    if not matches:
        sections.append({"level": 0, "title": "全文", "content": text.strip(), "start": 0, "end": len(text)})
        return sections

    for i, m in enumerate(matches):
        level = len(m.group(1))
        title = m.group(2).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        content = text[start:end].strip()
        sections.append({"level": level, "title": title, "content": content, "start": start, "end": end})

    if matches and matches[0].start() > 0:
        intro_content = text[:matches[0].start()].strip()
        if intro_content:
            sections.insert(0, {"level": 0, "title": "导言", "content": intro_content, "start": 0, "end": matches[0].start()})

    return sections


def find_decisions_in_text(text: str, section_title: str = "", section_level: int = 0) -> list[dict]:
    """从一段文本中提取所有决策点"""
    decisions = []
    counter = [0]

    def make_id():
        counter[0] += 1
        return f"d{counter[0]}"

    for pattern, dtype in EXPLICIT_DECISION_PATTERNS:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            captured = m.group(1).strip() if m.lastindex and m.lastindex >= 1 else m.group(0).strip()
            captured = re.sub(r'\s+', ' ', captured).strip('，。；：:、 ')
            if len(captured) < 3:
                continue
            decisions.append({
                "id": make_id(),
                "type": dtype,
                "raw_text": captured,
                "source_section": section_title,
                "section_level": section_level,
                "confidence": 0.8 if dtype in ("explicit", "problem") else 0.6,
            })

    for pattern, dtype in IMPLICIT_DECISION_PATTERNS:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            captured = m.group(1).strip() if m.lastindex and m.lastindex >= 1 else m.group(0).strip()
            captured = re.sub(r'\s+', ' ', captured).strip('，。；：:、 ')
            if len(captured) < 2:
                continue
            if captured in ("该", "这个", "那个", "一个", "某个"):
                continue
            decisions.append({
                "id": make_id(),
                "type": dtype,
                "raw_text": captured,
                "source_section": section_title,
                "section_level": section_level,
                "confidence": 0.5,
            })

    for pattern, dtype in VAGUE_PATTERNS:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            captured = m.group(1).strip() if m.lastindex and m.lastindex >= 1 else m.group(0).strip()
            captured = re.sub(r'\s+', ' ', captured).strip('，。；：:、 ')
            if len(captured) < 2:
                continue
            decisions.append({
                "id": make_id(),
                "type": dtype,
                "raw_text": captured,
                "source_section": section_title,
                "section_level": section_level,
                "confidence": 0.4,
            })

    return decisions


def build_tree(decisions: list[dict], sections: list[dict]) -> dict:
    """将扁平的决策列表组织成树状结构"""
    if not decisions:
        return {
            "root": {
                "id": "root",
                "title": "方案决策树",
                "description": "未发现明确的决策点。请提供更详细的方案。",
                "children": [],
                "decisions": [],
            },
            "sections": [],
            "total_decisions": 0,
            "decision_ids": [],
        }

    by_section: dict[str, list[dict]] = {}
    for d in decisions:
        key = d["source_section"]
        by_section.setdefault(key, []).append(d)

    tree_nodes = []
    decision_ids = []

    for section in sections:
        section_decisions = by_section.get(section["title"], [])
        if not section_decisions:
            continue

        explicit_ds = [d for d in section_decisions if d["type"] in ("explicit", "problem", "risk", "conditional")]
        implicit_ds = [d for d in section_decisions if d["type"] in ("tech_choice", "arch_choice", "deploy_choice")]
        vague_ds = [d for d in section_decisions if d["type"] in ("vague_quality", "vague_action", "deferred", "context_dependent")]

        ordered = explicit_ds + implicit_ds + vague_ds

        node = {
            "id": f"branch_{re.sub(r'[^a-zA-Z0-9一-鿿]', '_', section['title'])[:40]}",
            "title": section["title"],
            "level": section["level"],
            "decisions": ordered,
            "decision_count": len(ordered),
        }
        tree_nodes.append(node)
        decision_ids.extend(d["id"] for d in ordered)

    root = {
        "id": "root",
        "title": "方案决策树",
        "description": f"从方案中提取了 {len(decisions)} 个决策点，分布在 {len(tree_nodes)} 个分支中",
        "children": tree_nodes,
        "decisions": [],
    }

    return {
        "root": root,
        "sections": [s["title"] for s in sections if s["title"] in by_section],
        "total_decisions": len(decisions),
        "decision_ids": decision_ids,
        "by_type": {
            "explicit": len([d for d in decisions if d["type"] in ("explicit", "problem", "risk", "conditional")]),
            "implicit": len([d for d in decisions if d["type"] in ("tech_choice", "arch_choice", "deploy_choice")]),
            "vague": len([d for d in decisions if d["type"] in ("vague_quality", "vague_action", "deferred", "context_dependent")]),
        },
    }


_global_counter = [0]

def _make_global_id() -> str:
    _global_counter[0] += 1
    return f"d{_global_counter[0]}"


def extract(input_text: str) -> dict:
    """完整的提取流程"""
    _global_counter[0] = 0
    sections = split_sections(input_text)
    all_decisions = []
    for section in sections:
        decisions = find_decisions_in_text(section["content"], section["title"], section["level"])
        # 重新分配全局唯一 ID
        for d in decisions:
            d["id"] = _make_global_id()
        all_decisions.extend(decisions)

    # 去重：相同 raw_text 只保留置信度最高的
    seen = {}
    unique = []
    for d in all_decisions:
        key = d["raw_text"].lower().strip()
        if key not in seen or d["confidence"] > seen[key]["confidence"]:
            if key in seen:
                unique.remove(seen[key])
            seen[key] = d
            unique.append(d)

    tree = build_tree(unique, sections)
    return tree


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--stdin":
        text = sys.stdin.read()
    elif len(sys.argv) > 1:
        filepath = sys.argv[1]
        if not os.path.exists(filepath):
            print(json.dumps({"error": f"文件不存在: {filepath}"}, ensure_ascii=False), file=sys.stderr)
            sys.exit(1)
        with open(filepath, "r", encoding="utf-8") as f:
            text = f.read()
    else:
        text = sys.stdin.read()

    if not text.strip():
        print(json.dumps({"error": "输入为空，请提供方案文本"}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)

    result = extract(text)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()