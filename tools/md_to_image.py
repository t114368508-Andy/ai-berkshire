#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Markdown 報告轉圖片工具（日報附件用）

把投研報告的 Markdown 渲染成乾淨的文件樣式圖片，供日報 PDF 附件使用。
透過 Chrome headless 模式截取渲染後的網頁。

用法：
    python tools/md_to_image.py --config reports/1.日報/截圖清單.json
    python tools/md_to_image.py --file reports/andy1/國巨/國巨-checklist-20260811.md \
                                --out reports/1.日報/截圖/1.png --lines 60

注意：本工具產出的是「報告內容渲染圖」，不是操作畫面截圖。
用於呈現報告產出結果，不宜聲稱為執行過程的畫面記錄。
"""

import argparse
import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]

CSS = """
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
    font-family: "Microsoft JhengHei", "PingFang TC", sans-serif;
    background: #fff; color: #1a1a1a;
    padding: 40px 48px; line-height: 1.75; font-size: 15px;
}
.meta {
    font-size: 12px; color: #888; border-bottom: 1px solid #e0e0e0;
    padding-bottom: 10px; margin-bottom: 24px; font-family: Consolas, monospace;
}
h1 { font-size: 24px; margin: 0 0 16px; padding-bottom: 10px; border-bottom: 2px solid #333; }
h2 { font-size: 19px; margin: 26px 0 12px; color: #222; }
h3 { font-size: 16px; margin: 20px 0 8px; color: #333; }
p { margin: 10px 0; }
ul, ol { margin: 10px 0 10px 26px; }
li { margin: 5px 0; }
table { border-collapse: collapse; margin: 14px 0; width: 100%; font-size: 14px; }
th, td { border: 1px solid #d5d5d5; padding: 7px 11px; text-align: left; }
th { background: #f4f4f4; font-weight: 600; }
blockquote {
    border-left: 3px solid #bbb; padding: 6px 0 6px 14px;
    margin: 12px 0; color: #555; background: #fafafa;
}
code { background: #f2f2f2; padding: 2px 5px; border-radius: 3px;
       font-family: Consolas, monospace; font-size: 13px; }
hr { border: none; border-top: 1px solid #e0e0e0; margin: 20px 0; }
strong { font-weight: 600; color: #000; }
.fade { position: fixed; bottom: 0; left: 0; right: 0; height: 70px;
        background: linear-gradient(transparent, #fff); }
"""


def find_chrome():
    for path in CHROME_CANDIDATES:
        if Path(path).exists():
            return path
    sys.exit("找不到 Chrome 或 Edge，無法渲染圖片。")


def md_to_html(md: str, source: str) -> str:
    """把 Markdown 轉為 HTML（僅支援報告會用到的語法子集）。"""
    lines = md.splitlines()
    out = []
    in_table = False
    in_list = False

    def close_blocks():
        nonlocal in_table, in_list
        if in_table:
            out.append("</table>")
            in_table = False
        if in_list:
            out.append("</ul>")
            in_list = False

    def inline(text):
        text = html.escape(text)
        text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
        text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
        return text

    for line in lines:
        s = line.strip()

        if not s:
            close_blocks()
            continue

        # 表格分隔列直接略過
        if re.fullmatch(r"\|[\s|:-]+\|", s):
            continue

        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if not in_table:
                close_blocks()
                out.append("<table>")
                in_table = True
                out.append(
                    "<tr>" + "".join(f"<th>{inline(c)}</th>" for c in cells) + "</tr>"
                )
            else:
                out.append(
                    "<tr>" + "".join(f"<td>{inline(c)}</td>" for c in cells) + "</tr>"
                )
            continue

        close_blocks() if in_table else None

        if re.fullmatch(r"[-*_]{3,}", s):
            close_blocks()
            out.append("<hr>")
            continue

        m = re.match(r"^(#{1,4})\s+(.*)", s)
        if m:
            close_blocks()
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
            continue

        if s.startswith(">"):
            close_blocks()
            out.append(f"<blockquote>{inline(s.lstrip('> '))}</blockquote>")
            continue

        if re.match(r"^[-*+]\s+", s) or re.match(r"^\d+\.\s+", s):
            if not in_list:
                close_blocks()
                out.append("<ul>")
                in_list = True
            item = re.sub(r"^([-*+]|\d+\.)\s+", "", s)
            out.append(f"<li>{inline(item)}</li>")
            continue

        close_blocks()
        out.append(f"<p>{inline(s)}</p>")

    close_blocks()

    return f"""<!doctype html>
<html><head><meta charset="utf-8"><style>{CSS}</style></head>
<body>
<div class="meta">{html.escape(source)}</div>
{''.join(out)}
</body></html>"""


def render(
    md_path: Path,
    out_path: Path,
    lines: int,
    width: int,
    height: int,
    skip: int = 0,
    part: str = "",
):
    """渲染 Markdown 的指定行段為圖片。

    skip 為跳過的行數，用於把長報告切成多張連續的圖片。
    """
    md = md_path.read_text(encoding="utf-8")
    all_lines = md.splitlines()
    head = "\n".join(all_lines[skip : skip + lines])
    source = str(md_path).replace("\\", "/")
    if part:
        source += f"    （{part}）"
    doc = md_to_html(head, source)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Chrome 的 --screenshot 只接受絕對路徑，相對路徑會寫到工作目錄以外的地方
    out_abs = out_path.resolve()

    with tempfile.NamedTemporaryFile(
        "w", suffix=".html", delete=False, encoding="utf-8"
    ) as fh:
        fh.write(doc)
        tmp = fh.name

    subprocess.run(
        [
            find_chrome(),
            "--headless",
            "--disable-gpu",
            "--hide-scrollbars",
            f"--screenshot={out_abs}",
            f"--window-size={width},{height}",
            "file:///" + tmp.replace("\\", "/"),
        ],
        capture_output=True,
        timeout=60,
    )
    Path(tmp).unlink(missing_ok=True)

    if not out_abs.exists():
        sys.exit(f"渲染失敗：{out_abs}")
    size_kb = out_abs.stat().st_size // 1024
    print(f"  {out_abs.name}  ({size_kb} KB)  <- {md_path.name}")


def main():
    p = argparse.ArgumentParser(description="把報告 Markdown 渲染成圖片")
    p.add_argument("--config", help="JSON 清單，批次渲染")
    p.add_argument("--file", help="單一 Markdown 檔")
    p.add_argument("--out", help="輸出圖片路徑")
    p.add_argument("--lines", type=int, default=55, help="取前幾行（預設 55）")
    p.add_argument("--width", type=int, default=1100)
    p.add_argument("--height", type=int, default=1500)
    args = p.parse_args()

    if args.config:
        cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
        print(f"渲染 {len(cfg)} 份報告：")
        for item in cfg:
            md_path = Path(item["file"])
            total = item.get("lines", args.lines)
            per_page = item.get("per_page", 50)
            out = Path(item["out"])

            # 依 per_page 把報告切成多張連續圖片，避免單張過長而縮到看不清
            pages = max(1, -(-total // per_page))
            print(f"  {md_path.name}（{pages} 張）")
            for i in range(pages):
                suffix = f"-{i + 1}" if pages > 1 else ""
                page_out = out.with_name(out.stem + suffix + out.suffix)
                part = f"第 {i + 1} / {pages} 部分" if pages > 1 else ""
                render(
                    md_path,
                    page_out,
                    per_page,
                    args.width,
                    args.height,
                    skip=i * per_page,
                    part=part,
                )
        print("完成。")
    elif args.file and args.out:
        render(Path(args.file), Path(args.out), args.lines, args.width, args.height)
    else:
        p.error("需指定 --config，或同時指定 --file 與 --out")


if __name__ == "__main__":
    main()
