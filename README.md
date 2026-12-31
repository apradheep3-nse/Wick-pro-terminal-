# Wick Desk — Quant Terminal

Android-friendly browser terminal with a FastAPI backend, Lightweight Charts, deterministic Wick Zone calculations, stock breadth calculations, Angel One SmartAPI WebSocket adapter, and GitHub Actions tests.

## Current build scope

- Responsive professional terminal shell and unified NIFTY chart surface.
- Configurable lower-wick zone calculation (default 51; 91.6 is a separate testable threshold, not hard-coded).
- Three-consecutive-close PUT confirmation logic.
- Stock breadth ABOVE / BELOW / INSIDE; unformed zones and missing stock candles are excluded.
- Angel One SmartAPI adapter reads credentials and instrument tokens only from environment variables.
- Feed status, quote cache, WebSocket updates, health endpoint and CI test workflow.

This is an initial executable foundation, not a finished production trading system. Live data requires valid Angel One API access, correct instrument tokens and deployment secrets. No live feed or historical dataset is bundled. AI agents do not autonomously rewrite or deploy code in this version.

## Run locally

From the repository root:

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000`. On a phone, use the host device's reachable LAN address with port 8000; both devices must share a network. Do not expose this development server directly to the public internet.

## Angel One configuration

Set these as deployment environment secrets; never commit them:
- `ANGEL_API_KEY`
- `ANGEL_CLIENT_CODE`
- `ANGEL_PIN`
- `ANGEL_TOTP_SECRET`
- `ANGEL_SYMBOL_TOKENS`

`ANGEL_SYMBOL_TOKENS` is a JSON array for SmartAPI WebSocket V2, e.g. `[{"exchangeType":1,"tokens":["<NIFTY_TOKEN>","<STOCK_TOKEN>"]}]`. Replace placeholders with current instrument tokens from Angel One's official instrument master. Verify exchange type and token mapping before live use.

## Deploy

The repository includes `render.yaml` and `backend/Dockerfile`. In Render, create a new Blueprint from this repository and configure the five Angel One secrets in service settings. Open the generated HTTPS URL. Free hosting may sleep or impose limits; verify WebSocket availability and the service plan before relying on it during market hours.

## API

- `GET /health`
- `GET /api/v1/feed/status`
- `GET /api/v1/market/latest`
- `POST /api/v1/calculate/zone`
- `POST /api/v1/calculate/breadth`
- `POST /api/v1/calculate/direction`
- `WS /ws/market`

## Validation

`cd backend && pytest -q`

Disconnected, stale or missing data must never be treated as live. The frontend displays disconnected status until an authenticated feed is actually connected.
