# Wick Pro — Advanced Quant Terminal & AI Strategy Factory

## Angel One setup — no manual instrument tokens

Wick Desk automatically downloads Angel One's public [OpenAPI Scrip Master](https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json) at startup. It resolves NIFTY 50, the nearest unexpired NIFTY index future, SENSEX and NIFTY 50 constituent tokens, then builds the WebSocket subscription list. It also tries the official NIFTY 50 constituent CSV and uses a clearly labelled fallback universe if that CSV is unavailable. If fewer than 45 constituents resolve, it refuses to claim a complete breadth feed.

The terminal now includes an Angel One connection form under **Research & Control**. For its protected save endpoint, configure one Render secret first:
- `WICKDESK_SETTINGS_PASSWORD` — choose a long, unique password (at least 12 characters).

Then enter the four Angel One authentication values in the terminal settings form:
- `ANGEL_API_KEY`
- `ANGEL_CLIENT_CODE`
- `ANGEL_PIN`
- `ANGEL_TOTP_SECRET`

The form sends credentials directly to the backend over the site's HTTPS connection. The backend does not return or log them. In this initial version, Angel One credentials are held in server memory only; they must be entered again after a service restart or redeploy. The settings password is the only value that must be configured in Render.

Do NOT configure `ANGEL_SYMBOL_TOKENS`, `ANGEL_NIFTY_TOKEN`, `ANGEL_FUTURES_TOKEN` or `ANGEL_SENSEX_TOKEN`. They are discovered automatically. Never commit credentials to GitHub or send them in chat.

## Strategy and terminal documentation

- [Terminal architecture](docs/TERMINAL_ARCHITECTURE.md)
- [Primary NIFTY chart + stock breadth](docs/PRIMARY_CHART_AND_STOCK_BREADTH_SPEC.md)
- [Live chart engine + data pipeline](docs/LIVE_CHART_ENGINE_AND_DATA_PIPELINE.md)
- [Module agent prompts](prompts/MODULE_AGENT_PROMPTS.md)
- [Master factory prompt](prompts/MASTER_FACTORY_PROMPT.md)
- [AI team role prompts](prompts/AI_TEAM_AND_ROLE_PROMPTS.md)
- [24-experiment matrix](prompts/EXPERIMENT_MATRIX_24.md)
- [Data and backtest contract](prompts/DATA_AND_BACKTEST_CONTRACT.md)
- [Results and approval schema](prompts/RESULTS_AND_APPROVAL_SCHEMA.md)
- [Baseline test input](prompts/BASELINE_TEST_INPUT.md)

## Strategy profiles

- Wick Desk source profile: default lower-wick threshold 51, configurable per experiment.
- 91.6 is a separate testable threshold, not a hard-coded universal setting.
- Original Wick Pro Pine profile remains separate; do not silently merge its five-zone rules into the one-zone Wick Desk specification.

## Executable foundation

Responsive dashboard, Lightweight Charts, FastAPI, Angel One SmartAPI WebSocket adapter, automatic scrip-master token discovery, live tick-to-minute candle aggregation, configurable Wick Zone calculation with session-aligned 1m/3m/5m/10m/15m/30m/60m aggregation, three-close PUT confirmation, a standalone breadth calculation endpoint, Docker/Render deployment and CI tests. The live per-stock opening-reference/zone pipeline, synchronized breadth overlay, historical replay/backtest runner and option-chain pipeline are not yet wired into the running terminal.

This is an initial executable foundation, not a completed production terminal. Live data still requires valid SmartAPI authentication and successful broker connectivity. AI agents do not autonomously rewrite or deploy source code in this build; CI is the current deterministic quality gate.

## Deploy

Create a Render Blueprint from this repository's `render.yaml`. Add only the four Angel One authentication secrets above. Open the generated HTTPS URL. Free hosting may sleep or impose service limits; verify WebSocket suitability before relying on it during market hours.

## Run locally

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## API

- `GET /health`
- `GET /api/v1/config`
- `GET /api/v1/feed/status`
- `GET /api/v1/market/latest`
- `GET /api/v1/market/candles?token=...`
- `POST /api/v1/calculate/zone` (raw candles, configurable threshold)
- `POST /api/v1/calculate/zone/timeframe` (raw 1-minute input, NSE-session-aligned completed timeframe aggregation, configurable threshold)
- `POST /api/v1/calculate/breadth`
- `POST /api/v1/calculate/direction`
- `WS /ws/market`

Disconnected, stale or missing data must never be treated as live.
