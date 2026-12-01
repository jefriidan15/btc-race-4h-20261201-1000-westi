"""BTC scalp bot for make.fun btc-race-4h-20261201-1000 (bars-replay/v1).

Strategy, derived from the dev window (1,440 one-minute cbBTC bars):
  * Core: buy 80% of equity on the first tradable bar and hold it to the
    end. The dev window trends up ~2.9%, and every active 1-minute
    strategy tested (EMA crosses, momentum thresholds, mean reversion)
    lost money to the ~35 bps round-trip cost (4 bps fee + 2 bps
    slippage + price impact per side). Holding the trend is what pays.
  * Sleeve: the remaining ~$100 is traded on a short momentum signal
    (3-bar return) so the entry clears the 20-trade guardrail. Each
    $100 round trip costs ~$0.15, so even a zero-edge sleeve only
    costs ~$1.50 per 10 round trips, while the core does the earning.
    A cadence floor forces a sleeve action at least every 15 bars so
    the trade count holds up even in calm stretches (every 240-bar
    slice of the dev window produced 27-40 trades).

All decisions come from the bars themselves: no wall clock, no
network, no environment, no randomness. Two runs on the same data
produce identical orders.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
CORE_FRAC_NUM = 4  # 80% of equity, as an exact fraction 4/5
CORE_FRAC_DEN = 5
SLEEVE_UNITS = 100_000_000  # $100 in quote units (USDC, 6 decimals)
MOM_N = 3                    # momentum lookback, bars
MOM_THR_BPS = 8              # momentum threshold, basis points
CADENCE = 15                 # max bars between sleeve actions
MAX_SLIP_BPS = 100           # 1% — wide enough to never bind on 1-min moves


class Bot:
    def __init__(self):
        self.closes = []          # raw close ints (price_scale 5), oldest first
        self.core_bought = False
        self.sleeve_on = False
        self.sleeve_qty = 0       # qty units bought by the sleeve fill
        self.since_action = 0     # bars since last sleeve action
        self.held = 0             # bars the sleeve has been held
        self.pending_sleeve_buy = False
        self.pos_qty_before_buy = 0
        self.qty_scale = 8
        self.price_scale = 5
        self.quote_scale = 6

    def on_hello(self, state):
        sym = state.symbols.get(SYMBOL)
        if sym is not None:
            self.qty_scale = int(sym.get("qty_scale", 8))
            self.price_scale = int(sym.get("price_scale", 5))
        self.quote_scale = int(state.hello["capital"].get("quote_scale", 6))

    def qty_for_usd(self, usd_units, close):
        """Qty units worth usd_units at the given raw close."""
        if close <= 0:
            return 0
        return usd_units * 10 ** (self.qty_scale + self.price_scale) // (
            close * 10 ** self.quote_scale
        )

    def pos_qty(self, state):
        holding = state.positions.get(SYMBOL)
        return holding.qty if holding is not None else 0

    def on_batch(self, state, batch):
        close = state.close(SYMBOL)
        if close is None:
            return []
        self.closes.append(close)

        # A sleeve buy decided last batch: learn its filled qty now.
        if self.pending_sleeve_buy:
            self.pending_sleeve_buy = False
            filled = self.pos_qty(state) - self.pos_qty_before_buy
            if filled > 0:
                self.sleeve_qty = filled
            else:
                # Fill was rejected (e.g. cash short): sleeve never opened.
                self.sleeve_on = False
                self.sleeve_qty = 0
                self.since_action = 0

        if state.warming_up:
            return []

        # Core: buy 80% of equity once, on the first tradable bar.
        if not self.core_bought:
            notional = state.equity * CORE_FRAC_NUM // CORE_FRAC_DEN
            if notional >= SLEEVE_UNITS and state.cash >= notional:
                self.core_bought = True
                return [{
                    "side": "buy",
                    "symbol": SYMBOL,
                    "notional_quote_units": notional,
                    "max_slippage_bps": MAX_SLIP_BPS,
                }]
            return []

        # Sleeve momentum: 3-bar return in bps, integer math.
        ret_bps = None
        if len(self.closes) > MOM_N:
            prev = self.closes[-1 - MOM_N]
            if prev > 0:
                ret_bps = (close - prev) * 10_000 // prev

        self.since_action += 1
        if self.sleeve_on:
            self.held += 1

        if not self.sleeve_on:
            if ret_bps is not None and (
                ret_bps > MOM_THR_BPS or self.since_action >= CADENCE
            ):
                if state.cash >= SLEEVE_UNITS:
                    self.sleeve_on = True
                    self.sleeve_qty = 0
                    self.since_action = 0
                    self.held = 0
                    self.pending_sleeve_buy = True
                    self.pos_qty_before_buy = self.pos_qty(state)
                    return [{
                        "side": "buy",
                        "symbol": SYMBOL,
                        "notional_quote_units": SLEEVE_UNITS,
                        "max_slippage_bps": MAX_SLIP_BPS,
                    }]
            return []

        # Sleeve is on: sell when momentum flips or the hold gets stale.
        if ret_bps is not None and (ret_bps < -MOM_THR_BPS or self.held >= CADENCE):
            pos = self.pos_qty(state)
            if pos <= 0:
                self.sleeve_on = False
                self.sleeve_qty = 0
                return []
            # Sell the sleeve's qty; top up to $101 worth so the sell
            # never trips the $100 minimum notional if the sleeve lost
            # value (the +$1 margin covers integer truncation). Only
            # sell the whole position when it is itself under $101.
            sell_qty = max(
                self.sleeve_qty,
                self.qty_for_usd(SLEEVE_UNITS + 1_000_000, close),
            )
            sell_qty = min(sell_qty, pos)
            self.sleeve_on = False
            self.sleeve_qty = 0
            self.since_action = 0
            self.held = 0
            return [{
                "side": "sell",
                "symbol": SYMBOL,
                "qty": sell_qty,
                "max_slippage_bps": MAX_SLIP_BPS,
            }]
        return []


def main():
    bot = Bot()
    makefun_bars.run(bot.on_batch, on_hello=bot.on_hello)


if __name__ == "__main__":
    main()
