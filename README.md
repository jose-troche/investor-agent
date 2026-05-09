# Investor Agent

This repo contains a daily Alpaca paper-trading agent that:

- Runs once per weekday or stays alive as a scheduler
- Scores a diversified ETF universe for momentum and trend strength
- Rebalances into a capped, multi-sleeve portfolio instead of concentrating in one trade
- Writes a JSON report for every run explaining the market regime, selected holdings, and planned orders

It is paper-trading first. It does not guarantee profit, and it should be treated as an experimentation framework rather than financial advice.

## Strategy choices

The agent uses a small ETF universe so diversification is built in:

- `core`: `SPY`, `QQQ`, `IWM`
- `sector`: `XLV`, `XLI`, `XLF`, `XLP`, `VNQ`
- `hedge`: `GLD`, `TLT`, `BIL`

Each day it:

1. Pulls roughly 120 calendar days of daily bars from Alpaca market data.
2. Computes 20-day momentum, 60-day momentum, realized volatility, and 20/60-day trend.
3. Labels the market as `risk_on` or `risk_off`.
4. Allocates across sleeves instead of going all-in on the highest score.
5. Rebalances only when position drift is meaningful and caps daily turnover.

Why this design:

- Momentum gives the strategy a profit-seeking bias.
- Trend filters try to avoid forcing risk when the tape is weak.
- Sleeve-based sizing makes diversification explicit.
- A cash reserve and turnover cap reduce churn.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set your Alpaca paper credentials:

```bash
export APCA_API_KEY_ID=...
export APCA_API_SECRET_KEY=...
export APCA_API_BASE_URL=https://paper-api.alpaca.markets
export APCA_DATA_BASE_URL=https://data.alpaca.markets
```

## Usage

Plan a run without sending orders:

```bash
python3 -m investor_agent run --dry-run
```

Execute a paper-trading rebalance:

```bash
python3 -m investor_agent run
```

Keep it running every weekday at `10:05` New York time:

```bash
python3 -m investor_agent serve
```

Every run writes a report under `runs/`. That report includes:

- Current account snapshot
- Market regime and why the agent chose it
- Per-symbol scores and trend stats
- Target portfolio weights
- Planned trades
- Submitted Alpaca order payloads when execution is enabled

## Tests

```bash
python3 -m unittest discover -s tests
```
