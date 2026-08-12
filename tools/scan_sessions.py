#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
對話記錄掃描工具（日報素材蒐集用）

Claude Code 會把每次對話自動存成 ~/.claude/projects/<專案>/<session>.jsonl。
本工具解析這些檔案，抽出指定時間之後的使用者訊息、執行過的 skill 與
異動過的檔案，作為撰寫日報時的素材來源之一。

日報素材有三個來源，本工具負責第三項：
1. git log —— 已 commit 的報告與程式異動
2. reports/1.日報/進行中-下次日報.md —— 手動記下的非程式進度
3. 對話記錄 —— 純討論、環境設定等沒有留下檔案痕跡的過程

用法：
    python tools/scan_sessions.py --since "2026-08-11 20:36"
    python tools/scan_sessions.py --since "2026-08-11 20:36" --full
    python tools/scan_sessions.py --list

輸出僅為素材，仍需人工判斷輕重與取捨——工具不會替你決定什麼該寫進日報。
"""

import argparse
import glob
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

# Windows 繁中主控台（cp950）無法輸出部分字元，統一改用 UTF-8
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

CLAUDE_PROJECTS = Path.home() / ".claude" / "projects"

# 本專案的 session 目錄。
# 目前僅掃描本專案；若日後需要一併掃描其他專案目錄（例如另一個 repo 的
# 對話記錄），把下面這個常數改成 None，SESSION_DIRS 就會涵蓋所有專案。
PROJECT_DIR_NAME = "d--Claude---AI-AI-Berkshire"

# 需要在輸出中標記的主題關鍵字。
# 「媽媽股票研究」不納入給指導教授的日報，但**不自動剔除整個 session**——
# 因為一個 session 可能同時包含該主題與其他工作，直接整段排除會誤殺。
# 改為在輸出時標上 [需確認] 提示，由人工判斷該筆是否採用。
FLAG_KEYWORDS = ["媽媽", "妈妈"]

# 使用者訊息中，由 skill 指令展開而成的樣板文字，用於辨識執行過哪些 skill
SKILL_PATTERNS = [
    (r"巴菲特价值投资买入前\s*Checklist", "/investment-checklist"),
    (r"四大师综合分析框架", "/investment-research"),
    (r"行业漏斗筛选", "/industry-funnel"),
    (r"产业链全景扫描", "/industry-research"),
    (r"投研团队|四角色并行", "/investment-team"),
    (r"财报精读团队", "/earnings-team"),
    (r"财报精读", "/earnings-review"),
    (r"未上市公司研究", "/private-company-research"),
    (r"管理层纵深研究", "/management-deep-dive"),
    (r"投资论文追踪", "/thesis-tracker"),
    (r"投资论文漂移", "/thesis-drift"),
    (r"组合管理", "/portfolio-review"),
    (r"公司新闻脉搏", "/news-pulse"),
    (r"去劣筛选", "/quality-screen"),
    (r"供应链瓶颈猎手", "/bottleneck-hunter"),
    (r"看懂XX公司|深度公司系列", "/deep-company-series"),
    (r"段永平问答", "/dyp-ask"),
    (r"微信公众号文章", "/wechat-article"),
]


def session_dirs():
    """回傳要掃描的 session 目錄清單。"""
    if PROJECT_DIR_NAME:
        target = CLAUDE_PROJECTS / PROJECT_DIR_NAME
        return [target] if target.exists() else []
    return [d for d in CLAUDE_PROJECTS.iterdir() if d.is_dir()]


def parse_ts(raw):
    """把 jsonl 的 ISO 時間字串轉為本地時間的 datetime。"""
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone()


def extract_text(content):
    """從訊息 content 抽出純文字（content 可能是字串或內容區塊陣列）。"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
        return " ".join(parts)
    return ""


def is_noise(text):
    """判斷是否為系統注入或工具回傳的雜訊，非使用者實際輸入。"""
    if not text.strip():
        return True
    noise_markers = (
        "<system-reminder>",
        "<command-name>",
        "<local-command",
        "[Image:",
        "[Request interrupted",
        "Caveat: The messages below",
    )
    return text.lstrip().startswith(noise_markers)


def scan_session(path, since):
    """解析單一 session 檔，回傳摘要 dict（無符合內容則回傳 None）。"""
    messages = []
    skills = set()
    files = set()
    first_ts = last_ts = None

    with path.open(encoding="utf-8") as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue

            ts = parse_ts(rec.get("timestamp"))
            if ts:
                first_ts = first_ts or ts
                last_ts = ts

            if since and ts and ts < since:
                continue

            rtype = rec.get("type")
            msg = rec.get("message", {}) or {}

            if rtype == "user":
                text = extract_text(msg.get("content"))
                if is_noise(text):
                    continue
                messages.append((ts, text.strip()))
                for pattern, name in SKILL_PATTERNS:
                    if re.search(pattern, text):
                        skills.add(name)

            elif rtype == "assistant":
                # 從工具呼叫中撈出被寫入或編輯的檔案路徑
                for block in msg.get("content", []) or []:
                    if not isinstance(block, dict):
                        continue
                    if block.get("type") != "tool_use":
                        continue
                    if block.get("name") not in ("Write", "Edit", "NotebookEdit"):
                        continue
                    fp = (block.get("input") or {}).get("file_path")
                    if fp:
                        files.add(Path(fp).name)

    if not messages:
        return None

    flagged = any(
        kw in text for _, text in messages for kw in FLAG_KEYWORDS
    )

    return {
        "id": path.stem[:8],
        "start": first_ts,
        "end": last_ts,
        "messages": messages,
        "skills": sorted(skills),
        "files": sorted(files),
        "flagged": flagged,
    }


def main():
    parser = argparse.ArgumentParser(
        description="掃描 Claude Code 對話記錄，抽出日報素材"
    )
    parser.add_argument(
        "--since", help='起始時間，格式 "YYYY-MM-DD HH:MM"（預設不限）'
    )
    parser.add_argument(
        "--full", action="store_true", help="顯示完整訊息（預設截斷為單行摘要）"
    )
    parser.add_argument(
        "--list", action="store_true", help="只列出各 session 的時間範圍"
    )
    args = parser.parse_args()

    since = None
    if args.since:
        try:
            since = datetime.strptime(args.since, "%Y-%m-%d %H:%M").astimezone()
        except ValueError:
            sys.exit('--since 格式錯誤，應為 "YYYY-MM-DD HH:MM"')

    dirs = session_dirs()
    if not dirs:
        sys.exit(f"找不到對話記錄目錄：{CLAUDE_PROJECTS / PROJECT_DIR_NAME}")

    paths = []
    for d in dirs:
        paths.extend(Path(p) for p in glob.glob(str(d / "*.jsonl")))
    paths.sort(key=os.path.getmtime)

    if args.list:
        for p in paths:
            info = scan_session(p, None)
            if info:
                s = info["start"].strftime("%m-%d %H:%M") if info["start"] else "?"
                e = info["end"].strftime("%m-%d %H:%M") if info["end"] else "?"
                print(f"{info['id']}  {s} ~ {e}  {len(info['messages'])} 則")
        return

    results = [r for r in (scan_session(p, since) for p in paths) if r]

    if not results:
        print("指定區間內沒有對話記錄。")
        return

    header = f"對話記錄掃描結果"
    if since:
        header += f"（{since.strftime('%Y-%m-%d %H:%M')} 之後）"
    print(header)
    print("=" * 70)

    for info in results:
        s = info["start"].strftime("%m-%d %H:%M") if info["start"] else "?"
        e = info["end"].strftime("%m-%d %H:%M") if info["end"] else "?"
        flag = "  [需確認：含應排除主題的關鍵字]" if info["flagged"] else ""
        print(f"\n--- session {info['id']} | {s} ~ {e}{flag}")

        if info["skills"]:
            print(f"    執行的 skill：{'、'.join(info['skills'])}")
        if info["files"]:
            shown = info["files"][:8]
            more = f" 等 {len(info['files'])} 個" if len(info["files"]) > 8 else ""
            print(f"    異動的檔案：{'、'.join(shown)}{more}")

        print(f"    使用者訊息（{len(info['messages'])} 則）：")
        for ts, text in info["messages"]:
            stamp = ts.strftime("%H:%M") if ts else "--:--"
            if args.full:
                body = text.replace("\n", "\n              ")
            else:
                body = text.replace("\n", " ")
                if len(body) > 80:
                    body = body[:80] + "…"
            print(f"      [{stamp}] {body}")

    print("\n" + "=" * 70)
    print("以上為素材，請自行判斷輕重與取捨。")
    print("標記 [需確認] 的 session 含應排除主題的關鍵字，請逐筆檢視後決定是否採用。")


if __name__ == "__main__":
    main()
