#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日報 Gmail 草稿建立工具

讀取 reports/1.日報/ 下的日報 Markdown，轉成純文字後在 Gmail 建立草稿。
只建草稿、不寄出——寄送鍵永遠在使用者手上。

用法：
    python tools/gmail_draft.py                     # 用最新一份日報
    python tools/gmail_draft.py --file 日報-20260811.md
    python tools/gmail_draft.py --dry-run           # 只印出內容，不建草稿

首次執行會開啟瀏覽器要求授權，之後憑 .gmail/token.json 自動登入。
"""

import argparse
import base64
import os
import re
import sys
from email.message import EmailMessage
from pathlib import Path

# Windows 繁中主控台（cp950）無法輸出部分字元，統一改用 UTF-8
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# 只要求「建立草稿與寄信」權限，不含讀取信件
SCOPES = ["https://www.googleapis.com/auth/gmail.compose"]

ROOT = Path(__file__).resolve().parent.parent
GMAIL_DIR = ROOT / ".gmail"
CREDENTIALS = GMAIL_DIR / "credentials.json"
TOKEN = GMAIL_DIR / "token.json"
DAILY_DIR = ROOT / "reports" / "1.日報"
REPORT_DIR = DAILY_DIR / "日報存檔"
PDF_DIR = DAILY_DIR / "PDF附件"

# 寄件設定
SENDER = "t114368508@ntut.org.tw"
RECIPIENTS = ["schuang@ntut.edu.tw", "japanfinance2020@gmail.com"]
CC = ["t114368505@ntut.org.tw", "t114368508@ntut.org.tw"]


def get_service():
    """取得 Gmail API service，必要時走 OAuth 授權流程。"""
    if not CREDENTIALS.exists():
        sys.exit(
            f"找不到憑證檔：{CREDENTIALS}\n"
            "請至 Google Cloud Console 下載 OAuth 用戶端 JSON，"
            "改名為 credentials.json 後放入 .gmail/ 目錄。"
        )

    creds = None
    if TOKEN.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("權杖過期，自動更新中……")
            creds.refresh(Request())
        else:
            print("首次授權：瀏覽器即將開啟，請用 " + SENDER + " 登入並允許存取。")
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN.write_text(creds.to_json(), encoding="utf-8")
        print(f"授權完成，權杖已存至 {TOKEN.name}（已列入 .gitignore）")

    return build("gmail", "v1", credentials=creds)


def latest_report():
    """取得最新一份日報檔（排除進行中累積區）。"""
    if not REPORT_DIR.exists():
        sys.exit(f"找不到日報目錄：{REPORT_DIR}")

    files = sorted(
        (f for f in REPORT_DIR.glob("日報-*.md")),
        key=lambda f: f.name,
        reverse=True,
    )
    if not files:
        sys.exit(f"{REPORT_DIR} 下沒有 日報-YYYYMMDD.md 檔案。")
    return files[0]


def md_to_plain(md: str) -> tuple[str, str]:
    """把日報 Markdown 轉成郵件主旨與純文字內文。

    回傳 (subject, body)。
    """
    lines = md.splitlines()

    # 主旨取自第一個 H1，去掉開頭的 #
    subject = ""
    for line in lines:
        if line.startswith("# "):
            subject = line[2:].strip()
            break
    if not subject:
        subject = "【日報】【鄭又瑄】"

    out = []
    in_meta = False

    for line in lines:
        stripped = line.strip()

        # 跳過 H1（已取為主旨）
        if line.startswith("# "):
            continue

        # 跳過檔頭的 blockquote 中繼資訊（涵蓋區間、起算點等）
        if stripped.startswith(">"):
            in_meta = True
            continue
        if in_meta and not stripped:
            in_meta = False
            continue

        # 分隔線略過
        if re.fullmatch(r"-{3,}", stripped):
            continue

        # H2 標題：轉成「DONE：」這種格式
        if line.startswith("## "):
            heading = line[3:].strip()
            out.append("")
            out.append(f"{heading}：")
            out.append("")
            continue

        # H3 以下標題：保留文字即可
        if line.startswith("### "):
            out.append(line[4:].strip())
            continue

        # 條列項目：去掉開頭的 - 與 Markdown 粗體、行內程式碼標記
        if stripped.startswith("- "):
            item = stripped[2:]
            item = re.sub(r"\*\*(.+?)\*\*", r"\1", item)
            item = re.sub(r"`(.+?)`", r"\1", item)
            out.append(item)
            continue

        # 一般段落：同樣清掉 Markdown 標記
        text = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        text = re.sub(r"`(.+?)`", r"\1", text)
        out.append(text)

    # 收斂連續空行
    body_lines = []
    for line in out:
        if not line.strip() and body_lines and not body_lines[-1].strip():
            continue
        body_lines.append(line)

    # 內文不重複主旨，直接從第一個段落（DONE）開始
    body = "\n".join(body_lines).strip() + "\n"
    return subject, body


def list_drafts(service):
    """列出草稿匣中的日報草稿，回傳 [(id, subject), ...]。"""
    result = service.users().drafts().list(userId="me", maxResults=50).execute()
    drafts = []
    for item in result.get("drafts", []):
        detail = (
            service.users()
            .drafts()
            .get(userId="me", id=item["id"], format="metadata")
            .execute()
        )
        headers = detail["message"].get("payload", {}).get("headers", [])
        subject = next(
            (h["value"] for h in headers if h["name"].lower() == "subject"), "(無主旨)"
        )
        drafts.append((item["id"], subject))
    return drafts


def delete_draft(service, draft_id: str):
    """刪除指定草稿。"""
    service.users().drafts().delete(userId="me", id=draft_id).execute()


def collect_pdfs():
    """取得所有日報 PDF，最新的排在最前面。

    依規則，每封日報都附上先前所有日報的 PDF，最新在最上面。
    """
    if not PDF_DIR.exists():
        return []
    # 檔名格式為「姓名-日報附件-YYYYMMDD.pdf」，依日期反向排序讓最新的排最前
    pdfs = list(PDF_DIR.glob("*日報附件-*.pdf"))
    return sorted(pdfs, key=lambda p: p.stem.split("-")[-1], reverse=True)


def create_draft(service, subject: str, body: str, attachments=None):
    """在 Gmail 建立草稿，回傳草稿 id。"""
    message = EmailMessage()
    message.set_content(body, charset="utf-8")
    message["To"] = ", ".join(RECIPIENTS)
    message["Cc"] = ", ".join(CC)
    message["From"] = SENDER
    message["Subject"] = subject

    for path in attachments or []:
        message.add_attachment(
            path.read_bytes(),
            maintype="application",
            subtype="pdf",
            filename=path.name,
        )

    encoded = base64.urlsafe_b64encode(message.as_bytes()).decode()
    draft = (
        service.users()
        .drafts()
        .create(userId="me", body={"message": {"raw": encoded}})
        .execute()
    )
    return draft["id"]


def main():
    parser = argparse.ArgumentParser(description="把日報建立為 Gmail 草稿")
    parser.add_argument("--file", help="指定日報檔名（預設取最新一份）")
    parser.add_argument(
        "--dry-run", action="store_true", help="只印出郵件內容，不建立草稿"
    )
    parser.add_argument("--list", action="store_true", help="列出草稿匣現有草稿")
    parser.add_argument("--delete", metavar="ID", help="刪除指定 id 的草稿")
    args = parser.parse_args()

    if args.list:
        for draft_id, subject in list_drafts(get_service()):
            print(f"{draft_id}\t{subject}")
        return

    if args.delete:
        delete_draft(get_service(), args.delete)
        print(f"草稿已刪除（id: {args.delete}）")
        return

    path = REPORT_DIR / args.file if args.file else latest_report()
    if not path.exists():
        sys.exit(f"找不到檔案：{path}")

    subject, body = md_to_plain(path.read_text(encoding="utf-8"))
    pdfs = collect_pdfs()

    print(f"來源檔案：{path.name}")
    print(f"寄件者：{SENDER}")
    print(f"收件者：{', '.join(RECIPIENTS)}")
    print(f"副本：{', '.join(CC)}")
    print(f"主旨：{subject}")
    if pdfs:
        total = sum(p.stat().st_size for p in pdfs) // 1024
        print(f"附件（{len(pdfs)} 個，共 {total} KB）：")
        for p in pdfs:
            print(f"  - {p.name}（{p.stat().st_size // 1024} KB）")
    print("-" * 60)
    print(body)
    print("-" * 60)

    if args.dry_run:
        print("（--dry-run：未建立草稿）")
        return

    try:
        draft_id = create_draft(get_service(), subject, body, pdfs)
    except HttpError as err:
        sys.exit(f"建立草稿失敗：{err}")

    print(f"草稿已建立（id: {draft_id}）")
    print("請至 Gmail 草稿匣確認內容，確認無誤後自行按送出。")


if __name__ == "__main__":
    main()
