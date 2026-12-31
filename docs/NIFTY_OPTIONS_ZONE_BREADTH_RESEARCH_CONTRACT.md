# WICK DESK — NIFTY OPTIONS + ZONE-TIME BREADTH RESEARCH CONTRACT

Status: specification for implementation; not a claim that options history or breadth overlays are already connected.

## 1. Research clock: zone formation is time zero

Every NIFTY zone event must have a stable event ID and an exact exchange timestamp in Asia/Kolkata. Define t0 as the close/confirmation timestamp of the candle that first satisfies the unchanged original Wick Zone formula. All option and breadth observations are aligned to t0 and subsequent exchange timestamps. Never use the full-day breadth snapshot to explain an earlier event.

For each event retain: session date, zone ID/type, formation timestamp, formation candle OHLC, zone high/low/mid, original input values, formula/version hash, data coverage and source timestamps. Preserve all five independent zones separately; do not merge them into one synthetic zone.

## 2. Breadth measured from t0

At every valid minute from t0 onward, calculate constituent state using that constituent's own independently formed stock zone and latest valid same-minute close:
- ABOVE: close > stock zone high.
- BELOW: close < stock zone low.
- INSIDE: zone low <= close <= zone high.
- NOT_FORMED and UNAVAILABLE remain separate and are excluded from the formed-stock denominator.

Publish above/below/inside counts and percentages, eligible formed count, configured universe count, coverage percentage, not-formed count, unavailable count, timestamp and freshness. Missing minutes are missing observations, never forward-filled. A stock must not enter the denominator before its own zone has formed. Use the approved opening-reference conversion and late-start flags; never estimate a missing open.

For each NIFTY zone event, retain the complete breadth path from t0 to session end. Include t0 breadth, subsequent changes, breadth leadership/breadth deterioration, and the lag between NIFTY zone formation and constituent-zone formation. The chart must plot Above% green and Below% red on a separate 0–100% scale sharing the exact NIFTY time axis. Do not plot percentages on the NIFTY price scale or create a detached default breadth chart.

## 3. NIFTY options research from t0

Options are a separate data requirement, not inferred from the underlying index. For every zone event, collect timestamp-aligned NIFTY option observations where available:
- CE and PE, expiry, strike, option type, instrument token and contract metadata.
- OHLC/volume and quote timestamps; bid/ask and spread when supplied by the feed.
- Underlying NIFTY spot and futures values at the same timestamps.
- ATM distance and moneyness in index points and percentage.
- IV, delta, gamma, theta and vega only when the source provides valid, timestamped values; do not synthesize Greeks or IV.

Research multiple moneyness buckets (ATM, one/two steps ITM and OTM) and expiry groups. Label contract-selection rules before running experiments. Do not cherry-pick the best strike after observing outcomes. Record contract roll/expiry and missing-contract coverage.

Measure CE and PE independently from t0: premium return paths, favourable/adverse excursion, time to premium expansion/contraction, maximum drawdown, spread/liquidity, volume changes, and underlying-aligned outcomes. Compare option response with NIFTY price relative to zone high/low/mid and with the contemporaneous Above/Below/Inside breadth path. Separate directional underlying movement from volatility/IV and spread effects.

No fixed stop-loss, fixed target, automatic trade, or assumed option-buying rule is part of this research contract. Candidate exit logic must be discovered and tested from the observed distributions (time-based, volatility/regime-based, zone reclaim/break, breadth change, or combinations) and then validated out of sample.

## 4. Event-study design

For each event, calculate outcomes over predeclared observation windows after t0 (for example 1, 3, 5, 10, 15, 30, 60 minutes and session remainder, subject to available session data). Keep the windows fixed before inspecting results. Include:
- NIFTY spot/futures favourable and adverse excursion from t0.
- First passage times for zone high, zone low and midpoint/reclaim conditions.
- Breadth trajectory and breadth regime at each observation.
- CE/PE premium return and excursion for each predeclared contract bucket.
- Cost-aware results using observed spread/fees/slippage assumptions; clearly label unavailable cost inputs.
- Event sample count, missing-data count, confidence intervals, distribution quantiles and outlier sensitivity.

Segment results by zone type, time of day, volatility regime, gap state, breadth-at-t0, breadth change after t0, and market regime. Avoid leakage: features must be known at or before the decision timestamp. Use chronological train/validation/test splits and walk-forward evaluation; report untouched out-of-sample results separately.

## 5. Research roles and approval

Use independent roles: (1) quant/statistics, (2) candle/microstructure, (3) time-series/regime, (4) options, (5) independent auditor. Evaluate available models on the same fixed tasks and datasets before selecting models; do not label a model "best" without measured comparison.

Models may propose hypotheses and explain results. Deterministic code computes metrics. The auditor checks data leakage, survivorship/universe bias, contract selection, timestamp alignment, sample sizes, multiple testing, costs and reproducibility. No model may change the original Wick Zone formula or silently promote a hypothesis to a live rule. Every accepted candidate must be versioned with its data range, formula hash, experiment configuration and approval record.

## 6. Data readiness gates

The current live subscription set is not proof of options coverage. Before showing an option research result, verify that the required option tokens/contracts are actually resolved and that historical/live option candles exist. If unavailable, show "OPTIONS DATA NOT CONNECTED" and do not substitute Yahoo, Upstox, synthetic premiums, or underlying-index candles.

Before breadth is called valid, verify all configured constituent opening references, the per-stock zone formation state, same-minute close availability and denominator coverage. Display partial coverage explicitly.

## 7. Acceptance tests

1. An event's t0 equals the exact zone-formation candle timestamp.
2. Breadth before t0 is not used as post-formation evidence; breadth at and after t0 is timestamp-aligned.
3. A stock enters breadth only after its own zone forms.
4. NOT_FORMED and UNAVAILABLE are excluded from the formed denominator and separately counted.
5. Missing stock minutes are not forward-filled.
6. Above% and Below% are rendered on a distinct 0–100% scale aligned with NIFTY candles.
7. Option observations match exact expiry, strike, CE/PE and timestamp; no contract is silently substituted.
8. Option results report sample count, missing coverage, spread/liquidity and costs.
9. Contract buckets and observation windows are declared before results are inspected.
10. Walk-forward/out-of-sample results are reported separately from in-sample discovery.
11. Fixed SL/TP are absent; no automatic order placement exists.
12. Re-running the same versioned experiment on the same data reproduces the same metrics.
