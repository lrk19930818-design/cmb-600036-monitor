#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""招商银行 600036 分红股云端监控 (无本地依赖, 仅标准库)
档位: 43.90 / 42.60 / 41.00 / 38.50 建仓; 51.40 / 56.10 止盈
用法: python3 monitor.py          盘中, 触发才输出
      DAILY=1 python3 monitor.py  收盘日报, 总是输出
"""
import json, os, sys, datetime, urllib.request

DIV, BVPS = 2.09, 46.72
BUY = [("第1档 观察仓", 43.90, 500, 21950),
       ("第2档 主力仓", 42.60, 600, 25560),
       ("第3档 加仓",   41.00, 400, 16400),
       ("第4档 极端仓", 38.50, 200,  7700)]
SELL = [("止盈减1/3", 51.40), ("止盈减1/2", 56.10)]
KEY = {"01-04": "A股股权登记日：今天收盘前持有，才能拿到中期分红 1.043 元/股",
       "01-05": "除息日：股价自然下调约 1.043 元属正常除权，不是下跌"}
STATE, FLAG = "state.json", "alert.flag"

def cn_now():
    return datetime.datetime.utcnow() + datetime.timedelta(hours=8)

def fetch():
    """主源腾讯, 备源东方财富"""
    try:
        req = urllib.request.Request("https://qt.gtimg.cn/q=sh600036",
                                     headers={"User-Agent": "Mozilla/5.0"})
        f = urllib.request.urlopen(req, timeout=15).read().decode("gbk", "replace").split('"')[1].split("~")
        price = float(f[3])
        if price > 0:
            return price, float(f[32]), (float(f[46]) if f[46] else price / BVPS)
    except Exception:
        pass
    req = urllib.request.Request(
        "https://push2.eastmoney.com/api/qt/stock/get?secid=1.600036&fields=f43,f167,f170",
        headers={"User-Agent": "Mozilla/5.0"})
    d = json.load(urllib.request.urlopen(req, timeout=15))["data"]
    return d["f43"] / 100, d["f170"] / 100, d["f167"] / 100

def main():
    dt = cn_now(); today = dt.strftime("%Y-%m-%d")
    daily = os.environ.get("DAILY") == "1"
    if dt.weekday() >= 5:
        return 0
    try:
        price, chg_pct, pb = fetch()
    except Exception as e:
        if daily:
            print("取数失败: %s" % e)
        return 0
    yld = DIV / price * 100
    head = "招行 %.2f (%+.2f%%) 股息率%.2f%% PB%.2f" % (price, chg_pct, yld, pb)

    if daily:
        lines = [head]
        nxt = next((t for t in BUY if price > t[1]), None)
        if nxt:
            lines.append("下一档: %s @ %.2f（还需下跌 %.2f%%）"
                         % (nxt[0], nxt[1], (price - nxt[1]) / price * 100))
        else:
            lines.append("已进入建仓区间: %s" % next(t[0] for t in BUY if price <= t[1]))
        for k in sorted(KEY):
            d = (datetime.date.fromisoformat("2027-" + k) - dt.date()).days
            if 0 <= d <= 7:
                lines.append("关键日 %s(%d天后): %s" % (k, d, KEY[k]))
        print("\n".join(lines))
        open(FLAG, "w").write("1")
        return 0

    alerts = []
    if today[5:] in KEY:
        alerts.append(("关键日期", KEY[today[5:]]))
    for name, tp, sh, amt in BUY:
        if price <= tp:
            alerts.append((name, "现价 %.2f 进入建仓区间(<=%.2f)，买入 %d 股约 %d 元，股息率 %.2f%%"
                           % (price, tp, sh, amt, yld)))
            break
    for name, tp in SELL:
        if price >= tp:
            alerts.append((name, "现价 %.2f 触发止盈(>=%.2f)，按纪律减仓" % (price, tp)))
            break
    if chg_pct <= -3.0:
        alerts.append(("单日异动", "今日下跌 %.2f%%，留意基本面消息" % chg_pct))

    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    seen = st.get(today, [])
    fresh = [(n, m) for n, m in alerts if n not in seen]
    for n, _ in fresh:
        seen.append(n)
    json.dump({today: seen}, open(STATE, "w"), ensure_ascii=False)

    if fresh:
        print(head + "\n" + "\n".join("[%s] %s" % (n, m) for n, m in fresh))
        open(FLAG, "w").write("1")
    return 0

if __name__ == "__main__":
    sys.exit(main())