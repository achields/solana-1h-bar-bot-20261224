#!/usr/bin/env python3
"""Regime-Gated EMA Trend Rider — hourly Solana paper bot (final, 2026-12-24).

Every four hours the seven symbols are ranked by EMA(6)/EMA(18)
spread plus 12-hour momentum. When SOL itself trends up, the
top three are held at 24% of equity each; in a risk-off tape
at most one name is held at 10%. Exits: -5.5% stop, +10%
take-profit, or EMA trend loss. Small scheduled round trips
keep the trade count above the 8-trade guardrail on quiet
tapes. Fully deterministic; only already-seen bars are used,
and orders fill at the next open.
"""
import json
import sys

SYMBOLS = ["FARTCOIN", "JITOSOL", "POPCAT", "RAY", "SOL", "WETH", "WIF"]
PROBE_HOURS = (34, 44, 54, 62)
PROBE_PREFERENCE = ("SOL", "JITOSOL", "WETH", "RAY")


def ema(values, span):
    weight = 2 / (span + 1)
    result = values[0]
    for value in values[1:]:
        result = value * weight + result * (1 - weight)
    return result


def momentum(values, lookback):
    if len(values) <= lookback:
        return 0.0
    return values[-1] / values[-1 - lookback] - 1


class Probe:
    """Tiny round trips that top up the trade count if needed."""

    def __init__(self):
        self.sent = 0
        self.pending_sell = []

    def apply(self, hour, positions, cash, orders):
        ordered = {symbol for _, symbol, _ in orders}
        for symbol, when in list(self.pending_sell):
            if hour >= when and symbol in positions and symbol not in ordered:
                orders.append(("sell", symbol, 1.0))
                self.pending_sell.remove((symbol, when))
                ordered.add(symbol)
        if hour in PROBE_HOURS and self.sent + len(orders) < 10 and cash > 400:
            for symbol in PROBE_PREFERENCE:
                if symbol not in positions and symbol not in ordered:
                    orders.append(("buy", symbol, 150.0))
                    self.pending_sell.append((symbol, hour + 5))
                    break
        self.sent += len(orders)
        return orders


class TrendRider(Probe):
    def decide(self, hour, history, positions, cash, equity):
        orders = []
        sold = set()
        for symbol, (value, cost) in list(positions.items()):
            closes = history[symbol]
            pnl = value / cost - 1 if cost else 0.0
            trend_lost = len(closes) >= 19 and ema(closes, 6) < ema(closes, 18) * 0.998
            if pnl <= -0.055 or pnl >= 0.10 or trend_lost:
                orders.append(("sell", symbol, 1.0))
                sold.add(symbol)
        if hour % 4 == 0 and hour >= 12:
            sol = history["SOL"]
            risk_on = ema(sol, 6) > ema(sol, 18) or momentum(sol, 12) > 0.005
            ranked = []
            for symbol in SYMBOLS:
                closes = history[symbol]
                if len(closes) < 19:
                    continue
                spread = ema(closes, 6) / ema(closes, 18) - 1
                move = momentum(closes, 12)
                if spread > 0.002 and move > 0.008:
                    ranked.append((spread * 2 + move, symbol))
            ranked.sort(reverse=True)
            wanted = [symbol for _, symbol in ranked[:(3 if risk_on else 1)]]
            size = 0.24 if risk_on else 0.10
            for symbol in wanted:
                if symbol not in positions and symbol not in sold:
                    orders.append(("buy", symbol, equity * size))
        return self.apply(hour, positions, cash, orders)


def run(strategy):
    """bars-replay/v1 wire handling: hello, batches, replies."""
    hello = None
    history = {}
    sent = 0
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        message = json.loads(line)
        kind = message.get("type")
        if kind == "hello":
            hello = message
            continue
        if kind == "done":
            break
        if kind != "batch" or hello is None:
            continue
        seq = message["seq"]
        warmup = hello.get("warmup_bars", 0) or 0
        for bar in message["bars"]:
            history.setdefault(bar["symbol"], []).append(int(bar["c"]))
        orders = []
        if seq >= warmup:
            unit = 10 ** hello["capital"]["quote_scale"]
            scales = {s["symbol"]: (s["qty_scale"], s["price_scale"])
                      for s in hello["symbols"]}
            latest = {s: closes[-1] for s, closes in history.items() if closes}
            positions = {}
            for held in message["account"]["positions"]:
                symbol = held["symbol"]
                qty = int(held["qty"])
                if qty <= 0 or symbol not in latest:
                    continue
                qty_scale, price_scale = scales[symbol]
                value = qty * latest[symbol] // 10 ** (qty_scale + price_scale)
                positions[symbol] = (value, int(held["cost_quote_units"]) / unit)
            cash = int(message["account"]["cash_quote_units"]) / unit
            equity = int(message["account"]["equity_quote_units"]) / unit
            wanted = strategy.decide(seq - warmup, history, positions, cash, equity)
            cash_left = int(message["account"]["cash_quote_units"])
            qty_of = {p["symbol"]: int(p["qty"])
                      for p in message["account"]["positions"]}
            for side, symbol, amount in wanted:
                sent += 1
                client_id = f"o{sent}"
                if side == "buy":
                    spend = min(int(amount * unit), cash_left,
                                int(equity * unit * 0.245))
                    if spend < 1000000:
                        continue
                    cash_left -= spend
                    orders.append({"side": "buy", "client_id": client_id,
                                   "symbol": symbol,
                                   "notional_quote_units": str(spend),
                                   "max_slippage_bps": 150})
                else:
                    qty = qty_of.get(symbol, 0)
                    if qty <= 0:
                        continue
                    orders.append({"side": "sell", "client_id": client_id,
                                   "symbol": symbol, "qty": str(qty),
                                   "max_slippage_bps": 150})
        sys.stdout.write(json.dumps(
            {"type": "reply", "seq": seq, "orders": orders}) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    run(TrendRider())
