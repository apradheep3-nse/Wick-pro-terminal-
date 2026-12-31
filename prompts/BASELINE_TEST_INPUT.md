# WICK PRO — SEPARATE TEST INPUT (91.6)

Use this exact input for a separate 91.6 test run. It is not the global application default and is not a claim that a backtest has already run.

## Run configuration

strategy_name: "NIFTY 5 Independent Accumulation Zones + 57 Pts S/R"
strategy_source: "Original user-provided Pine Script and matching backend source"
baseline_version: "WICK-TEST-91.6"
lower_wick_threshold: 91.6
gap_activation_threshold: 0
session_timezone: "Asia/Kolkata"
session_start: "09:15"
session_end: "15:30"
stop_loss_nifty_points: 15
target_nifty_points: 30
end_of_day_exit: "15:25"
support_resistance_offset_points: 57
nifty_option_strike_interval: 50
opening_reference_recovery_deadline: "09:20"
include_recovered_0915_lower_wick_once: true
preserve_five_independent_zones: true
preserve_original_formula_order: true
allow_overnight_gap_as_intraday_gap: false
allow_forward_filled_ohlc: false
allow_estimated_opening_price: false
automatic_order_placement: false

## Required inputs

- Original Pine Script source, including all five zone formulas and inputs.
- Original backend source and calculation tests.
- 1-minute NIFTY candles.
- 1-minute NIFTY Futures candles with contract identity and expiry/roll metadata.
- Stock candle data and historical universe metadata for breadth/stock-zone work.
- Historical CE/PE option data only for option experiments, including timestamp, expiry, strike, option type, premium or bid/ask, volume, OI, IV, delta and quote freshness where available.

Do not assume a file exists. Inventory provided files and explicitly list missing inputs.

## First run sequence

1. Verify source and map all five independent zones.
2. Audit NIFTY and NIFTY Futures 1-minute data quality and coverage.
3. Reproduce this separate 91.6 test configuration exactly with no parameter optimization.
4. Compare computed zone activation timestamps, zone high/low, accumulated values and session resets against source/tests.
5. Produce baseline trades using SL 15, TP 30 and EOD 15:25 only where the original strategy defines an entry; do not invent an entry rule.
6. Report gross and net results, sample sizes, costs, uncertainty and data limitations.
7. Freeze the baseline run and its hashes before running the 24 experiments.

## Mandatory output

- Formula/source parity report.
- Data inventory and quality report.
- Session-by-session zone ledger.
- Exact 91.6 test-run result card.
- Trade log, if an executable entry/exit rule is established.
- Unresolved discrepancies and missing data.
- Run manifest with source commit, data hashes, config, code version and random seed.

## Critical instruction

Do not invent the original five zone formulas if source is missing. Do not assume a zone event automatically means a trade. Do not report a win rate if no valid trade definition exists. Mark the task UNVERIFIED or UNRUN when required evidence is absent.

## Threshold clarification — configurable test input
This file defines the 91.6-point test run only. It does not make 91.6 a permanently fixed application setting. The Wick Desk specification's default user input is 51 points. Both 51 and 91.6 must be selectable as separate backtest configurations, and the engine must accept other user-supplied values without code changes. Store the exact threshold in every run manifest. Compare thresholds on the same data, strategy rules, costs and chronological validation splits. Do not tune on the final holdout.
