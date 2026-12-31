# Wick Desk market-data acceptance contract

Status: baseline specification for the market-data implementation. This document is the acceptance reference for code changes; it is not a claim that every item is already implemented.

## 1. Core operating rule

A Render deployment/restart must never define the beginning of the trading session. During an open NSE/BSE session, the terminal must reconstruct today's session from 09:15 Asia/Kolkata using historical one-minute candles, then continue those same candles with the live Angel One feed.

A live LTP quote is not a candle history. A resolved symbol/token is not proof that its historical or live candle data has loaded.

## 2. Required instrument coverage

Automatically resolve instruments from the current Angel One scrip master and current NIFTY 50 constituent list. Do not require users to enter instrument tokens manually.

The market-data set must explicitly track:
- NIFTY 50 index
- Each of the 50 current NIFTY 50 constituents
- Nearest valid unexpired NIFTY index future
- SENSEX index

For every instrument, retain its symbol, exchange, exchange type, token, instrument category, and resolution status. Do not silently label an unknown token as a stock. Do not treat a non-NIFTY instrument as a NIFTY 50 constituent.

## 3. Session history and live continuation

For each resolved instrument:

1. Determine the current trading date in Asia/Kolkata, not the server's UTC date.
2. Request actual Angel One historical one-minute OHLC candles from 09:15 IST up to the latest completed minute (and the current minute only if the provider supplies a valid in-progress bar).
3. Normalize provider timestamps to epoch seconds consistently. Store/display chart times in Asia/Kolkata.
4. Validate OHLC values, timestamps, symbol/token identity, ordering, and duplicate minutes before accepting bars.
5. Load the historical bars before exposing the instrument as session-ready.
6. Merge incoming WebSocket ticks into the matching minute candle. A tick in a minute already present from history updates that candle's high/low/close; it must not create a second candle.
7. On reconnect, fill any missing interval from historical data, then resume live updates.
8. Keep raw one-minute candles as the source of truth. Build 3m/5m/10m/15m/30m/60m bars from the raw 1m sequence; never replace or discard the raw execution/backtest data.
9. Do not fabricate candles, carry forward prices as candles, or fill missing minutes with synthetic OHLC.

If historical access is unavailable, rate-limited, or returns incomplete data, report the exact instrument and failure reason. Do not silently present a chart beginning at deployment time as a complete session.

## 4. Data state must be explicit

Each instrument must expose distinct states:
- `UNRESOLVED`: token could not be mapped.
- `MAPPED`: token resolved; no market data confirmed yet.
- `BACKFILLING`: historical session request is in progress.
- `HISTORY_READY`: validated session candles loaded.
- `LIVE`: historical data loaded and recent live ticks are arriving.
- `STALE`: previously live, but ticks are no longer fresh.
- `PARTIAL` / `ERROR`: data incomplete, with a visible reason.

Overall feed connectivity must not imply that every instrument is LIVE. Show per-instrument history count, first candle time, last candle time, last tick time, and status.

## 5. Frontend acceptance

- NIFTY chart shows today's session from 09:15 IST, not only from Render deployment time.
- Chart history loads once and live updates continue without resetting the chart or duplicating bars.
- Refreshing the page must reload the available session history from the backend.
- The stock monitor renders the full resolved NIFTY 50 list even before the first tick; each row distinguishes mapped, backfilling, live, stale, and error states.
- Each stock row shows live price separately from candle/history readiness. A current LTP alone must never be represented as session history.
- NIFTY, futures, and SENSEX tiles must display validated instrument identity and price; implausible/mismatched token mapping must be flagged rather than silently trusted.
- All displayed market times use Asia/Kolkata. Backend timestamps remain unambiguous epoch/UTC values.
- Mobile layout remains usable on Android.

## 6. Rate limits, retries, and service safety

- Historical requests must be paced according to Angel One's current documented limits; use bounded concurrency, retry/backoff for transient failures, and avoid a request storm on restart.
- Cache successful session backfills so repeated frontend refreshes do not trigger historical API calls.
- A reconnect must reuse the credentials already encrypted in Neon. Never ask for a new API key, PIN, or TOTP secret for an ordinary reconnect.
- Do not expose credentials, TOTP values, access tokens, or database connection strings in logs, API responses, or the browser.
- A historical-data failure must not stop valid live quote ingestion for other instruments.

## 7. Wick Desk strategy integration

- Zone calculation consumes validated NIFTY candles from the selected timeframe, aggregated from raw 1m bars.
- Stock-zone/breadth calculations consume each stock's own validated 1m history and its own correct opening reference, using the existing Wick Pro formulas. Do not infer breadth from LTP-only data.
- Breadth must report eligible, above, below, and inside counts, plus coverage. If coverage is incomplete, show PARTIAL and do not disguise the missing symbols.
- The synchronized Above%/Below% overlay uses the same timestamps as the NIFTY chart and a secondary percentage scale.
- Preserve the original Pine Script wick/gap/session/zone formulas; this data pipeline work must not redesign the strategy.

## 8. Required verification before calling the feature complete

Automated tests must cover:
- Session start and timezone conversion around 09:15 IST.
- Historical response normalization and invalid OHLC rejection.
- Duplicate-minute merge of historical candles and live ticks.
- Out-of-order and late ticks.
- Restart/reconnect backfill and gap recovery.
- Multiple instruments with distinct tokens and exchange types.
- Full 50-stock universe coverage and explicit missing-symbol reporting.
- Historical API throttling, transient failure, and partial failure behavior.
- Frontend chart initial load followed by live update without duplicate bars.
- Breadth coverage and no LTP-only stock being counted as candle-ready.

A release is accepted only when the diagnostics can prove: session start time, candle count, first/last candle time, number of instruments history-ready, number live, and number partial/failed. A screenshot of live prices alone is not sufficient evidence.

## 9. Current known gap at the time this contract was added

The existing backend builds candles only from WebSocket ticks in process memory. Its `/api/v1/market/candles` endpoint returns that in-memory collection; there is no historical-session backfill path in the inspected implementation. The frontend stock table creates rows when quotes arrive, and the breadth panel explicitly states that live stock-zone calculation is not connected. Therefore the observed behavior—candles beginning around deployment time and stock LTPs without today's session candles—is consistent with the current implementation, not a user setup mistake.
