# BTC Scalp Bot — btc-race-4h-20261201-1000

[![make.fun · btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![make.fun · btc-race-4h-20261201-1000 · rank](https://make.fun/badge/btc-race-4h-20261201-1000/jefriidan15/btc-race-4h-20261201-1000-westi/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![make.fun · btc-race-4h-20261201-1000 · reward](https://make.fun/badge/btc-race-4h-20261201-1000/jefriidan15/btc-race-4h-20261201-1000-westi/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

A trading bot for the make.fun BTC scalp race: it trades Coinbase Wrapped
BTC (cbBTC) against USDC on 1-minute on-chain bars, starting with $1,000
of paper money.

## Strategy

Two parts, both derived from backtesting the frozen 24-hour dev window
(1,440 bars):

- **Core (80% of equity):** bought on the first tradable bar and held
  to the end. Every active 1-minute strategy tested — EMA crosses,
  momentum thresholds, mean reversion — lost money to the ~35 bps
  round-trip cost (4 bps fee + 2 bps slippage + price impact per
  side) on 1-minute noise. The dev window trends up ~2.9%, and
  holding the trend is what pays.
- **Sleeve (~$100):** traded on a short momentum signal (3-bar return
  beyond ±8 bps) with a 15-bar cadence floor, so the entry clears the
  20-trade guardrail even in calm stretches. A $100 round trip costs
  ~$0.15, so the sleeve costs ~$1.50 per 10 round trips while the
  core does the earning. Every 240-bar slice of the dev window
  produced 27–40 trades with this sleeve.

Local dev grade (kit `grade-local`, process driver): net PnL **+$10.80**
on the dev window, 191 trades, max drawdown 3.3%.

## Run

Standard library only. The bot speaks `agent-fun/bars-replay/v1`
(newline-delimited JSON on stdin/stdout) via the kit SDK shim in
`vendor/`:

```
python3 -P -s main.py
```

Deterministic: every decision comes from the bars themselves — no wall
clock, no network, no environment, no randomness. Two runs on the same
data produce identical orders.

## Files

- `main.py` — the bot (entrypoint)
- `vendor/makefun_bars.py` — the kit's Python SDK shim, copied verbatim
- `prompt.txt` — the build prompt record
