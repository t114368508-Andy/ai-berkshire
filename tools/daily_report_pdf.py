#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日報 PDF 附件產生工具

把各 skill 的測試結果圖片組成 PDF，作為日報的實作佐證附件。
每頁一張圖，頁首標示測試的 skill 與標的。

用法：
    python tools/daily_report_pdf.py --date 20260812
    python tools/daily_report_pdf.py --date 20260812 --config reports/1.日報/pdf清單.json
"""

import argparse
import json
import sys
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
DAILY_DIR = ROOT / "reports" / "1.日報"
PDF_DIR = DAILY_DIR / "PDF附件"

# 附件檔名與封面標題皆冠上姓名，與同組其他人的附件區隔
AUTHOR = "鄭又瑄"

# Windows 內建的繁體中文字型，依序尋找可用者
FONT_CANDIDATES = [
    (r"C:\Windows\Fonts\msjh.ttc", "MSJhengHei"),
    (r"C:\Windows\Fonts\msjhbd.ttc", "MSJhengHeiBd"),
    (r"C:\Windows\Fonts\mingliu.ttc", "MingLiU"),
]


def register_font():
    """註冊繁體中文字型，回傳字型名稱。"""
    for path, name in FONT_CANDIDATES:
        if Path(path).exists():
            try:
                pdfmetrics.registerFont(TTFont(name, path))
                return name
            except Exception:
                continue
    print("警告：找不到中文字型，PDF 中文可能無法顯示。")
    return "Helvetica"


def build(items, out_path, title, font):
    """把圖片清單組成 PDF，每頁一張圖並加上頁首說明。"""
    c = canvas.Canvas(str(out_path), pagesize=A4)
    page_w, page_h = A4
    margin = 15 * mm

    # 封面頁
    c.setFont(font, 20)
    c.drawCentredString(page_w / 2, page_h - 60 * mm, title)
    c.setFont(font, 12)
    c.drawCentredString(page_w / 2, page_h - 75 * mm, "skill 測試結果")
    c.setFont(font, 10)
    y = page_h - 100 * mm
    # 同一個 skill 可能跨多頁，封面只列出各 skill 一次
    seen = []
    for item in items:
        key = (item["skill"], item["target"].split("（")[0])
        if key not in seen:
            seen.append(key)
    for i, (skill, target) in enumerate(seen, 1):
        c.drawString(margin + 12 * mm, y, f"{i}. {skill}")
        y -= 6 * mm
        c.setFont(font, 9)
        c.drawString(margin + 18 * mm, y, f"標的：{target}")
        c.setFont(font, 10)
        y -= 9 * mm
    c.showPage()

    # 內容頁
    # 同一個 skill 跨多頁時，skill 標題只在第一頁顯示，
    # 後續頁只標「標的：xxx（n/m）」，避免看起來像不同的測試項目
    prev_skill = None
    skill_no = 0

    for i, item in enumerate(items, 1):
        img_path = ROOT / item["image"]
        if not img_path.exists():
            print(f"  略過（找不到圖片）：{item['image']}")
            continue

        is_new = item["skill"] != prev_skill
        if is_new:
            skill_no += 1
            prev_skill = item["skill"]
            c.setFont(font, 13)
            c.drawString(margin, page_h - margin, f"{skill_no}. {item['skill']}")

        c.setFont(font, 10)
        y_target = page_h - margin - (6 * mm if is_new else 0)
        c.drawString(margin, y_target, f"標的：{item['target']}")

        img = ImageReader(str(img_path))
        iw, ih = img.getSize()

        # 續頁少一行標題，圖片可往上挪
        header_h = 14 * mm if is_new else 8 * mm
        avail_w = page_w - 2 * margin
        avail_h = page_h - 2 * margin - header_h
        scale = min(avail_w / iw, avail_h / ih)
        w, h = iw * scale, ih * scale

        c.drawImage(
            img,
            (page_w - w) / 2,
            page_h - margin - header_h - h,
            width=w,
            height=h,
            preserveAspectRatio=True,
        )

        c.setFont(font, 7)
        c.drawCentredString(page_w / 2, 10 * mm, f"{i} / {len(items)}")
        c.showPage()
        print(f"  第 {i} 頁：{item['skill']}")

    c.save()


def main():
    p = argparse.ArgumentParser(description="產生日報 PDF 附件")
    p.add_argument("--date", required=True, help="日期，格式 YYYYMMDD")
    p.add_argument("--config", help="JSON 清單（預設 reports/1.日報/pdf清單.json）")
    args = p.parse_args()

    cfg_path = Path(args.config) if args.config else DAILY_DIR / "pdf清單.json"
    if not cfg_path.exists():
        sys.exit(f"找不到清單檔：{cfg_path}")

    items = json.loads(cfg_path.read_text(encoding="utf-8"))
    d = args.date
    # 檔名與封面標題都帶上姓名，避免與同組其他人的附件混淆
    title = f"{AUTHOR} 日報附件 {d[:4]}-{d[4:6]}-{d[6:]}"
    out = PDF_DIR / f"{AUTHOR}-日報附件-{d}.pdf"

    font = register_font()
    print(f"產生 PDF：{out.name}")
    build(items, out, title, font)
    print(f"完成（{out.stat().st_size // 1024} KB）")


if __name__ == "__main__":
    main()
