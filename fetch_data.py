#!/usr/bin/env python3
"""Download daily bars: crypto from Binance, everything else from Yahoo. Stdlib only."""
import json, ssl, time, urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
DATA.mkdir(exist_ok=True)
CTX = ssl.create_default_context()
UA = {"User-Agent": "Mozilla/5.0"}

def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, context=CTX, timeout=45) as r:
        return json.load(r)

def binance_daily(symbol):
    out, end = [], int(time.time() * 1000)
    while True:
        url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval=1d&limit=1000&endTime={end}"
        chunk = get(url)
        if not chunk: break
        out = chunk + out
        if len(chunk) < 1000: break
        end = chunk[0][0] - 1
        time.sleep(0.3)
    return [{"t": b[0] // 1000, "o": float(b[1]), "h": float(b[2]), "l": float(b[3]), "c": float(b[4]), "v": float(b[5])} for b in out]

def yahoo_daily(sym):
    url = (f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}"
           f"?period1=0&period2={int(time.time())}&interval=1d&events=div%2Csplit")
    j = get(url)["chart"]["result"][0]
    ts = j["timestamp"]; q = j["indicators"]["quote"][0]
    adj = j["indicators"].get("adjclose", [{}])[0].get("adjclose", q["close"])
    rows = []
    for i, t in enumerate(ts):
        if None in (q["open"][i], q["high"][i], q["low"][i], q["close"][i], adj[i]): continue
        # scale OHLC by the adjusted-close factor so splits/dividends don't fake signals
        f = adj[i] / q["close"][i]
        rows.append({"t": t, "o": q["open"][i]*f, "h": q["high"][i]*f, "l": q["low"][i]*f,
                     "c": adj[i], "v": q["volume"][i] or 0})
    return rows

if __name__ == "__main__":
    for name, fn, arg in [("BTCUSD", binance_daily, "BTCUSDT"), ("ETHUSD", binance_daily, "ETHUSDT"),
                          ("SPY", yahoo_daily, "SPY"), ("QQQ", yahoo_daily, "QQQ"),
                          ("GLD", yahoo_daily, "GLD"), ("MSTR", yahoo_daily, "MSTR")]:
        p = DATA / f"{name}.json"
        if p.exists():
            print(f"{name}: cached {len(json.loads(p.read_text()))} bars"); continue
        try:
            rows = fn(arg)
            p.write_text(json.dumps(rows))
            print(f"{name}: {len(rows)} bars  {time.strftime('%Y-%m-%d', time.gmtime(rows[0]['t']))} -> {time.strftime('%Y-%m-%d', time.gmtime(rows[-1]['t']))}")
        except Exception as e:
            print(f"{name}: FAILED {type(e).__name__}: {e}")
