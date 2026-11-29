#!/usr/bin/env python3
"""Daily backtest engine. Stdlib only.

Conventions that keep the results honest:
  * A signal computed from the close of day t sets exposure for day t+1's return.
    Nothing can see the bar it trades on.
  * Costs are charged on every change in exposure (turnover x cost_bps).
  * Cash earns 0% while out of the market. That understates every timing strategy,
    so any strategy that wins here wins by more in reality.
  * Parameters are the textbook defaults. Nothing is tuned to this data.
"""

import json
import math
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
TRADING_DAYS = 365  # crypto; overridden per asset


def load(name):
    rows = json.loads((DATA / f"{name}.json").read_text())
    rows.sort(key=lambda r: r["t"])
    return rows


def year_of(ts):
    return datetime.fromtimestamp(ts, timezone.utc).year


# ---------- indicators ----------

def sma(xs, n):
    out, total = [None] * len(xs), 0.0
    for i, x in enumerate(xs):
        total += x
        if i >= n:
            total -= xs[i - n]
        if i >= n - 1:
            out[i] = total / n
    return out


def rolling_max(xs, n):
    return [None if i < n - 1 else max(xs[i - n + 1:i + 1]) for i in range(len(xs))]


def rolling_min(xs, n):
    return [None if i < n - 1 else min(xs[i - n + 1:i + 1]) for i in range(len(xs))]


def rsi_wilder(c, n=14):
    out = [None] * len(c)
    ag = al = 0.0
    for i in range(1, len(c)):
        ch = c[i] - c[i - 1]
        g, l = max(ch, 0.0), max(-ch, 0.0)
        if i <= n:
            ag += g / n
            al += l / n
            if i == n:
                out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
        else:
            ag = (ag * (n - 1) + g) / n
            al = (al * (n - 1) + l) / n
            out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def realized_vol(rets, n, periods):
    out = [None] * len(rets)
    for i in range(len(rets)):
        w = [r for r in rets[i - n + 1:i + 1] if r is not None]
        if len(w) < n:
            continue
        m = sum(w) / n
        out[i] = math.sqrt(sum((x - m) ** 2 for x in w) / (n - 1)) * math.sqrt(periods)
    return out


# ---------- strategies: each returns target exposure per day ----------

def s_buy_hold(c, h, l, rets, periods):
    return [1.0] * len(c)


def s_sma_trend(c, h, l, rets, periods, n=200):
    ma = sma(c, n)
    return [0.0 if ma[i] is None else (1.0 if c[i] > ma[i] else 0.0) for i in range(len(c))]


def s_tsmom(c, h, l, rets, periods, n=252):
    return [0.0 if i < n else (1.0 if c[i] > c[i - n] else 0.0) for i in range(len(c))]


def s_donchian(c, h, l, rets, periods, entry=50, exit_=25):
    hi, lo = rolling_max(h, entry), rolling_min(l, exit_)
    pos, out = 0.0, []
    for i in range(len(c)):
        if hi[i] is not None and h[i] >= hi[i]:
            pos = 1.0
        elif lo[i] is not None and l[i] <= lo[i]:
            pos = 0.0
        out.append(pos)
    return out


def s_rsi2_dip(c, h, l, rets, periods, n=200):
    """Connors-style: only buy dips inside an uptrend."""
    ma200, ma5, rsi = sma(c, n), sma(c, 5), rsi_wilder(c, 2)
    pos, out = 0.0, []
    for i in range(len(c)):
        if ma200[i] is None or rsi[i] is None or ma5[i] is None:
            out.append(0.0)
            continue
        if pos == 0.0 and c[i] > ma200[i] and rsi[i] < 10:
            pos = 1.0
        elif pos == 1.0 and c[i] > ma5[i]:
            pos = 0.0
        out.append(pos)
    return out


def s_voltarget(c, h, l, rets, periods, target=0.15, cap=1.0):
    vol = realized_vol(rets, 20, periods)
    return [0.0 if vol[i] is None or vol[i] == 0 else min(cap, target / vol[i]) for i in range(len(c))]


def s_trend_voltarget(c, h, l, rets, periods, n=200, target=0.15, cap=1.0):
    trend = s_sma_trend(c, h, l, rets, periods, n)
    vt = s_voltarget(c, h, l, rets, periods, target, cap)
    return [trend[i] * vt[i] for i in range(len(c))]


# ---------- runner ----------

def run(rows, signal, cost_bps, periods):
    c = [r["c"] for r in rows]
    h = [r["h"] for r in rows]
    l = [r["l"] for r in rows]
    rets = [None] + [c[i] / c[i - 1] - 1 for i in range(1, len(c))]
    expo = signal(c, h, l, rets, periods)

    equity, curve, prev = 1.0, [], 0.0
    daily = []
    trades = 0
    for i in range(len(c) - 1):
        e = expo[i] or 0.0
        turn = abs(e - prev)
        if turn > 1e-9:
            equity *= (1 - turn * cost_bps / 10000)
            if (prev == 0) != (e == 0):
                trades += 1
        prev = e
        r = c[i + 1] / c[i] - 1
        equity *= (1 + e * r)
        daily.append(e * r)
        curve.append((rows[i + 1]["t"], equity, e))
    return curve, daily, trades


def metrics(curve, daily, trades, periods):
    if not curve:
        return None
    years = (curve[-1][0] - curve[0][0]) / (365.25 * 86400)
    end = curve[-1][1]
    cagr = end ** (1 / years) - 1 if years > 0 and end > 0 else -1
    peak, mdd = -1e9, 0.0
    for _, eq, _ in curve:
        peak = max(peak, eq)
        mdd = min(mdd, eq / peak - 1)
    m = sum(daily) / len(daily)
    sd = math.sqrt(sum((x - m) ** 2 for x in daily) / max(1, len(daily) - 1))
    sharpe = (m / sd * math.sqrt(periods)) if sd > 0 else 0.0
    expo = [e for _, _, e in curve]
    return {
        "years": years, "cagr": cagr, "mdd": mdd, "sharpe": sharpe,
        "final": end, "exposure": sum(expo) / len(expo),
        "trades_per_year": trades / years if years else 0,
        "calmar": cagr / abs(mdd) if mdd else float("inf"),
    }


def slice_rows(rows, frac_start, frac_end):
    a, b = int(len(rows) * frac_start), int(len(rows) * frac_end)
    return rows[a:b]


def fmt(name, m):
    if m is None:
        return f"{name:<26} (no data)"
    return (f"{name:<26} {m['cagr']*100:>7.1f}% {m['mdd']*100:>8.1f}% "
            f"{m['sharpe']:>7.2f} {m['calmar']:>7.2f} {m['exposure']*100:>7.0f}% "
            f"{m['trades_per_year']:>6.1f} {m['years']:>6.1f}y")


HEADER = f"{'strategy':<26} {'CAGR':>8} {'maxDD':>9} {'Sharpe':>7} {'Calmar':>7} {'inMkt':>8} {'tr/yr':>6} {'span':>7}"

STRATEGIES = [
    ("buy & hold", s_buy_hold),
    ("SMA200 trend", s_sma_trend),
    ("12-month momentum", s_tsmom),
    ("Donchian 50/25", s_donchian),
    ("RSI(2) dip in uptrend", s_rsi2_dip),
    ("vol target 15%", s_voltarget),
    ("SMA200 + vol target", s_trend_voltarget),
]

ASSETS = [("BTCUSD", 365, 10), ("ETHUSD", 365, 10), ("SPY", 252, 5),
          ("QQQ", 252, 5), ("GLD", 252, 5), ("MSTR", 252, 5)]


def main():
    for asset, periods, cost in ASSETS:
        rows = load(asset)
        print(f"\n{'='*104}\n{asset}  ({len(rows)} bars, {year_of(rows[0]['t'])}-{year_of(rows[-1]['t'])}, "
              f"cost {cost}bps/side, cash earns 0%)\n{'='*104}")
        for label, frac in [("IN-SAMPLE (first 70%)", (0.0, 0.7)), ("OUT-OF-SAMPLE (last 30%)", (0.7, 1.0))]:
            sub = slice_rows(rows, *frac)
            span = f"{year_of(sub[0]['t'])}-{year_of(sub[-1]['t'])}"
            print(f"\n  {label}  {span}\n  {HEADER}")
            for name, fn in STRATEGIES:
                curve, daily, trades = run(sub, fn, cost, periods)
                print("  " + fmt(name, metrics(curve, daily, trades, periods)))


if __name__ == "__main__":
    main()
