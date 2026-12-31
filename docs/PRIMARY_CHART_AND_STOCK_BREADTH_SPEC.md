# WICK PRO — PRIMARY NIFTY CHART + STOCK BREADTH SPECIFICATION

## 1. Core visual decision
The NIFTY candlestick chart is the central workspace. Stock breadth is drawn directly over the NIFTY chart using the exact same time axis:
- NIFTY candles and Wick Zone price levels use the primary price scale.
- Above% breadth is a translucent green area/line.
- Below% breadth is a translucent red area/line.
- Both breadth series use a dedicated secondary percentage scale from 0% to 100%, on the right side, with labels clearly marked as percentages.
- The time cursor, crosshair, zoom, pan, visible range and session navigation are synchronized.
- Do not create a separate standalone breadth chart as the default. A detailed constituent table can sit beside/below the main chart, but the primary breadth signal remains overlaid.

Avoid visual distortion: price and percentage scales must remain independent. Breadth series should not be plotted as raw 0–100 values on the NIFTY price scale. Use a distinct priceScaleId/scaleMargins or a custom pane/overlay arrangement supported by the chosen Lightweight Charts version. Verify that the secondary scale is visibly labelled and does not compress the NIFTY candles. If the library version cannot provide a clean independent scale in one pane, use a synchronized lightweight sub-pane directly attached below the NIFTY chart as a deliberate fallback—not an unrelated chart.

## 2. Main chart layers (draw order)
1. NIFTY 1-minute candlesticks; optional selectable 3/5/15-minute views built from the same normalized 1-minute source.
2. Five original Wick Zone bands/levels, each separately identified; show formation candle, zone high, zone low and midpoint.
3. Gap activation/threshold markers, only according to original source semantics.
4. Target-candle / pivot / S/R levels with anchor labels and timestamps.
5. Breadth Above% green and Below% red overlay on secondary percentage scale.
6. Optional event markers: breadth threshold cross, stock leadership, Futures confirmation, option alert and manual note.
7. Small chart legend with toggle per layer and last data timestamp.

Do not obscure candles: use transparent fills, thin level lines and restrained labels. Default view should be readable on an Android phone. Keep chart controls compact.

## 3. Breadth calculation contract
For every eligible stock and timestamp:
- Convert the NIFTY wick input to that stock's threshold using the stock's own valid 09:15 opening reference and NIFTY Futures' valid 09:15 opening reference.
- Each stock accumulates its own lower wicks independently.
- A stock zone forms when its own accumulated lower wick reaches its converted threshold; the formation candle supplies zone high, low and midpoint.
- After formation, classify the latest valid stock close:
  - ABOVE when close > zone high.
  - BELOW when close < zone low.
  - INSIDE when zone low <= close <= zone high.
  - NOT_FORMED before its stock zone forms.
  - UNAVAILABLE when the required opening reference or current valid candle is missing.
- Never use another stock's candle, NIFTY price, or a forward-filled close to classify the stock.

Threshold conversion:
`reference_pct = (NIFTY_wick_input / NIFTY_Futures_09:15_open) * 100`
`stock_threshold = stock_09:15_open * reference_pct / 100`
Equivalent:
`stock_threshold = stock_09:15_open * NIFTY_wick_input / NIFTY_Futures_09:15_open`

Opening-reference recovery must follow the current canonical contract: use exact 09:15 open when present; if the original 09:15 candle is recovered by 09:20 IST, retroactively use it; after 09:20 use the next valid candle open and flag LATE_START with actual timestamp/price; if no valid candle exists, UNAVAILABLE. Count the recovered 09:15 lower wick exactly once and in chronological order. If unrecoverable, mark OPENING_CANDLE_MISSING. Never estimate an open.

## 4. Breadth percentages and coverage
For each timestamp t, define:
- A(t) = number of eligible formed stocks classified ABOVE.
- B(t) = number of eligible formed stocks classified BELOW.
- I(t) = number of eligible formed stocks classified INSIDE.
- E(t) = A(t) + B(t) + I(t).
- Above%(t) = 100 × A(t) / E(t).
- Below%(t) = 100 × B(t) / E(t).
- Inside%(t) = 100 × I(t) / E(t).

NOT_FORMED and UNAVAILABLE are excluded from E(t), but must be separately counted and displayed. Do not silently treat them as INSIDE or as bearish/bullish. Show:
- Eligible formed count E(t).
- Above / Below / Inside counts.
- Not formed count.
- Unavailable / missing-current-candle count.
- Coverage = E(t) / configured eligible universe count × 100 (also disclose universe size and universe version).

The chart's Above% and Below% are percentages of eligible formed stocks; they need not sum to 100 because Inside% is also a category. Display Inside% in the status strip/table; it may be enabled as a neutral optional chart line. If the configured universe or valid coverage changes, surface that fact. Do not compare breadth percentages without showing coverage.

## 5. Breadth status strip
Immediately above or below the chart, show a compact synchronized strip:
- ABOVE count and % (green).
- BELOW count and % (red).
- INSIDE count and % (neutral).
- ELIGIBLE / configured universe coverage.
- NOT_FORMED and UNAVAILABLE counts.
- Last breadth calculation timestamp and freshness.
- Universe version / exclusions.

Below the strip, provide a sortable stock table: symbol, opening ref, converted threshold, cumulative lower wick, zone formed time, zone high/low/mid, last close, classification, last candle time and data status. This table is a diagnostic companion, not a replacement for the chart overlay.

## 6. Time and candle construction
- Canonical timezone Asia/Kolkata; show IST in axis/tooltip.
- Session 09:15–15:30; reset per session exactly as source defines.
- 1-minute source candles are canonical for intraday calculation.
- 3/5/15-minute display bars must be anchored to 09:15, not arbitrary wall-clock boundaries; document partial final bars.
- Aggregate OHLC: first open, maximum high, minimum low, last close, summed volume.
- Test aggregate-first Wick calculations separately from summing 1-minute wick contributions; these are not equivalent by assumption.
- No overnight candle joins and no overnight gap contribution.
- Missing minutes are gaps, not synthetic flat candles.

## 7. Pivot, support/resistance and confirmation
- Show the target/formation candle and its timestamp explicitly. The proposed pivot research idea uses the opening-to-zone-start range and OHLC midpoint context, but the exact pivot formula must be recovered from the original app/source or user-approved specification before implementation; do not invent a formula.
- Keep the 57-point S/R offset as a separate locked input. Display the anchor price, direction, offset and calculation source.
- Any three-consecutive-closes-below-zone-low PUT confirmation discussed in earlier design is a candidate confirmation rule to verify against the original strategy prompt/source; it is not automatically part of the five Pine zones and must be versioned/tested separately.
- Manual CE and PE alerts are allowed. Alerts must show the triggering condition, timestamp, underlying level and option contract context; no automatic order placement.

## 8. Chart interaction
- Smooth pinch/drag/scroll zoom and pan on Android; desktop mouse drag/scroll supported.
- Crosshair tooltip shows NIFTY OHLC, candle timestamp, active zone values and breadth counts/percentages at the same timestamp.
- Scroll back through locally cached history; load older data in bounded chunks without freezing the UI.
- Maintain selected symbol/timeframe and visible range across live updates.
- Live candle update modifies current minute; new minute appends; historical corrections replace the matching timestamp and trigger derived-series recomputation.
- A reconnect/backfill must update candles and breadth consistently without duplicate timestamps.
- Provide visible session separators and clear date/session labels.
- Chart must not auto-jump to latest if the user is reviewing historical candles; offer a clear return-to-live control.

## 9. Data freshness and failure states
Show distinct states: LIVE, DELAYED, STALE, RECONNECTING, HISTORY ONLY, PARTIAL DATA, NO DATA. State is based on actual last accepted market event, not merely socket-open state.
- WebSocket open is not proof of subscription success or fresh prices.
- Detect missing sequence/minute intervals and backfill from historical REST where supported.
- If REST history is unavailable, preserve last cache and label stale; do not fabricate candles.
- A stock with no current candle becomes unavailable for that timestamp, not unchanged.
- Breadth recalculates only from valid current observations and publishes its valid denominator.

## 10. Acceptance tests
1. All breadth series and NIFTY candles share identical timestamps and visible-range behavior.
2. Above% and Below% use the secondary 0–100% scale, not the NIFTY price scale.
3. A/B/I percentages match deterministic hand-calculated fixtures.
4. NOT_FORMED and UNAVAILABLE do not enter denominator.
5. A recovered 09:15 candle is used once; late recovery follows LATE_START rule.
6. Missing stock minute does not forward-fill previous close.
7. Zone activation candle and zone high/low match the deterministic engine.
8. Breadth overlay remains aligned after zoom, pan, history append and live update.
9. A live update cannot overwrite a later timestamp with an older candle.
10. Stale socket does not show LIVE.
11. Android touch interaction remains usable with full chart overlays enabled.
12. Historical/backtest and live modes produce the same breadth values for identical input candles.