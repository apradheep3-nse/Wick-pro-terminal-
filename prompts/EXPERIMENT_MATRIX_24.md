# WICK PRO — REQUIRED 24-EXPERIMENT MATRIX

Run experiments against a clearly named strategy profile and its declared baseline. Wick Desk uses 51 as its default, with 91.6 as a separate testable comparator. The original Pine compatibility profile uses its verified source configuration. Never combine profiles or hardcode a universal threshold. Changed threshold/rule is separately versioned. All 24 must be logged even if data is unavailable.

## A. NIFTY zone structure — 1 to 6
1. **Wick-threshold sensitivity:** compare 60, 75, 90, 91.6, 105 and 120. Keep other rules fixed within each profile. Report zone frequency, formation time, width and post-zone outcomes. Compare 51 and 91.6 as separately configured runs; the source-verified Pine profile remains separate.
2. **Gap activation:** test source-defined activation, baseline 0 and separately versioned alternatives. Do not count overnight gap as intraday. Measure activation timing, zone count and outcomes.
3. **Formation time:** compare predeclared time-of-day buckets; do not select buckets after seeing results.
4. **Formation-candle quality:** test range, body/wick proportions, direction, volume if available and prior-range location. Inputs must be known at signal time.
5. **Zone width:** test width in points and normalized units. Fit cutoffs only inside training folds.
6. **Accumulation speed:** test elapsed time, contributing candle count and accumulation rate; test incremental value beyond threshold/time.

## B. Price behavior and confirmation — 7 to 13
7. **First breakout:** define first valid close above/below activated zone; measure follow-through and false breaks.
8. **Multiple-close confirmation:** compare one-, two- and three-consecutive-close rules. Signal only after required close.
9. **Breakout strength:** test distance relative to zone width, range/ATR and fixed points using only available data.
10. **Breakout and retest:** define boundary retest, maximum window and rejection/acceptance rule; enter only after confirmation.
11. **Zone midpoint reaction:** test midpoint touch, rejection, reclaim and acceptance using zone candle high/low midpoint.
12. **False-break reversal:** define break then close back inside zone; include pessimistic fills and compare to no-trade.
13. **VWAP/opening-range context:** test VWAP position/slope and opening-range context only when timestamped source data supports it.

## C. Stock breadth and Futures — 14 to 20
14. **Net breadth:** reconstruct time-varying Above%/Below% using only eligible stocks and observations available at each timestamp.
15. **Breadth thresholds:** test predeclared cutoffs from 50% to 75%, recording numerator, denominator and coverage.
16. **Breadth persistence:** test consecutive-minute/bar persistence versus one-time spikes.
17. **Breadth acceleration:** test change over fixed trailing windows; no future values or centered smoothing.
18. **Eligible-stock coverage:** test quality versus valid coverage; minimum coverage chosen in training only.
19. **Stock-zone leadership:** test whether stocks forming their own converted Wick Zones lead/confirm NIFTY. Each stock accumulates its own wicks independently and uses its own opening reference scaled against NIFTY Futures opening reference.
20. **NIFTY Futures confirmation:** test futures price/zone/breakout confirmation with aligned candles and documented continuous-contract/roll methodology.

## D. CE/PE option behavior — 21 to 24
21. **CE/PE agreement:** test option-side confirmation aligned to NIFTY signal; no post-entry option data.
22. **Option premium breakout:** test premium structure after underlying signal; include bid/ask spread, stale quotes and realistic fills.
23. **ITM depth/delta:** compare ITM depth and delta buckets; previously explored delta 0.70 is a hypothesis, not established result. Delta must be timestamp-correct.
24. **IV/OI/liquidity:** test IV, OI, volume, bid-ask spread and quote freshness. Missing fields are not zero; reject unexecutable trades.

## Combination analysis after the 24
Identify stable incremental features. Test justified pairwise and selected multi-feature interactions. Compare logistic regression, random forest, gradient boosting and MLP/neural network only when sample size is adequate. Use nested chronological validation, training-only preprocessing/feature selection, calibration and simple baselines. Lock candidate before untouched holdout.

## Required result card
For each experiment: ID/title, falsifiable hypothesis, exact executable rule, source/data version, symbols/timeframe/date range, eligible sessions, signals/trades, wins/losses, win rate, average win/loss, gross/net expectancy, profit factor, max drawdown, costs/slippage, benchmark, uncertainty interval, train/validation/test, limitations and verdict.

Allowed verdicts: VERIFIED, INCONCLUSIVE, REJECTED, UNRUN — DATA REQUIRED, UNRUN — IMPLEMENTATION REQUIRED. Never omit an experiment or treat missing data as zero effect.