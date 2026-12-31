# WICK PRO — LIVE CHART ENGINE AND DATA PIPELINE

## 1. Preserve the earlier Termux-built chart work
The earlier Android implementation is a real foundation, not something to discard:
- React Native + WebView chart surface.
- TradingView Lightweight Charts embedded in local chart HTML.
- Locally bundled chart engine (`chart-html.ts`) and standalone HTML asset.
- SQLite candle cache with read/write helpers.
- Historical candles appended in 2,000-row chunks.
- Normalized live ticks aggregated into one-minute OHLC.
- Existing minute updated in place; new minute appended.
- SQLite writes queued to avoid concurrent write races.
- WebView update method `window.updateLiveCandle`; history method `window.appendMarketDataChunk`.

These describe the implementation checkpoint from the earlier app. Recover the actual source and test it before porting or changing it. The later web terminal should reuse the chart/data contracts rather than copy an unverified bundle blindly.

## 2. Live one-minute candle builder
For each instrument and exchange timestamp:
1. Normalize event timestamp to Asia/Kolkata and derive session date/minute key.
2. If the key matches the active minute, update high=max(high,tick), low=min(low,tick), close=tick; preserve first tick as open; update volume only using reliable incremental volume semantics.
3. If timestamp advances, finalize the previous candle and create a new candle.
4. If an older timestamp arrives, do not append it as latest; route it to correction/backfill handling.
5. Deduplicate by instrument + interval + timestamp.
6. Persist via serialized/queued writes.
7. Publish one normalized candle event to the chart and all calculation engines.
8. Recompute only impacted derived values, while preserving deterministic chronological order.

Do not infer candle volume by summing cumulative-volume snapshots. Distinguish cumulative volume from incremental trade volume.

## 3. History loading and cache
- SQLite is local source of continuity for chart browsing and offline review.
- Store raw provider payload separately where feasible; normalized OHLC is versioned.
- Use bounded pagination/chunks (the prior chart used 2,000-candle chunks) to prevent UI stalls.
- Add older candles without replacing the user's visible range.
- Enforce unique key (provider/instrument/interval/timestamp).
- Record source, retrieval time, adjustment/roll metadata and quality flags.
- Cache six months only where provider limits and storage allow; verify actual available coverage rather than assume it.
- Keep NIFTY spot and NIFTY Futures separate instruments; never blend their prices.

## 4. Provider adapter and fallback
Current broker direction: Angel One SmartAPI. Implement a provider interface so historical candles, quotes and live events are normalized into one internal schema. Do not hardcode credentials, tokens or instrument IDs. Instrument master/token mapping must be refreshed/versioned and checked against exchange/symbol/expiry.

Preferred live path: WebSocket if authentication, subscription acknowledgement and fresh subscribed ticks are all verified. Fallback: periodic REST quote/snapshot polling when supported and within rate limits. Historical REST backfill repairs gaps. If neither produces fresh data, chart stays HISTORY ONLY or STALE and preserves local cache.

Never show LIVE merely because:
- TCP connected,
- WebSocket handshake succeeded,
- login returned a token,
- feed process is running.

LIVE requires a recent valid event for the selected instrument, a valid subscription, advancing exchange timestamps and no unresolved critical gap. Show last event time and age.

## 5. Reconnect and recovery state machine
DISCONNECTED → CONNECTING → AUTHENTICATED → SUBSCRIBING → WAITING_FOR_FIRST_TICK → LIVE.
Any timeout, auth expiry, subscription error, stale timestamp or disconnect transitions to RECONNECTING / STALE / DISCONNECTED as appropriate. Reconnect with bounded exponential backoff and jitter; refresh authentication only through supported broker flow. After reconnect:
1. Re-subscribe and confirm subscription.
2. Wait for first fresh tick.
3. Fetch historical gap range if supported.
4. Reconcile duplicate/late candles.
5. Rebuild impacted indicators/zones/breadth.
6. Only then mark the instrument LIVE.

Maintain per-instrument status; NIFTY LIVE does not imply every stock or option is LIVE.

## 6. Unified event contract
Every market event should include:
- provider, instrument_id, symbol, exchange, segment, expiry/strike/CE-PE where applicable;
- event_type (tick, quote, candle, correction, status);
- exchange_timestamp, received_timestamp, timezone;
- OHLC/price/volume fields with clear cumulative-vs-incremental semantics;
- sequence/source ID when supplied;
- quality flags, stale flag and subscription state.

Derived outputs must carry calculation timestamp, source candle timestamp, strategy version and status. This enables exact replay of the same event stream in live and backtest.

## 7. Termux deployment constraints
The development environment is Android + Termux. Avoid repeated installation loops involving native/Rust builds such as watchfiles or pydantic-core. Prefer existing installed packages only after checking, or a standard-library-first Python service using http.server, sqlite3, json, urllib, hmac and hashlib where feasible. Do not assume FastAPI is installed in a fresh environment. Never claim a dependency or server is installed without a direct check.

## 8. Operational tests
- Tick aggregation handles same-minute update, minute rollover, out-of-order tick and duplicate.
- Correct open/high/low/close and volume semantics.
- SQLite queue survives rapid updates and app pause/resume.
- Chart updates without duplicate candles or visible-range jumps.
- 2,000-row history chunking does not freeze Android UI.
- REST backfill repairs a deliberate missing-minute fixture.
- WebSocket-open/no-tick state never reports LIVE.
- Stale quote and expired auth produce correct status.
- NIFTY, Futures, stock and option feed statuses are independent.
- Replay of stored raw events reproduces identical candles, zones and breadth.