#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""將 skills/*.md 同步到 ~/.claude/commands/，讓斜線指令使用最新版本。

倉庫裡的 skills/ 是原始碼，Claude Code 實際讀取的是 ~/.claude/commands/。
改完 skills/ 之後必須跑這支腳本，客製化才會生效。

用法：
    python tools/sync_skills.py          # 同步並顯示差異
    python tools/sync_skills.py --check  # 只檢查不寫入（回傳碼 1 表示不同步）
"""
import filecmp
import os
import shutil
import sys

REPO_SKILLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills")
COMMANDS_DIR = os.path.join(os.path.expanduser("~"), ".claude", "commands")


def main():
    check_only = "--check" in sys.argv

    if not os.path.isdir(REPO_SKILLS):
        print("找不到 skills 目錄：%s" % REPO_SKILLS)
        return 2

    if not os.path.isdir(COMMANDS_DIR):
        if check_only:
            print("commands 目錄不存在：%s" % COMMANDS_DIR)
            return 1
        os.makedirs(COMMANDS_DIR)
        print("已建立 commands 目錄：%s" % COMMANDS_DIR)

    names = sorted(n for n in os.listdir(REPO_SKILLS) if n.endswith(".md"))
    if not names:
        print("skills 目錄下沒有 .md 檔案")
        return 2

    added, updated, same = [], [], []
    for name in names:
        src = os.path.join(REPO_SKILLS, name)
        dst = os.path.join(COMMANDS_DIR, name)
        if not os.path.exists(dst):
            added.append(name)
        elif not filecmp.cmp(src, dst, shallow=False):
            updated.append(name)
        else:
            same.append(name)
            continue
        if not check_only:
            shutil.copy2(src, dst)

    for name in added:
        print("%s 新增：%s" % ("[需]" if check_only else "[已]", name))
    for name in updated:
        print("%s 更新：%s" % ("[需]" if check_only else "[已]", name))

    print("")
    print("總計 %d 個 skill：新增 %d、更新 %d、無變更 %d" % (len(names), len(added), len(updated), len(same)))

    if check_only and (added or updated):
        print("commands 目錄不是最新版，請執行：python tools/sync_skills.py")
        return 1

    if not check_only and (added or updated):
        print("同步完成，斜線指令已使用最新版本。")
    elif not (added or updated):
        print("已是最新，無需同步。")
    return 0


def _force_utf8_stdio():
    """把 stdout/stderr 強制切到 UTF-8。

    Windows 主控台預設 CP950，繁體中文輸出會變亂碼或讓 print 拋
    UnicodeEncodeError。errors='replace' 保證極端字元也不中斷流程。
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass  # 非 TextIOWrapper（如被重定向到管道物件）時忽略


if __name__ == "__main__":
    _force_utf8_stdio()
    sys.exit(main())
