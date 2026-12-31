# Wick Pro — Advanced Quant Terminal & AI Strategy Factory

This repository consolidates the Wick Pro strategy research, live chart-engine design, NIFTY-plus-stock-breadth specification, and the Wick Desk executable terminal foundation.

## Read the terminal design first

1. [Terminal architecture](docs/TERMINAL_ARCHITECTURE.md) — product modules, system design and build order.
2. [Primary NIFTY chart + stock breadth](docs/PRIMARY_CHART_AND_STOCK_BREADTH_SPEC.md) — synchronized NIFTY candles, green Above% / red Below% overlay, secondary percent scale, breadth formulas and coverage.
3. [Live chart engine + data pipeline](docs/LIVE_CHART_ENGINE_AND_DATA_PIPELINE.md) — Lightweight Charts, candle construction, history, live-feed health and recovery.
4. [Module agent prompts](prompts/MODULE_AGENT_PROMPTS.md) — section-owning AI agents for chart, breadth, Futures, options, volatility, backtesting and review.

## AI Strategy Factory

5. [Master factory prompt](prompts/MASTER_FACTORY_PROMPT.md) — research mission and locked invariants.
6. [AI team role prompts](prompts/AI_TEAM_AND_ROLE_PROMPTS.md) — AI roles and research workflow.
7. [24-experiment matrix](prompts/EXPERIMENT_MATRIX_24.md).
8. [Data and backtest contract](prompts/DATA_AND_BACKTEST_CONTRACT.md).
9. [Results and approval schema](prompts/RESULTS_AND_APPROVAL_SCHEMA.md).
10. [Baseline test input](prompts/BASELINE_TEST_INPUT.md).

## Locked strategy distinctions

- Wick Desk source profile: default lower-wick threshold 51, configurable for each experiment.
- 91.6 is a separate testable threshold, not a hard-coded universal setting.
- Original Wick Pro Pine profile remains a separate compatibility profile; do not silently merge its five-zone rules into the one-zone Wick Desk specification.
- Original strategy formulas and source specifications remain authoritative.
- No fabricated market prices, no silent stale-data substitution, and no automatic order placement.

## Executable terminal foundation

The current build adds:
- Responsive dark quant-terminal dashboard and Lightweight Charts candlestick surface.
- FastAPI service, health/feed-status/market endpoints and WebSocket stream.
- Angel One SmartAPI WebSocket V2 adapter with credentials read from environment variables only.
- One-minute candle aggregation from actual live ticks.
- Configurable Wick Zone calculation, three-close PUT confirmation, and ABOVE / BELOW / INSIDE breadth calculation.
- Docker/Render deployment files and GitHub Actions tests.

This is an initial executable foundation, not a finished production terminal. Live data requires valid Angel One API access, verified instrument tokens and deployment secrets. No live feed or historical dataset is bundled. AI agents do not autonomously rewrite or deploy code in this version; CI provides deterministic test gating.

## Run locally

From the repository root:

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000`. On a phone, use the host device's reachable LAN address with port 8000; both devices must share a network. Do not expose the development server directly to the public internet.

## Angel One environment configuration

Set these as deployment environment secrets; never commit them:
- `ANGEL_API_KEY`
- `ANGEL_CLIENT_CODE`
- `ANGEL_PIN`
- `ANGEL_TOTP_SECRET`
- `ANGEL_SYMBOL_TOKENS`
- `ANGEL_NIFTY_TOKEN`
- `ANGEL_FUTURES_TOKEN` (optional)
- `ANGEL_SENSEX_TOKEN` (optional)

`ANGEL_SYMBOL_TOKENS` is a JSON array for SmartAPI WebSocket V2, e.g. `[{"exchangeType":1,"tokens":["<NIFTY_TOKEN>","<STOCK_TOKEN>"]}]`. Replace placeholders with current instrument tokens from Angel One's official instrument master and verify the exchange type before live use.

## Deploy

The repository includes a Dockerfile and Render Blueprint. Create a new Blueprint in Render from this repository, then add the Angel One environment secrets to the service settings. Open the generated HTTPS URL. Free hosting may sleep or impose limits; verify WebSocket support and the selected service plan before relying on it during market hours.

## API

- `GET /health`
- `GET /api/v1/config`
- `GET /api/v1/feed/status`
- `GET /api/v1/market/latest`
- `GET /api/v1/market/candles?token=...`
- `POST /api/v1/calculate/zone`
- `POST /api/v1/calculate/breadth`
- `POST /api/v1/calculate/direction`
- `WS /ws/market`

## Validation

`cd backend && pytest -q`

Disconnected, stale or missing data must never be treated as live. The frontend displays a disconnected state until an authenticated feed is actually connected.
