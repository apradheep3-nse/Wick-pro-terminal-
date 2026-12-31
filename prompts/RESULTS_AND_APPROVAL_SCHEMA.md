# WICK PRO — RESULTS AND APPROVAL SCHEMA

## Evidence labels
- VERIFIED RESULT: reproducible deterministic run with recorded data/config/code IDs.
- OBSERVATION: descriptive fact, not proof of predictive edge.
- HYPOTHESIS: proposed relationship not yet tested.
- UNRUN: not executed; state missing data/implementation/compute.
- INCONCLUSIVE: executed but uncertainty/sample does not support conclusion.
- REJECTED: tested and failed predeclared criteria or falsified.

Never upgrade a hypothesis or observation without a run artifact.

## Result record
Each result must contain run ID, experiment ID, title, status, hypothesis, exact timestamp-safe rule, strategy/source/config version, data source, symbols, timeframe, date range, eligible sessions, quality report, signals, completed trades, wins/losses, win rate, average winner/loser, gross/net expectancy, profit factor, max drawdown, frequency, entry/exit rule, spread, slippage, fees, same-bar collision rule, chronological train/validation/untouched test metrics, confidence interval, benchmark, limitations and verdict reason.

Use null for unavailable/not computed. Never replace null with zero. Report NIFTY point metrics separately from option rupee P&L.

## Candidate models
Compare logistic regression, random forest, gradient-boosted trees and small MLP/neural network when sample size supports them. Use same timestamp-safe features and chronological folds. Preprocessing, imputation, scaling, feature selection, tuning and calibration must occur within training folds. Compare against no-trade, original deterministic Wick Zone, simple-feature and naive base-rate baselines. Classification metrics are supplemental; final evaluation is trade-based net of costs.

## Approval gate
All mandatory criteria must pass:
1. Original formula parity confirmed.
2. No unresolved critical data-quality defect.
3. Exact executable timestamp-safe signal/trade rule.
4. Positive net expectancy after realistic costs.
5. Adequate sample size and uncertainty.
6. Stability across chronological folds and regimes.
7. Untouched out-of-sample confirmation.
8. Acceptable drawdown/risk under predeclared limits.
9. Independent Claude Sonnet review.
10. No unresolved critical leakage or execution optimism.

If any fails: NO VERIFIED EDGE / NO TRADE. Optional OpenRouter review must be marked NOT RUN if unavailable; it cannot replace independent calculations.

## Final report order
1. Executive decision: APPROVED CANDIDATE or NO VERIFIED EDGE / NO TRADE.
2. What data was actually available and tested.
3. Original strategy reconstruction and formula parity.
4. Data quality and coverage.
5. Locked 91.6 baseline.
6. All 24 experiments, including unrun reasons.
7. Feature interactions and ML comparison.
8. Walk-forward and untouched holdout results.
9. Independent review and disagreements.
10. Risk, costs, limitations and failure conditions.
11. Exact approved rule, if any.
12. Reproduction steps and artifact/run IDs.