# WICK PRO — DATA INTAKE AND BACKTEST CONTRACT

## First acquisition priority
Inventory existing files first. Begin with 1-minute NIFTY and NIFTY Futures candles. Audit coverage and quality before calculating an edge. Add stock universe and historical options only when timestamped fields are available. Record provider, instrument/token, exchange, timezone, interval, retrieval date and coverage.

## Minimum candle schema
Instrument/symbol, timestamp, open, high, low, close, volume. Preserve provider fields separately. Asia/Kolkata is canonical analysis timezone; retain original timestamp metadata.

## Quality checks
Detect duplicate instrument/timestamp pairs, missing expected session minutes, out-of-session bars, partial sessions, invalid OHLC, zero/negative prices, impossible jumps, volume anomalies, symbol/token mismatch, timezone shifts, stale option quotes and futures roll discontinuities. Validate high >= max(open,close), low <= min(open,close), high >= low. Never forward-fill OHLC or interpolate opening prices. Keep raw files immutable and normalized data separate. Record every exclusion and reason.

## Opening reference
- Exact 09:15 candle: use its open.
- Original 09:15 candle recovered by 09:20: retroactively use original 09:15 open.
- Recovery after 09:20: use next valid candle open, flag LATE_START and record actual timestamp/price.
- No valid candle: UNAVAILABLE.
- Recovered original 09:15 lower wick counted exactly once in chronological order.
- Unrecoverable original opening candle: OPENING_CANDLE_MISSING; do not infer wick.

## Stock conversion and breadth
Stock threshold = NIFTY wick input scaled by stock's own opening reference relative to NIFTY Futures opening reference. Each stock accumulates its own wicks. Breadth at time t uses only eligible symbols/observations available at t. Record numerator, denominator, valid coverage, universe version and exclusions. Do not use current constituents as historical membership without labeling survivorship limitations.

## Timeframe construction
For 4-, 12- and 13-minute bars from 1-minute data, anchor each session at 09:15 IST; define bucket boundaries; do not merge overnight; document partial final bars; aggregate OHLC as first open, max high, min low, last close and summed volume. Test aggregate-first versus sum-of-1-minute-wicks as separate hypotheses; they are not assumed equivalent.

## Options data
Retain underlying, expiry, strike, CE/PE, timestamp, OHLC or bid/ask/last as supplied, volume, OI, IV, delta and quote freshness when available. Missing fields remain missing, not zero. Contract selection must use only information available at decision time. Never retrospectively choose the day's best-performing strike.

## Execution and leakage
Chronological splits only; no random shuffle. Features must be known at decision time. Never use completed candle high/low/close before close. Entry must be executable after signal; model spread and slippage. If SL and TP both touch in one bar and finer data cannot resolve order, use pessimistic ordering. Include brokerage, taxes/fees, spread and slippage. Account for expiry, rollover and illiquidity. Report NIFTY points separately from option rupee P&L. Keep final holdout untouched; report gross and net results.

## Profile-specific baseline configuration
- Wick Desk: lower-wick threshold default 51; user-configurable per run.
- 91.6: separate testable threshold, not a global or locked application setting.
- Original Pine compatibility profile: use the threshold and all other values verified from its source; do not assume it is identical to Wick Desk.
- Keep gap activation, session, SL/TP, EOD, S/R offset and strike interval source-controlled and profile-specific. Never merge profiles.

## Expected artifacts
data_inventory.csv; data_quality_report.md; normalized_candle_manifest.json; baseline_config.json; formula_parity_report.md; experiment_register.csv; trade_log.csv; metrics.json; run_manifest.json with code/data/config hashes and seeds; final_research_report.md. If unavailable, record exact reason. Never fabricate a success artifact.

## Configurable threshold requirement
The wick threshold is a per-run user input. The Wick Desk chart specification gives 51 points as its default. 91.6 points is a required test value, not a fixed global constant. The calculation engine must accept arbitrary valid user-supplied thresholds, persist the selected value in each run configuration, and support fair side-by-side experiments (including 51 vs 91.6) on identical datasets and validation splits. Do not hardcode either value in calculation logic.
