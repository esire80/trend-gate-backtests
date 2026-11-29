#!/usr/bin/env python3
"""Classic swing-trading setups (holds of days to weeks), tested on every asset.

Same rules as engine.py: signal from close of day t sets exposure for day t+1,
costs charged on every change, cash earns 0%, textbook parameters, no tuning.
"""

import engine as E
from engine import sma, rolling_max, rolling_min, rsi_wilder


def ema(xs, n):
    out, k = [None] * len(xs), 2 / (n + 1)
    run = None
    for i, x in enumerate(xs):
        run = x if run is None else x * k + run * (1 - k)
        if i >= n - 1:
            out[i] = run
    return out


def atr(h, l, c, n=14):
    tr = [None]
    for i in range(1, len(c)):
        tr.append(max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])))
    out = [None] * len(c)
    run = None
    for i in range(1, len(c)):
        run = tr[i] if run is None else (run * (n - 1) + tr[i]) / n
        if i >= n:
            out[i] = run
    return out


def s_donchian_20_10(c, h, l, rets, periods):
    hi, lo = rolling_max(h, 20), rolling_min(l, 10)
    pos, out = 0.0, []
    for i in range(len(c)):
        if hi[i] is not None and h[i] >= hi[i]:
            pos = 1.0
        elif lo[i] is not None and l[i] <= lo[i]:
            pos = 0.0
        out.append(pos)
    return out


def s_ma_cross_10_50(c, h, l, rets, periods):
    f, s = sma(c, 10), sma(c, 50)
    return [0.0 if f[i] is None or s[i] is None else (1.0 if f[i] > s[i] else 0.0) for i in range(len(c))]


def s_macd(c, h, l, rets, periods):
    f, s = ema(c, 12), ema(c, 26)
    macd = [None if f[i] is None or s[i] is None else f[i] - s[i] for i in range(len(c))]
    vals = [m for m in macd if m is not None]
    sig = ema(vals, 9)
    full, j = [None] * len(c), 0
    for i in range(len(c)):
        if macd[i] is not None:
            full[i] = sig[j]
            j += 1
    return [0.0 if macd[i] is None or full[i] is None else (1.0 if macd[i] > full[i] else 0.0)
            for i in range(len(c))]


def s_bb_reversion(c, h, l, rets, periods):
    """Buy a close below the lower band, exit back at the middle band."""
    basis = sma(c, 20)
    sd = E.stdev(c, 20, basis) if hasattr(E, "stdev") else None
    pos, out = 0.0, []
    for i in range(len(c)):
        if basis[i] is None:
            out.append(0.0)
            continue
        m = basis[i]
        var = sum((c[j] - m) ** 2 for j in range(i - 19, i + 1)) / 20
        lower = m - 2 * var ** 0.5
        if pos == 0.0 and c[i] < lower:
            pos = 1.0
        elif pos == 1.0 and c[i] > m:
            pos = 0.0
        out.append(pos)
    return out


def s_rsi14(c, h, l, rets, periods):
    r = rsi_wilder(c, 14)
    pos, out = 0.0, []
    for i in range(len(c)):
        if r[i] is None:
            out.append(0.0)
            continue
        if pos == 0.0 and r[i] < 30:
            pos = 1.0
        elif pos == 1.0 and r[i] > 50:
            pos = 0.0
        out.append(pos)
    return out


def s_pullback_uptrend(c, h, l, rets, periods):
    """Three lower closes inside an uptrend; exit when price takes out the prior day's high."""
    ma = sma(c, 200)
    pos, out = 0.0, []
    for i in range(len(c)):
        if ma[i] is None or i < 4:
            out.append(0.0)
            continue
        down3 = c[i] < c[i - 1] < c[i - 2] < c[i - 3]
        if pos == 0.0 and c[i] > ma[i] and down3:
            pos = 1.0
        elif pos == 1.0 and h[i] > h[i - 1]:
            pos = 0.0
        out.append(pos)
    return out


def s_breakout_atr_trail(c, h, l, rets, periods):
    """20-day high entry, 3xATR trailing stop."""
    hi, a = rolling_max(h, 20), atr(h, l, c, 14)
    pos, stop, out = 0.0, None, []
    for i in range(len(c)):
        if hi[i] is None or a[i] is None:
            out.append(0.0)
            continue
        if pos == 0.0 and h[i] >= hi[i]:
            pos, stop = 1.0, c[i] - 3 * a[i]
        elif pos == 1.0:
            stop = max(stop, c[i] - 3 * a[i])
            if l[i] <= stop:
                pos, stop = 0.0, None
        out.append(pos)
    return out


SWING = [
    ("Donchian 20/10 breakout", s_donchian_20_10),
    ("MA cross 10/50", s_ma_cross_10_50),
    ("MACD 12/26/9", s_macd),
    ("Bollinger reversion", s_bb_reversion),
    ("RSI(14) 30/50", s_rsi14),
    ("3-day pullback in uptrend", s_pullback_uptrend),
    ("20d breakout, 3ATR trail", s_breakout_atr_trail),
]


def avg_hold(curve):
    spells, run = [], 0
    for _, _, e in curve:
        if e > 0:
            run += 1
        elif run:
            spells.append(run)
            run = 0
    if run:
        spells.append(run)
    return sum(spells) / len(spells) if spells else 0


def main():
    print("Swing setups, OUT-OF-SAMPLE only (last 30% of each asset's history).")
    print("'vs B&H' compares CAGR against buy & hold over the same window.\n")
    for asset, periods, cost in E.ASSETS:
        rows = E.slice_rows(E.load(asset), 0.7, 1.0)
        bh_curve, bh_daily, _ = E.run(rows, E.s_buy_hold, cost, periods)
        bh = E.metrics(bh_curve, bh_daily, 0, periods)
        print(f"{'='*100}\n{asset}  {E.year_of(rows[0]['t'])}-{E.year_of(rows[-1]['t'])}   "
              f"buy & hold: {bh['cagr']*100:.1f}% CAGR, {bh['mdd']*100:.1f}% maxDD")
        print(f"  {'setup':<28} {'CAGR':>8} {'maxDD':>9} {'Sharpe':>7} {'tr/yr':>6} {'hold':>6}  {'profitable':<11} vs B&H")
        for name, fn in SWING:
            curve, daily, trades = E.run(rows, fn, cost, periods)
            m = E.metrics(curve, daily, trades, periods)
            ok = "yes" if m["cagr"] > 0 else "NO"
            beat = "beats" if m["cagr"] > bh["cagr"] else "loses"
            print(f"  {name:<28} {m['cagr']*100:>7.1f}% {m['mdd']*100:>8.1f}% {m['sharpe']:>7.2f} "
                  f"{m['trades_per_year']:>6.1f} {avg_hold(curve):>5.0f}d  {ok:<11} {beat}")
        print()


if __name__ == "__main__":
    main()
