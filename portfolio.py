#!/usr/bin/env python3
"""Multi-asset portfolios, aligned on the US equity calendar.

Same honesty rules as engine.py: signal from close of day t sets exposure for day t+1,
costs on every exposure change, cash earns 0%, textbook parameters only.
"""

import json
import math
from datetime import datetime, timezone

import engine as E

COST = {"SPY": 5, "QQQ": 5, "GLD": 5, "BTCUSD": 10, "ETHUSD": 10, "MSTR": 5}
PERIODS = 252


def day(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def series(name):
    return {day(r["t"]): r for r in E.load(name)}


def aligned(names, start=None):
    """Master calendar = SPY trading days; other assets forward-filled onto it."""
    data = {n: series(n) for n in names}
    spy = sorted(series("SPY").keys())
    first = max(min(d.keys()) for d in data.values())
    if start:
        first = max(first, start)
    cal = [d for d in spy if d >= first]

    out = {}
    for n, s in data.items():
        rows, last = [], None
        for d in cal:
            last = s.get(d, last)
            rows.append(last)
        out[n] = rows
    keep = [i for i in range(len(cal)) if all(out[n][i] for n in names)]
    cal = [cal[i] for i in keep]
    for n in names:
        out[n] = [out[n][i] for i in keep]
    return cal, out


def exposures(rows, signal):
    c = [r["c"] for r in rows]
    h = [r["h"] for r in rows]
    l = [r["l"] for r in rows]
    rets = [None] + [c[i] / c[i - 1] - 1 for i in range(1, len(c))]
    return signal(c, h, l, rets, PERIODS), c


def run_portfolio(cal, data, weights, signal, port_vol_target=None, cap=1.0):
    names = list(weights)
    expo, closes = {}, {}
    for n in names:
        expo[n], closes[n] = exposures(data[n], signal)

    equity, prev = 1.0, {n: 0.0 for n in names}
    curve, daily = [], []
    port_rets = []
    for i in range(len(cal) - 1):
        w = {n: weights[n] * (expo[n][i] or 0.0) for n in names}

        # optional portfolio-level volatility governor
        if port_vol_target and len(port_rets) >= 20:
            recent = port_rets[-20:]
            m = sum(recent) / len(recent)
            sd = math.sqrt(sum((x - m) ** 2 for x in recent) / (len(recent) - 1))
            vol = sd * math.sqrt(PERIODS)
            k = min(cap, port_vol_target / vol) if vol > 0 else cap
            w = {n: v * k for n, v in w.items()}

        for n in names:
            turn = abs(w[n] - prev[n])
            if turn > 1e-9:
                equity *= (1 - turn * COST[n] / 10000)
            prev[n] = w[n]

        r = sum(w[n] * (closes[n][i + 1] / closes[n][i] - 1) for n in names)
        equity *= (1 + r)
        port_rets.append(r)
        daily.append(r)
        ts = int(datetime.strptime(cal[i + 1], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
        curve.append((ts, equity, sum(w.values())))
    return curve, daily


def show(label, curve, daily):
    m = E.metrics(curve, daily, 0, PERIODS)
    print(f"  {label:<40} {m['cagr']*100:>7.1f}% {m['mdd']*100:>8.1f}% {m['sharpe']:>7.2f} "
          f"{m['calmar']:>7.2f} {m['exposure']*100:>7.0f}%")
    return m


HEAD = f"  {'portfolio':<40} {'CAGR':>8} {'maxDD':>9} {'Sharpe':>7} {'Calmar':>7} {'inMkt':>8}"

MIXES = {
    "60 SPY / 20 QQQ / 20 GLD": {"SPY": 0.6, "QQQ": 0.2, "GLD": 0.2},
    "40 SPY / 20 QQQ / 20 GLD / 20 BTC": {"SPY": 0.4, "QQQ": 0.2, "GLD": 0.2, "BTCUSD": 0.2},
    "45 SPY / 25 QQQ / 20 GLD / 10 BTC": {"SPY": 0.45, "QQQ": 0.25, "GLD": 0.2, "BTCUSD": 0.1},
}


def section(title, cal, data, signal, vol_target=None):
    print(f"\n{title}\n{HEAD}")
    for label, w in MIXES.items():
        names = list(w)
        sub = {n: data[n] for n in names}
        curve, daily = run_portfolio(cal, sub, w, signal, vol_target)
        show(label, curve, daily)


def main():
    names = ["SPY", "QQQ", "GLD", "BTCUSD"]
    cal, data = aligned(names)
    print(f"common period: {cal[0]} -> {cal[-1]}  ({len(cal)} trading days)")

    section("A. buy & hold, daily rebalance", cal, data, E.s_buy_hold)
    section("B. each sleeve gated by its own SMA200", cal, data, E.s_sma_trend)
    section("C. SMA200 gate + 15% vol target per sleeve", cal, data, E.s_trend_voltarget)
    section("D. SMA200 gate + 10% portfolio vol governor", cal, data, E.s_sma_trend, vol_target=0.10)

    # split the common period in half to see whether it holds up in the later years
    half = len(cal) // 2
    for label, sl in [("FIRST HALF", slice(0, half)), ("SECOND HALF", slice(half, len(cal)))]:
        c2 = cal[sl]
        d2 = {n: data[n][sl] for n in names}
        print(f"\n### {label}  {c2[0]} -> {c2[-1]}")
        section("   buy & hold", c2, d2, E.s_buy_hold)
        section("   SMA200 gate + 10% portfolio vol governor", c2, d2, E.s_sma_trend, vol_target=0.10)


if __name__ == "__main__":
    main()
