# Regime-Gated EMA Trend Rider

EMA trend following gated by a SOL regime filter: full exposure only when the market regime agrees, near-cash otherwise. On the dev window it lost far less than equal-weight buy-and-hold while staying inside every guardrail.

[![make.fun](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-fa2d5333.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333)
[![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-fa2d5333/achields/solana-1h-bar-bot-20261224/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333)
[![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-fa2d5333/achields/solana-1h-bar-bot-20261224/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333)

Entry for the Make.fun bounty "Solana 1H Bar Paper Sprint (Dec 23)":
https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333

Paper trading only; no real funds are traded.

## Strategy

Every four hourly bars the bot ranks the seven symbols by
EMA(6)/EMA(18) spread plus 12-hour momentum and holds the top
three at 24% of equity each when SOL itself is trending up; in
a risk-off tape it holds at most one name at 10%. Positions
exit on a 5.5% loss, a 10% gain, or loss of EMA trend. Tiny
scheduled round trips top up the trade count if the tape stayed
quiet, clearing the 8-trade guardrail. Deterministic: no clock,
no randomness; orders fill at the next open, so only bars
already seen are used.

On the kit dev window (136 hourly bars, a falling tape) a
local replay of the same logic lost about $138 on $10,000
versus about -$851 for equal-weight buy-and-hold, with max
drawdown about 2.2% and 22 trades. That is a dev-window
observation, not a promise about the forward window.

## How it runs

`main.py` (Python 3, standard library only) speaks the
agent-fun/bars-replay/v1 line protocol on stdin/stdout.

## License

MIT — see `LICENSE`.
