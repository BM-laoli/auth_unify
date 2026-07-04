#!/usr/bin/env python3
"""
拷打会话追踪器 —— 管理 interview 会话状态。

每一个会话是一个 JSON 文件，记录了：
  - 所有待拷问的问题
  - 已回答的问题和答案
  - 当前进度
  - 锁定的决策

Actions:
  start    -- 创建新会话，写入问题列表
  next     -- 返回下一个未回答的问题
  answer   -- 记录一个问题的答案
  status   -- 显示当前进度
  summary  -- 输出所有已锁定的决策
  reset    -- 删除当前会话，重新开始

Usage:
  python grill_session_tracker.py --action start --questions questions.json --session-dir /tmp/grill-sessions
  python grill_session_tracker.py --action next --session-id xxx
  python grill_session_tracker.py --action answer --session-id xxx --question-id d5 --answer "用 Redis，因为..."
  python grill_session_tracker.py --action status --session-id xxx
  python grill_session_tracker.py --action summary --session-id xxx
"""

import sys
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_SESSION_DIR = os.path.join(os.path.dirname(__file__), "..", "sessions")


def get_session_dir() -> str:
    """获取会话存储目录，确保存在"""
    session_dir = os.environ.get("GRILL_SESSION_DIR", DEFAULT_SESSION_DIR)
    os.makedirs(session_dir, exist_ok=True)
    return session_dir


def get_session_path(session_id: str) -> str:
    return os.path.join(get_session_dir(), f"{session_id}.json")


def load_session(session_id: str) -> dict:
    path = get_session_path(session_id)
    if not os.path.exists(path):
        print(json.dumps({"error": f"会话不存在: {session_id}"}, ensure_ascii=False))
        sys.exit(1)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_session(session: dict):
    session["updated_at"] = datetime.now(timezone.utc).isoformat()
    path = get_session_path(session["session_id"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump(session, f, ensure_ascii=False, indent=2)


def action_start(questions_file: str) -> dict:
    """创建新会话"""
    if not os.path.exists(questions_file):
        return {"error": f"问题文件不存在: {questions_file}"}

    with open(questions_file, "r", encoding="utf-8") as f:
        questions_data = json.load(f)

    questions = questions_data.get("questions", [])
    if not questions:
        return {"error": "问题列表为空，无法创建会话"}

    session_id = uuid.uuid4().hex[:12]
    now = datetime.now(timezone.utc).isoformat()

    session = {
        "session_id": session_id,
        "started_at": now,
        "updated_at": now,
        "total_questions": len(questions),
        "answered_count": 0,
        "current_branch": questions[0]["branch"] if questions else None,
        "questions": questions,
        "answers": {},
        "decisions_locked": [],
        "status": "active",
    }

    save_session(session)

    return {
        "session_id": session_id,
        "session_file": get_session_path(session_id),
        "total_questions": len(questions),
        "first_question": questions[0] if questions else None,
        "branches": list(set(q["branch"] for q in questions)),
        "branches_count": len(set(q["branch"] for q in questions)),
    "message": f"会话已创建，共 {len(questions)} 个拷打问题，分布在 {len(set(q['branch'] for q in questions))} 个分支",
    }


def action_next(session_id: str) -> dict:
    """返回下一个未回答的问题"""
    session = load_session(session_id)

    for q in session["questions"]:
        if q["id"] not in session["answers"]:
            remaining = session["total_questions"] - session["answered_count"]
            return {
                "session_id": session_id,
                "current_index": q["index"],
                "total": session["total_questions"],
                "answered": session["answered_count"],
                "remaining": remaining,
                "current_branch": q["branch"],
                "question": q,
                "status": "in_progress",
            }

    # 全部回答完毕
    return {
        "session_id": session_id,
        "answered": session["answered_count"],
        "total": session["total_questions"],
        "remaining": 0,
        "status": "completed",
        "message": "所有问题已回答，共享理解已达成！",
    }


def action_answer(session_id: str, question_id: str, answer: str) -> dict:
    """记录一个答案"""
    session = load_session(session_id)

    # 查找问题
    question = None
    for q in session["questions"]:
        if q["id"] == question_id:
            question = q
            break

    if question is None:
        return {"error": f"问题不存在: {question_id}"}

    # 解析答案中的关键决策
    decision = {
        "question_id": question_id,
        "branch": question["branch"],
        "question": question["question"],
        "answer": answer,
        "answered_at": datetime.now(timezone.utc).isoformat(),
    }

    session["answers"][question_id] = decision
    session["decisions_locked"].append({
        "id": question_id,
        "branch": question["branch"],
        "raw_text": question["raw_text"],
        "decision": answer,
        "answered_at": decision["answered_at"],
    })
    session["answered_count"] = len(session["answers"])

    # 更新当前分支
    next_info = action_next(session_id)
    if next_info.get("question"):
        session["current_branch"] = next_info["question"]["branch"]

    session["status"] = "completed" if next_info.get("status") == "completed" else "active"

    save_session(session)

    return {
        "session_id": session_id,
        "question_id": question_id,
        "answered_count": session["answered_count"],
        "total": session["total_questions"],
        "remaining": session["total_questions"] - session["answered_count"],
        "next": next_info,
        "message": f"已记录 ({session['answered_count']}/{session['total_questions']})",
    }


def action_status(session_id: str) -> dict:
    """显示当前进度"""
    session = load_session(session_id)
    answered_ids = set(session["answers"].keys())

    branches_progress = {}
    for q in session["questions"]:
        branch = q["branch"]
        if branch not in branches_progress:
            branches_progress[branch] = {"total": 0, "answered": 0}
        branches_progress[branch]["total"] += 1
        if q["id"] in answered_ids:
            branches_progress[branch]["answered"] += 1

    unanswered = [q for q in session["questions"] if q["id"] not in answered_ids]

    return {
        "session_id": session_id,
        "started_at": session["started_at"],
        "updated_at": session["updated_at"],
        "status": session["status"],
        "progress": {
            "answered": session["answered_count"],
            "total": session["total_questions"],
            "percentage": round(session["answered_count"] / session["total_questions"] * 100, 1) if session["total_questions"] > 0 else 0,
        },
        "branches": branches_progress,
        "current_branch": session.get("current_branch"),
        "next_unanswered": unanswered[0]["id"] if unanswered else None,
    }


def action_summary(session_id: str) -> dict:
    """输出所有已锁定的决策 + 未回答的问题"""
    session = load_session(session_id)
    answered_ids = set(session["answers"].keys())

    locked = session.get("decisions_locked", [])
    unanswered = [q for q in session["questions"] if q["id"] not in answered_ids]

    # 按分支分组
    by_branch = {}
    for d in locked:
        branch = d["branch"]
        if branch not in by_branch:
            by_branch[branch] = []
        by_branch[branch].append(d)

    return {
        "session_id": session_id,
        "status": session["status"],
        "locked_decisions": locked,
        "locked_count": len(locked),
        "by_branch": by_branch,
        "unanswered": [
            {
                "id": q["id"],
                "branch": q["branch"],
                "question": q["question"],
                "recommended_answer": q["recommended_answer"],
            }
            for q in unanswered
        ],
        "unanswered_count": len(unanswered),
        "verdict": "共享理解已达成 ✅" if not unanswered else f"还有 {len(unanswered)} 个问题未回答，拷打继续",
    }


def action_reset(session_id: str = None) -> dict:
    """删除会话"""
    if session_id:
        path = get_session_path(session_id)
        if os.path.exists(path):
            os.remove(path)
            return {"message": f"会话 {session_id} 已删除", "session_id": session_id}
        return {"error": f"会话不存在: {session_id}"}
    else:
        # 列出所有可删除的会话
        session_dir = get_session_dir()
        sessions = [f.replace(".json", "") for f in os.listdir(session_dir) if f.endswith(".json")]
        return {"sessions": sessions, "message": f"共 {len(sessions)} 个会话"}


def main():
    import argparse

    parser = argparse.ArgumentParser(description="拷打会话追踪器")
    parser.add_argument("--action", required=True, choices=["start", "next", "answer", "status", "summary", "reset"])
    parser.add_argument("--questions", help="问题 JSON 文件路径（action=start 时必需）")
    parser.add_argument("--session-id", help="会话 ID")
    parser.add_argument("--question-id", help="问题 ID（action=answer 时必需）")
    parser.add_argument("--answer", help="答案内容（action=answer 时必需）")
    parser.add_argument("--session-dir", help="会话存储目录")

    args = parser.parse_args()

    # 设置会话目录
    global DEFAULT_SESSION_DIR
    if args.session_dir:
        DEFAULT_SESSION_DIR = args.session_dir

    if args.action == "start":
        if not args.questions:
            print(json.dumps({"error": "--questions 参数必需"}, ensure_ascii=False))
            sys.exit(1)
        result = action_start(args.questions)

    elif args.action == "next":
        if not args.session_id:
            print(json.dumps({"error": "--session-id 参数必需"}, ensure_ascii=False))
            sys.exit(1)
        result = action_next(args.session_id)

    elif args.action == "answer":
        if not args.session_id or not args.question_id or not args.answer:
            print(json.dumps({"error": "--session-id, --question-id, --answer 参数均必需"}, ensure_ascii=False))
            sys.exit(1)
        result = action_answer(args.session_id, args.question_id, args.answer)

    elif args.action == "status":
        if not args.session_id:
            print(json.dumps({"error": "--session-id 参数必需"}, ensure_ascii=False))
            sys.exit(1)
        result = action_status(args.session_id)

    elif args.action == "summary":
        if not args.session_id:
            print(json.dumps({"error": "--session-id 参数必需"}, ensure_ascii=False))
            sys.exit(1)
        result = action_summary(args.session_id)

    elif args.action == "reset":
        result = action_reset(args.session_id)

    else:
        result = {"error": f"未知 action: {args.action}"}

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()