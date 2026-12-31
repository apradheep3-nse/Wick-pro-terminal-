# WICK PRO — ADVANCED QUANT TERMINAL ARCHITECTURE

This document consolidates the decisions from the Android/Termux Wick Pro builds and the later AI Strategy Factory. It is a product and engineering specification; it does not claim every module is implemented.

## 1. Product principle
Wick Pro is a professional, mobile-first quantitative market terminal, not a toy dashboard. Android phone and browser-first operation are the primary user constraints; desktop browser support is desirable. Do not require the user to operate a command-line environment for routine setup or use. Do not use Streamlit. Preserve the original Pine Script and verified backend calculations. Build the data and research engine before decorative UI. No automatic order placement.

## 2. Existing work to preserve
### Android chart engine checkpoint
The earlier WickPro Android app used:
- React Native screen with a WebView hosting TradingView Lightweight Charts.
- Chart HTML/JS bundled locally in `src/features/chart/chart-html.ts` (about 207 KB at the checkpoint); standalone `assets/chart/index.html`.
- SQLite local market cache through `getCandles` / `saveCandles`.
- Historical candle loading in chunks of 2,000 using `window.appendMarketDataChunk`.
- Live tick aggregation to one-minute OHLC: update the active minute, create a new minute when timestamp advances, persist through a queued save, then update chart through `window.updateLiveCandle`.
- Shared feed status for Home, Chart and Explore.
- Six-month NIFTY history had been loaded/cached at a prior checkpoint.

Important status distinction: the chart rendering, local candle cache and tick-to-minute update path were built. Dhan WebSocket logs repeatedly showed CONNECTED followed by CONNECTION ERROR / DISCONNECTED; a successful socket handshake did not prove subscribed market data was arriving. Do not call the feed stable or claim live prices were verified from those logs. The current broker integration direction is Angel One SmartAPI; keep the market-data layer provider-adaptable and never hardcode a failed Dhan WebSocket as the only feed.

### Termux calculation backend checkpoint
The Termux backend was split into `nifty_zone.py`, `stock_conversion.py`, `stock_zone.py`, `stock_breadth.py` and `services.py`. A checkpoint had 25/25 calculation tests passing; later backend work reported 34 passing tests. These are historical checkpoints, not a claim that the current GitHub prompt-only branch contains or executes that code. Preserve the engines and tests when source is available; do not rewrite them from this document.

## 3. Recommended architecture
- Presentation: React + TypeScript + Vite web terminal, responsive mobile layout; reuse the existing Lightweight Charts methodology and visual conventions.
- Chart renderer: TradingView Lightweight Charts, candlesticks plus custom/line/area series on a shared time scale.
- Calculation core: deterministic Python modules with a stable JSON contract. On constrained Termux, prefer Python standard library and SQLite where practical; avoid dependency chains that compile Rust/native packages.
- Storage: SQLite local-first for candles, instruments, snapshots, runs, alerts and audit history. Keep raw market data immutable; normalized and derived data separate.
- Market-data adapters: Angel One SmartAPI first, provider interface for historical candles, quote snapshots and live ticks. REST polling or periodic snapshot fallback when WebSocket is unavailable. Explicitly label source and staleness.
- Transport: one normalized feed event stream to backend services and chart; reconnect/resubscribe with backoff, heartbeat and gap detection.
- Research: deterministic backtest engine; AI agents only plan, critique and explain. AI must never fabricate candles, metrics or run completion.
- Export: CSV/JSON and end-of-day research report.

## 4. Terminal sections and their responsibilities
1. **Market overview:** NIFTY spot, NIFTY Futures, SENSEX, India VIX, session state, feed health and last update age.
2. **Primary NIFTY chart:** candles, five original Wick Zone overlays, levels, event markers and stock breadth overlay on the same time axis.
3. **Market breadth:** live Above%, Below%, Inside%, eligible coverage and constituent status; the primary visualization remains overlaid on NIFTY chart.
4. **Wick Zone monitor:** each of five independent NIFTY zones, activation state, cumulative wick, activation candle, high/low/mid, age and source parity.
5. **Stock scanner:** each stock's opening reference, converted threshold, own cumulative wick, formation time, zone boundaries and current status.
6. **Futures confirmation:** spot/futures basis, aligned price action, futures zone and contract/roll metadata.
7. **Options intelligence:** CE/PE chain, expiry, strike, bid/ask, LTP, volume, OI, IV, delta and quote freshness; show data coverage and stale/missing values.
8. **Volatility regime:** India VIX, realized volatility and rolling standard deviation with explicit lookback/window; no unlabelled derived value.
9. **Pivot and S/R:** target-candle pivot context (including the previously discussed open-to-zone-start high/low/close-mid idea, pending exact source verification) and source-defined 57-point offset; show formula and anchor timestamp. Never invent a pivot formula.
10. **Signal matrix:** long/short/neutral/no-trade evidence with each condition, timestamp and reason; verify any three consecutive closes below Zone Low PUT confirmation as a separately versioned candidate rule, not an assumed Pine rule. Do not compress independent confirmations into an unexplained score.
11. **Backtest and walk-forward lab:** exact strategy version, parameters, trade ledger, costs, fold metrics, holdout and run manifest.
12. **Live observation:** live state, last tick, stale-feed warning, data-gap events and manual alerts. No automated execution.
13. **Research / AI Factory:** hypotheses, experiment register, agent outputs, reviewer disagreements and verified artifacts.
14. **Risk and journal:** manual trade/observation journal, planned risk, stop/target, screenshots/notes if user chooses, EOD export.
15. **Data health:** source/token mapping, last successful history/live update, missing minutes, duplicate bars, clock drift, coverage and provider errors.

## 5. Data and event flow
Provider adapter → raw event log → timestamp normalization (Asia/Kolkata) → one-minute candle builder → immutable SQLite candle store → deterministic Wick/stock/breadth engines → chart series + module snapshots → run/alert/journal records.

A reconnect must trigger gap audit and historical backfill before declaring the feed healthy. Do not silently bridge missing bars or forward-fill stock OHLC.

## 6. Non-negotiable product rules
- Main chart is NIFTY; stock breadth is a synchronized overlay, not a separate competing chart.
- All chart series share the same timestamp scale. Price uses the primary price scale; breadth uses a right-side 0–100% scale.
- Preserve original five-zone Pine logic exactly. No invented fifth-zone or gap rules.
- Stock zones are independently accumulated for each stock.
- Missing data is visible as missing/unavailable, never disguised as zero or a forward-filled price.
- Every derived value exposes formula, timestamp, source and validity.
- Live, historical and backtest calculations use the same deterministic engine and event ordering.
- Keep manual CE/PE alerts; do not place orders automatically.
- Keep the interface uncluttered: no SMC/ICT clutter and no unrelated indicator pile.

## 7. Build order
1. Recover and version actual source files and tests.
2. Formula parity and deterministic engine tests.
3. Data adapters, instrument master and 1-minute NIFTY/Futures history.
4. Candle normalization, SQLite cache, live update and REST fallback.
5. Primary NIFTY chart with exact zones.
6. Stock opening references, stock zones and synchronized breadth overlay.
7. Futures, option chain and volatility data quality.
8. Backtest, walk-forward and costs.
9. Signal matrix, alerts, journal and EOD export.
10. AI agent orchestration and polish.

A module is not "done" because a panel renders. It is done only when its source data, calculations, timestamps, tests, stale states and failure behavior are verified.