#!/usr/bin/env python3
"""台股盤中即時報價與五檔掛單。

資料源：證交所 MIS API（https://mis.twse.com.tw），約每 5 秒更新，免費、免註冊。
這是 FinMind 拿不到的東西——FinMind 只有收盤後的日線，本工具補上盤中即時。

子命令：
  quote   即時報價 + 五檔買賣盤 + 委買委賣力道
  watch   多檔監控清單，一行一檔

與 tw_technical.py 的分工
--------------------------
tw_technical  用收盤日線做技術指標與訊號回測（判斷「這個訊號準不準」）
tw_realtime   看盤中當下的價量與掛單結構（判斷「現在買賣盤誰強」）

上市股用 tse_ 前綴，上櫃股用 otc_，本工具會自動判斷，無需使用者指定。
"""

import argparse
import json
import ssl
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import twstock_data as tw  # noqa: E402  複用股票名稱查詢與 UTF-8 輸出處理

MIS_URL = "https://mis.twse.com.tw/stock/api/getStockInfo.jsp"

# 這台機器對證交所憑證鏈驗證失敗（Missing Subject Key Identifier），
# 而 MIS 是公開唯讀行情端點、不涉及認證或個資，故關閉驗證。
_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE


def _board_prefix(stock_id):
    """判斷上市（tse_）或上櫃（otc_）。查不到時預設 tse_。

    twstock_data._stock_name 回傳的板別字串來自 FinMind，為簡體「上柜」，
    繁簡兩種寫法都要認，否則上櫃股會被誤判成上市而查不到資料。
    """
    try:
        _, board = tw._stock_name(stock_id)
        b = board.lower()
        return "otc_" if ("柜" in board or "櫃" in board or "tpex" in b) else "tse_"
    except Exception:
        return "tse_"


def fetch(stock_ids):
    """向 MIS 取得多檔即時資料。回傳 msgArray 清單。"""
    channels = "|".join(f"{_board_prefix(s)}{s}.tw" for s in stock_ids)
    url = f"{MIS_URL}?ex_ch={channels}&json=1&delay=0"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0",
            # MIS 會擋沒有 Referer 的請求
            "Referer": "https://mis.twse.com.tw/stock/",
        },
    )
    data = json.loads(urllib.request.urlopen(req, timeout=20, context=_CTX).read().decode("utf-8"))
    if data.get("rtcode") != "0000":
        raise ConnectionError(f"MIS 回應異常: {data.get('rtmessage')}")
    return data.get("msgArray", [])


def _f(val):
    """MIS 的數值欄位可能是 '-'（無成交）或空字串。"""
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _split(field):
    """五檔欄位格式為 '128.5000_128.0000_..._'。"""
    if not field:
        return []
    return [x for x in field.split("_") if x]


def cmd_quote(stock_id):
    """單檔即時報價 + 五檔掛單。"""
    rows = fetch([stock_id])
    if not rows:
        print(f"❌ 查無 {stock_id} 的即時資料")
        return
    m = rows[0]

    price = _f(m.get("z"))
    prev = _f(m.get("y"))
    name = m.get("n") or stock_id

    print("=" * 58)
    print(f"盤中即時: {name} ({m.get('c')})   資料源: 證交所 MIS")
    print("=" * 58)
    print(f"  日期時間: {m.get('d')} {m.get('t')}")

    if price is None:
        # 開盤前或無成交，z 會是 '-'
        print(f"  成交價:   —（尚無成交，或已收盤未更新）")
    else:
        chg = price - prev if prev else 0
        pct = chg / prev * 100 if prev else 0
        print(f"  成交價:   {price:.2f}   {chg:+.2f} ({pct:+.2f}%)")

    o, h, l = _f(m.get("o")), _f(m.get("h")), _f(m.get("l"))
    if o:
        print(f"  開/高/低: {o:.2f} / {h:.2f} / {l:.2f}")
        if h and l and prev:
            print(f"  振幅:     {(h - l) / prev * 100:.2f}%")
    if prev:
        print(f"  昨收:     {prev:.2f}")
    print(f"  累計量:   {m.get('v')} 張")

    # 五檔——這是 FinMind 沒有的資訊
    bid_p, bid_v = _split(m.get("b")), _split(m.get("g"))
    ask_p, ask_v = _split(m.get("a")), _split(m.get("f"))

    if bid_p and ask_p:
        print(f"\n  【五檔掛單】")
        print(f"    {'委賣量':>8}  {'賣價':>9}  |  {'買價':<9}{'委買量':<8}")
        for i in range(4, -1, -1):
            ap = f"{float(ask_p[i]):.2f}" if i < len(ask_p) else "—"
            av = ask_v[i] if i < len(ask_v) else "—"
            print(f"    {av:>8}  {ap:>9}  |")
        for i in range(5):
            bp = f"{float(bid_p[i]):.2f}" if i < len(bid_p) else "—"
            bv = bid_v[i] if i < len(bid_v) else "—"
            print(f"    {'':>8}  {'':>9}  |  {bp:<9}{bv:<8}")

        # 委買委賣力道——盤中判斷買賣盤強弱最直接的指標
        tot_b = sum(int(v) for v in bid_v if v.isdigit())
        tot_a = sum(int(v) for v in ask_v if v.isdigit())
        if tot_b + tot_a > 0:
            ratio = tot_b / tot_a if tot_a else float("inf")
            if ratio >= 1.5:
                verdict = "🟢 買盤明顯較強"
            elif ratio >= 1.1:
                verdict = "🟡 買盤略強"
            elif ratio >= 0.9:
                verdict = "⚪ 買賣均衡"
            elif ratio >= 0.67:
                verdict = "🟠 賣壓略強"
            else:
                verdict = "🔴 賣壓明顯較重"
            print(f"\n  委買總量 {tot_b:,} 張 vs 委賣總量 {tot_a:,} 張")
            print(f"  買賣比   {ratio:.2f}   {verdict}")

    print(f"\n  ⚠️ 五檔僅反映當下掛單，可隨時撤換，不代表真實供需。")
    print(f"  ⚠️ 盤後查詢會顯示收盤時的最後狀態。")


def cmd_watch(stock_ids):
    """多檔監控清單。"""
    rows = fetch(stock_ids)
    print("=" * 92)
    print(f"盤中監控（{len(rows)} 檔）  資料源: 證交所 MIS")
    print("=" * 92)
    print(f"{'代號':<8}{'名稱':<10}{'成交':>9}{'漲跌%':>9}{'振幅%':>8}"
          f"{'累計量':>10}{'委買':>8}{'委賣':>8}{'買賣比':>8}  狀態")
    print("-" * 92)

    for m in rows:
        price, prev = _f(m.get("z")), _f(m.get("y"))
        name = m.get("n") or ""
        if price is None or prev is None:
            print(f"{m.get('c',''):<8}{name:<10}{'—':>9}   （無成交資料）")
            continue

        pct = (price - prev) / prev * 100
        h, l = _f(m.get("h")), _f(m.get("l"))
        amp = (h - l) / prev * 100 if (h and l) else 0

        bid_v, ask_v = _split(m.get("g")), _split(m.get("f"))
        tot_b = sum(int(v) for v in bid_v if v.isdigit())
        tot_a = sum(int(v) for v in ask_v if v.isdigit())
        ratio = tot_b / tot_a if tot_a else 0

        if ratio >= 1.5:
            state = "🟢 買盤強"
        elif ratio >= 1.1:
            state = "🟡 買略強"
        elif ratio >= 0.9:
            state = "⚪ 均衡"
        elif ratio >= 0.67:
            state = "🟠 賣略強"
        elif ratio > 0:
            state = "🔴 賣壓重"
        else:
            state = "—"

        print(f"{m.get('c',''):<8}{name:<10}{price:>9.2f}{pct:>+9.2f}{amp:>8.2f}"
              f"{m.get('v',''):>10}{tot_b:>8,}{tot_a:>8,}{ratio:>8.2f}  {state}")

    print("-" * 92)
    print("⚠️ 買賣比 = 委買五檔總量 ÷ 委賣五檔總量。掛單可隨時撤換，僅供參考。")


def main():
    tw._force_utf8_stdio()
    parser = argparse.ArgumentParser(
        description="台股盤中即時報價與五檔掛單（資料源：證交所 MIS，約 5 秒更新）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
範例：
  python tools/tw_realtime.py quote 5351              # 鈺創即時報價 + 五檔
  python tools/tw_realtime.py watch 5351 2428 1513    # 多檔監控
""",
    )
    sub = parser.add_subparsers(dest="command")

    p_q = sub.add_parser("quote", help="單檔即時報價 + 五檔掛單")
    p_q.add_argument("stock_id")

    p_w = sub.add_parser("watch", help="多檔監控清單")
    p_w.add_argument("stock_ids", nargs="+")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        if args.command == "quote":
            cmd_quote(args.stock_id)
        elif args.command == "watch":
            cmd_watch(args.stock_ids)
    except BrokenPipeError:
        sys.stderr.close()
        sys.exit(0)
    except Exception as e:
        print(f"❌ {type(e).__name__}: {e}")
        sys.exit(2)


if __name__ == "__main__":
    main()
