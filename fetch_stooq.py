#!/usr/bin/env python3
"""Daily equity/ETF bars from Stooq CSV (no key needed)."""
import csv, io, json, ssl, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
CTX = ssl.create_default_context()
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/146.0 Safari/537.36"}

def stooq(sym):
    url = f"https://stooq.com/q/d/l/?s={sym}&i=d"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, context=CTX, timeout=45) as r:
        text = r.read().decode()
    rows = []
    for row in csv.DictReader(io.StringIO(text)):
        try:
            t = int(datetime.strptime(row["Date"], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
            rows.append({"t": t, "o": float(row["Open"]), "h": float(row["High"]),
                         "l": float(row["Low"]), "c": float(row["Close"]),
                         "v": float(row.get("Volume") or 0)})
        except (ValueError, KeyError):
            continue
    return rows

if __name__ == "__main__":
    for name, sym in [("SPY", "spy.us"), ("QQQ", "qqq.us"), ("GLD", "gld.us"), ("MSTR", "mstr.us")]:
        p = DATA / f"{name}.json"
        if p.exists():
            print(f"{name}: cached"); continue
        rows = stooq(sym)
        if len(rows) < 500:
            print(f"{name}: only {len(rows)} rows, skipped"); continue
        p.write_text(json.dumps(rows))
        print(f"{name}: {len(rows)} bars  {time.strftime('%Y-%m-%d', time.gmtime(rows[0]['t']))} -> {time.strftime('%Y-%m-%d', time.gmtime(rows[-1]['t']))}")
        time.sleep(1)
