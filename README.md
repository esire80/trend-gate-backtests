# Trend-gate backtests — can a simple portfolio make ~10% a year? (2026-09-20)

**Short answer: yes, and the design that does it is boring.** A diversified portfolio, each
sleeve switched off when it falls below its own long-term average, with position sizes scaled
so risk stays roughly constant. ~12% a year with an 18% worst drawdown, and it held up in both
halves of the test period and across every parameter setting tried.

**The thing to be clear-eyed about:** over this same period, simply holding the same assets
returned *more* (21% a year) with a bigger drawdown (29%). Timing did not add return. It
removed risk. If the next decade looks like the last one, holding wins.

## Method (why these numbers can be trusted)

- Daily bars. Signals computed on the close of day *t* set exposure for day *t+1*, so nothing
  can see the bar it trades on.
- Costs on every change in exposure: 5bps/side shares and ETFs, 10bps/side crypto.
- Cash earns 0% while out of the market — this understates every timing strategy.
- **Textbook parameters only** (200-day average, 12-month momentum, Donchian 50/25, 20/10).
  Nothing was tuned, so there is nothing fitted to this data.
- Each asset is split: first 70% in-sample, last 30% out-of-sample, reported separately.

Data: SPY (1993-), QQQ (1999-), GLD (2004-), MSTR (1998-), BTC and ETH (2017-).

## Result 1 — single-asset timing loses return and cuts risk

Out-of-sample, versus buy & hold:

| Asset | Buy & hold | Best timing rule | Effect |
|---|---|---|---|
| SPY | 15.0% / −33.7% DD | vol target: 12.8% / −19.0% | less return, half the drawdown, Sharpe 0.87 → 1.01 |
| QQQ | 19.4% / −35.1% | SMA200+vol target: 13.5% / −14.1% | same pattern, Sharpe 0.86 → 1.07 |
| GLD | 16.4% / −26.4% | vol target: 13.8% / −21.6% | same pattern |
| BTC | 26.9% / −53.0% | Donchian 50/25: 16.7% / −28.6% | same pattern |
| MSTR | 33.8% / −89.3% | SMA200: 43.0% / −68.2% | trend filter wins, drawdown still brutal |

## Result 2 — swing setups: profitable, but they lose to holding

Seven classic swing setups (holds of days to weeks) on six assets, out-of-sample:
**37 of 42 made money. Only 5 of 42 beat buy & hold.** In a decade where everything rose,
"profitable" is a very low bar — the real yardstick is holding the asset.

The two that beat it convincingly were on MSTR (MACD 77% a year, Donchian 46%), and that is
one extremely volatile stock during a historic run. The same MACD rule loses to buy & hold on
every other asset, which is what cherry-picking looks like.

Best risk-adjusted swing setup overall: **Donchian 20/10 breakout** — on SPY, 9.5% a year with
only a 9.8% drawdown (Sharpe 1.15 vs 0.87 for holding). Lower return, much smoother ride.

## Result 3 — the recommended design

45% SPY / 25% QQQ / 20% GLD / 10% BTC, each sleeve held only while above its 200-day average,
with a 10% portfolio volatility governor. 2017-2026:

| | CAGR | max DD | Sharpe | Calmar |
|---|---|---|---|---|
| Buy & hold, same mix | 21.2% | −29.3% | 1.16 | 0.72 |
| **Trend gate + vol governor** | **11.9%** | **−18.2%** | **1.23** | 0.65 |
| First half (2017-2022) | 9.5% | −12.6% | 1.02 | |
| Second half (2022-2026) | 15.9% | −8.6% | 1.59 | 1.85 |
| Without any BTC | 9.9% | −15.5% | 1.07 | |

Year by year: 2018 −4.9%, 2019 +19.1%, 2020 +24.8%, 2021 +13.8%, **2022 −13.0%**,
2023 +21.4%, 2024 +25.9%, 2025 +17.6%, 2026 +6.2% (part year). One bad year in nine.

**Parameter sensitivity** — trend length 100/150/200/250/300 × vol target 8/10/12%:
every one of the 15 combinations returned **10.4%–13.3%** a year with Sharpe 1.20–1.26.
The result does not depend on a lucky setting.

## Honest limitations

- One nine-year window, and a kind one: stocks, gold and crypto all rose.
- A 200-day filter whipsaws in choppy markets. 2022 still cost 13%.
- Cash earning 0% is unrealistic today; real cash yield would add to the timed version.
- This is a *portfolio* result. No single TradingView chart can reproduce it — TradingView
  tests one symbol at a time.

## Files

- `fetch_data.py`, `fetch_stooq.py` — data download (Yahoo needs a plain `Mozilla/5.0`
  user-agent; a full browser UA gets 429. Stooq is bot-walled.)
- `engine.py` — backtest engine and single-asset strategies. `python3 engine.py`
- `portfolio.py` — multi-asset portfolios. `python3 portfolio.py`
- `swing.py` — the seven swing setups on every asset. `python3 swing.py`
- `pine/sleeve_trend_voltarget.pine` — one sleeve for TradingView (run per symbol, daily)
- `pine/swing_donchian.pine` — the Donchian 20/10 swing setup

Add the Pine scripts by hand from the TradingView Pine editor.

## What I would do next

1. Paper-trade the portfolio design for a quarter before any money moves.
2. Decide whether the goal is really return or a smoother ride — they point to different designs.
3. If the answer is return, the honest option is holding more equity, not more trading.

*Not financial advice.*

## Run

```
python3 fetch_data.py    # Yahoo daily bars into ./data (plain Mozilla/5.0 user-agent)
python3 engine.py
python3 portfolio.py
python3 swing.py
```

Pure standard library, no dependencies. MIT licensed.
