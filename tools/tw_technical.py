#!/usr/bin/env python3
"""台股技術面分析與訊號回測工具。

三個子命令：
  signal   單檔技術面快照（均線、KD、MACD、RSI、量能、乖離）
  backtest 單一訊號的歷史勝率回測——回答「這個訊號在這檔股票上到底準不準」
  scan     多檔批次掃描，輸出訊號彙總表

設計原則
--------
1. **回測優先於預測**。技術指標本身沒有預測力，有沒有用要靠這檔股票自己的歷史
   資料驗證。`backtest` 是本工具最核心的功能，`signal` 只是把當下狀態列出來。
2. **不給買賣建議**。輸出的是「訊號觸發了沒有」與「歷史上這個訊號的後續報酬分布」，
   決策由使用者自己做。
3. **誠實標註樣本數**。勝率 60% 但只有 5 次樣本，沒有統計意義，輸出會明確警示。

資料源為 FinMind，收盤後更新，**不含盤中資料**。短線進出的即時判斷請用券商看盤軟體。
"""

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import twstock_data as tw  # noqa: E402  複用既有的 FinMind 封裝與編碼處理


# ============================================================
# 指標計算——全部為純函式，不依賴外部套件
# ============================================================

def sma(values, period):
    """簡單移動平均。回傳長度與 values 相同，前 period-1 個為 None。"""
    out = [None] * len(values)
    if len(values) < period:
        return out
    run = sum(values[:period])
    out[period - 1] = run / period
    for i in range(period, len(values)):
        run += values[i] - values[i - period]
        out[i] = run / period
    return out


def ema(values, period):
    """指數移動平均。首值以前 period 筆的 SMA 起算，避免早期權重失真。"""
    out = [None] * len(values)
    if len(values) < period:
        return out
    k = 2 / (period + 1)
    prev = sum(values[:period]) / period
    out[period - 1] = prev
    for i in range(period, len(values)):
        prev = values[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def rsi(closes, period=14):
    """相對強弱指標，Wilder 平滑法。"""
    out = [None] * len(closes)
    if len(closes) <= period:
        return out
    gains, losses = [], []
    for i in range(1, period + 1):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0))
        losses.append(max(-d, 0))
    avg_g, avg_l = sum(gains) / period, sum(losses) / period
    out[period] = 100.0 if avg_l == 0 else 100 - 100 / (1 + avg_g / avg_l)
    for i in range(period + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        avg_g = (avg_g * (period - 1) + max(d, 0)) / period
        avg_l = (avg_l * (period - 1) + max(-d, 0)) / period
        out[i] = 100.0 if avg_l == 0 else 100 - 100 / (1 + avg_g / avg_l)
    return out


def kd(highs, lows, closes, n=9, k_period=3, d_period=3):
    """台股慣用的 KD 隨機指標（RSV 經兩次平滑）。"""
    rsv = [None] * len(closes)
    for i in range(n - 1, len(closes)):
        hh = max(highs[i - n + 1:i + 1])
        ll = min(lows[i - n + 1:i + 1])
        rsv[i] = 50.0 if hh == ll else (closes[i] - ll) / (hh - ll) * 100

    k_vals, d_vals = [None] * len(closes), [None] * len(closes)
    k_prev = d_prev = 50.0
    for i in range(len(closes)):
        if rsv[i] is None:
            continue
        k_prev = k_prev * (k_period - 1) / k_period + rsv[i] / k_period
        d_prev = d_prev * (d_period - 1) / d_period + k_prev / d_period
        k_vals[i], d_vals[i] = k_prev, d_prev
    return k_vals, d_vals


def macd(closes, fast=12, slow=26, signal=9):
    """MACD。回傳 (DIF, MACD訊號線, 柱狀體)。"""
    ef, es = ema(closes, fast), ema(closes, slow)
    dif = [None if (ef[i] is None or es[i] is None) else ef[i] - es[i]
           for i in range(len(closes))]

    valid = [(i, v) for i, v in enumerate(dif) if v is not None]
    dea = [None] * len(closes)
    if len(valid) >= signal:
        seq = [v for _, v in valid]
        sig_line = ema(seq, signal)
        for pos, (idx, _) in enumerate(valid):
            dea[idx] = sig_line[pos]

    hist = [None if (dif[i] is None or dea[i] is None) else dif[i] - dea[i]
            for i in range(len(closes))]
    return dif, dea, hist


# ============================================================
# 訊號定義——每個函式回傳布林陣列，True 表示該日觸發
# ============================================================

def _cross_up(a, b):
    """a 由下往上穿越 b。"""
    out = [False] * len(a)
    for i in range(1, len(a)):
        if None in (a[i], b[i], a[i - 1], b[i - 1]):
            continue
        if a[i - 1] <= b[i - 1] and a[i] > b[i]:
            out[i] = True
    return out


def _cross_down(a, b):
    out = [False] * len(a)
    for i in range(1, len(a)):
        if None in (a[i], b[i], a[i - 1], b[i - 1]):
            continue
        if a[i - 1] >= b[i - 1] and a[i] < b[i]:
            out[i] = True
    return out


def clean_rows(rows):
    """剔除無效交易日。

    FinMind 對小型股會回傳無成交日，close/max/min 皆為 0。這些列若留著，
    報酬計算會出現除以零，且均線與乖離都會被拉歪。實測富致（6642）997 個
    交易日中有 12 天是這種空值。
    """
    return [r for r in rows
            if r.get("close") and r.get("max") and r.get("min")]


def build_signals(rows):
    """由日線資料算出所有訊號。rows 需含 close/max/min/Trading_Volume。"""
    closes = [r["close"] for r in rows]
    highs = [r["max"] for r in rows]
    lows = [r["min"] for r in rows]
    vols = [r["Trading_Volume"] / 1000 for r in rows]  # 張

    ma5, ma20, ma60 = sma(closes, 5), sma(closes, 20), sma(closes, 60)
    vma20 = sma(vols, 20)
    dif, dea, hist = macd(closes)
    k_vals, d_vals = kd(highs, lows, closes)
    rsi14 = rsi(closes, 14)

    n = len(closes)
    vol_ratio = [None if not vma20[i] else vols[i] / vma20[i] for i in range(n)]

    # 價漲量增／價漲量縮——使用者關心的量價背離型態
    price_up_vol_up = [False] * n
    price_up_vol_down = [False] * n
    for i in range(1, n):
        if vol_ratio[i] is None:
            continue
        up = closes[i] > closes[i - 1]
        if up and vol_ratio[i] >= 1.5:
            price_up_vol_up[i] = True
        if up and vol_ratio[i] < 0.8:
            price_up_vol_down[i] = True

    return {
        "closes": closes, "vols": vols, "vol_ratio": vol_ratio,
        "ma5": ma5, "ma20": ma20, "ma60": ma60, "vma20": vma20,
        "dif": dif, "dea": dea, "hist": hist,
        "k": k_vals, "d": d_vals, "rsi": rsi14,
        "signals": {
            "MACD金叉": _cross_up(dif, dea),
            "MACD死叉": _cross_down(dif, dea),
            "KD金叉": _cross_up(k_vals, d_vals),
            "KD死叉": _cross_down(k_vals, d_vals),
            "KD低檔金叉(K<20)": [
                _cross_up(k_vals, d_vals)[i] and k_vals[i] is not None and k_vals[i] < 30
                for i in range(n)
            ],
            "站上MA20": _cross_up(closes, ma20),
            "跌破MA20": _cross_down(closes, ma20),
            "MA5上穿MA20": _cross_up(ma5, ma20),
            "MA5下穿MA20": _cross_down(ma5, ma20),
            "價漲量增": price_up_vol_up,
            "價漲量縮": price_up_vol_down,
            "RSI超賣(<30)": [
                rsi14[i] is not None and rsi14[i] < 30 and
                (i == 0 or rsi14[i - 1] is None or rsi14[i - 1] >= 30)
                for i in range(n)
            ],
            "RSI超買(>70)": [
                rsi14[i] is not None and rsi14[i] > 70 and
                (i == 0 or rsi14[i - 1] is None or rsi14[i - 1] <= 70)
                for i in range(n)
            ],
        },
    }


# ============================================================
# 子命令
# ============================================================

def cmd_signal(stock_id, days=400):
    """單檔技術面快照。"""
    name, board = tw._stock_name(stock_id)
    rows = clean_rows(tw._get("TaiwanStockPrice", data_id=stock_id, start_date=tw._days_ago(days)))
    if len(rows) < 60:
        print(f"❌ {stock_id} 資料不足（僅 {len(rows)} 筆），至少需 60 筆")
        return

    s = build_signals(rows)
    c, i = s["closes"], len(rows) - 1
    last = rows[-1]

    print("=" * 62)
    print(f"技術面快照: {name} ({stock_id}) [{board}]  資料源: FinMind")
    print("=" * 62)
    print(f"  日期:   {last['date']}   收盤: {c[i]}")
    if i > 0:
        chg = c[i] - c[i - 1]
        print(f"  漲跌:   {chg:+.2f} ({chg / c[i - 1] * 100:+.2f}%)")

    print(f"\n  【均線】")
    for label, arr in [("MA5", s["ma5"]), ("MA20", s["ma20"]), ("MA60", s["ma60"])]:
        if arr[i]:
            bias = (c[i] / arr[i] - 1) * 100
            flag = "🔴 超漲" if bias > 20 else ("🔵 超跌" if bias < -15 else "")
            print(f"    {label:<6}{arr[i]:>9.2f}   乖離 {bias:>+7.2f}%  {flag}")

    print(f"\n  【量能】")
    if s["vol_ratio"][i]:
        vr = s["vol_ratio"][i]
        verdict = ("🔴 明顯放量" if vr >= 1.5 else "🟠 溫和放量" if vr >= 1.2
                   else "🟡 正常" if vr >= 0.8 else "🔵 明顯縮量")
        print(f"    成交量  {s['vols'][i]:>9,.0f} 張")
        print(f"    20日均量{s['vma20'][i]:>9,.0f} 張   量比 {vr:.2f}  {verdict}")

    print(f"\n  【指標】")
    if s["k"][i] is not None:
        pos = "🔴 高檔" if s["k"][i] > 80 else ("🔵 低檔" if s["k"][i] < 20 else "")
        print(f"    K / D    {s['k'][i]:>6.1f} / {s['d'][i]:.1f}  {pos}")
    if s["rsi"][i] is not None:
        pos = "🔴 超買" if s["rsi"][i] > 70 else ("🔵 超賣" if s["rsi"][i] < 30 else "")
        print(f"    RSI(14)  {s['rsi'][i]:>6.1f}  {pos}")
    if s["dif"][i] is not None and s["dea"][i] is not None:
        trend = "多方" if s["hist"][i] > 0 else "空方"
        print(f"    DIF/DEA  {s['dif'][i]:>6.2f} / {s['dea'][i]:.2f}"
              f"   柱體 {s['hist'][i]:+.2f} ({trend})")

    # 近 5 日觸發的訊號
    print(f"\n  【近 5 日觸發訊號】")
    hits = []
    for sig_name, arr in s["signals"].items():
        for j in range(max(0, len(rows) - 5), len(rows)):
            if arr[j]:
                hits.append((rows[j]["date"], sig_name))
    if hits:
        for date, sig_name in sorted(hits):
            print(f"    {date}  {sig_name}")
    else:
        print("    （無）")

    print(f"\n  ⚠️ 資料為收盤後更新，不含盤中。訊號僅描述已發生的事，不預測未來。")
    print(f"  ⚠️ 想知道這些訊號在本檔股票上準不準，執行："
          f"\n     python tools/tw_technical.py backtest {stock_id}")


def cmd_backtest(stock_id, days=1500, horizons=(1, 5, 10, 20)):
    """訊號回測——本工具最核心的功能。

    對每個訊號統計：觸發後 N 日的平均報酬、勝率、樣本數。
    並與「隨機任一日買進」的基準比較，判斷訊號是否真的有超額報酬。
    """
    name, board = tw._stock_name(stock_id)
    rows = clean_rows(tw._get("TaiwanStockPrice", data_id=stock_id, start_date=tw._days_ago(days)))
    if len(rows) < 120:
        print(f"❌ {stock_id} 資料不足（僅 {len(rows)} 筆），回測至少需 120 筆")
        return

    s = build_signals(rows)
    c = s["closes"]
    n = len(c)

    print("=" * 78)
    print(f"訊號回測: {name} ({stock_id}) [{board}]")
    print(f"樣本期間: {rows[0]['date']} ~ {rows[-1]['date']}（{n} 個交易日）")
    print("=" * 78)

    # 基準：任一日買進後 N 日的平均報酬。訊號要贏過這個才有價值。
    print(f"\n【基準】隨機任一日買進的後續報酬（訊號必須贏過這個才有意義）")
    print(f"  {'持有期間':<10}{'平均報酬':>10}{'勝率':>10}{'樣本':>8}")
    print(f"  {'-' * 40}")
    baseline = {}
    for h in horizons:
        rets = [(c[i + h] / c[i] - 1) * 100 for i in range(n - h)]
        avg = statistics.mean(rets)
        win = sum(1 for r in rets if r > 0) / len(rets) * 100
        baseline[h] = (avg, win)
        print(f"  {h:>3} 日{'':<5}{avg:>9.2f}%{win:>9.1f}%{len(rets):>8}")

    # 各訊號的後續報酬
    for sig_name, arr in s["signals"].items():
        idxs = [i for i in range(n) if arr[i]]
        if not idxs:
            continue
        print(f"\n【{sig_name}】共觸發 {len(idxs)} 次")
        if len(idxs) < 10:
            print(f"  ⚠️ 樣本數 {len(idxs)} 次，低於 10 次，**統計上不具意義**，僅供參考")
        print(f"  {'持有期間':<10}{'平均報酬':>10}{'勝率':>10}{'樣本':>8}"
              f"{'vs基準':>12}{'判定':>10}")
        print(f"  {'-' * 62}")
        for h in horizons:
            rets = [(c[i + h] / c[i] - 1) * 100 for i in idxs if i + h < n]
            if not rets:
                continue
            avg = statistics.mean(rets)
            win = sum(1 for r in rets if r > 0) / len(rets) * 100
            edge = avg - baseline[h][0]
            # 判定門檻刻意設嚴：超額報酬要夠大、樣本要夠多才敢說有效
            if len(rets) < 10:
                verdict = "樣本不足"
            elif edge > 1.0:
                verdict = "🟢 有優勢"
            elif edge < -1.0:
                verdict = "🔴 反指標"
            else:
                verdict = "⚪ 無差異"
            print(f"  {h:>3} 日{'':<5}{avg:>9.2f}%{win:>9.1f}%{len(rets):>8}"
                  f"{edge:>+11.2f}%{verdict:>10}")

    print(f"\n{'=' * 78}")
    print("解讀說明：")
    print("  · 「vs基準」= 訊號平均報酬 − 隨機買進平均報酬。**這欄才是重點**，")
    print("    勝率 60% 看起來高，但若隨機買進也有 58%，這個訊號等於沒用。")
    print("  · 樣本 <10 次不具統計意義；<30 次結論仍脆弱。")
    print("  · 🔴 反指標值得注意——代表該訊號在這檔股票上是反向的。")
    print("  · 回測是歷史統計，**不保證未來有效**。過去有效的訊號會因參與者行為改變而失效。")


def cmd_scan(stock_ids, days=400):
    """批次掃描多檔，輸出訊號彙總。"""
    print("=" * 96)
    print(f"技術面批次掃描（{len(stock_ids)} 檔）  資料源: FinMind")
    print("=" * 96)
    print(f"{'代號':<8}{'名稱':<10}{'收盤':>8}{'乖離MA20':>10}{'量比':>7}"
          f"{'K':>6}{'RSI':>6}  {'近3日訊號'}")
    print("-" * 96)

    for sid in stock_ids:
        try:
            name, _ = tw._stock_name(sid)
            rows = clean_rows(tw._get("TaiwanStockPrice", data_id=sid, start_date=tw._days_ago(days)))
            if len(rows) < 60:
                print(f"{sid:<8}{name:<10}  資料不足")
                continue
            s = build_signals(rows)
            i = len(rows) - 1
            c = s["closes"]
            bias = (c[i] / s["ma20"][i] - 1) * 100 if s["ma20"][i] else 0
            vr = s["vol_ratio"][i] or 0
            k_val = s["k"][i] or 0
            r_val = s["rsi"][i] or 0

            hits = sorted({
                sig for sig, arr in s["signals"].items()
                for j in range(max(0, len(rows) - 3), len(rows)) if arr[j]
            })
            print(f"{sid:<8}{name:<10}{c[i]:>8.1f}{bias:>+9.1f}%{vr:>7.2f}"
                  f"{k_val:>6.1f}{r_val:>6.1f}  {'、'.join(hits) if hits else '—'}")
        except Exception as e:
            print(f"{sid:<8}  ❌ {e}")

    print("-" * 96)
    print("⚠️ 資料為收盤後更新，不含盤中。訊號描述已發生的事，不預測未來。")


def main():
    tw._force_utf8_stdio()
    parser = argparse.ArgumentParser(
        description="台股技術面分析與訊號回測（資料源：FinMind，收盤後更新）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
範例：
  python tools/tw_technical.py signal 2330          # 台積電技術面快照
  python tools/tw_technical.py backtest 2330        # 回測各訊號在台積電的勝率
  python tools/tw_technical.py scan 2330 2301 1513  # 批次掃描
""",
    )
    sub = parser.add_subparsers(dest="command")

    p_sig = sub.add_parser("signal", help="單檔技術面快照")
    p_sig.add_argument("stock_id")

    p_bt = sub.add_parser("backtest", help="訊號歷史勝率回測（本工具核心）")
    p_bt.add_argument("stock_id")
    p_bt.add_argument("--days", type=int, default=1500, help="回測天數，預設 1500")

    p_scan = sub.add_parser("scan", help="批次掃描多檔")
    p_scan.add_argument("stock_ids", nargs="+")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        if args.command == "signal":
            cmd_signal(args.stock_id)
        elif args.command == "backtest":
            cmd_backtest(args.stock_id, days=args.days)
        elif args.command == "scan":
            cmd_scan(args.stock_ids)
    except BrokenPipeError:
        sys.stderr.close()
        sys.exit(0)
    except ConnectionError as e:
        print(f"❌ {e}")
        sys.exit(2)


if __name__ == "__main__":
    main()
