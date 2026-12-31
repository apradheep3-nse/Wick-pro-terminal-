# Wick Pro — Advanced Quant Terminal & AI Strategy Factory

This repository consolidates the Android/Termux Wick Pro build history, the live chart-engine design, the NIFTY-plus-stock-breadth chart specification, and the research-first AI Strategy Factory.

## Read the terminal design first
1. [Terminal architecture](docs/TERMINAL_ARCHITECTURE.md) — product modules, system design, previous Termux work and build order.
2. [Primary NIFTY chart + stock breadth](docs/PRIMARY_CHART_AND_STOCK_BREADTH_SPEC.md) — synchronized NIFTY candles, green Above% / red Below% overlay, secondary percent scale, breadth formulas and coverage.
3. [Live chart engine + data pipeline](docs/LIVE_CHART_ENGINE_AND_DATA_PIPELINE.md) — WebView/Lightweight Charts, SQLite, 1-minute candle builder, history chunks, live-feed health and recovery.
4. [Module agent prompts](prompts/MODULE_AGENT_PROMPTS.md) — section-owning AI agents for chart, breadth, Futures, options, volatility, backtesting and review.

## AI Strategy Factory
5. [Master factory prompt](prompts/MASTER_FACTORY_PROMPT.md) — five-stage research mission and locked invariants.
6. [AI team role prompts](prompts/AI_TEAM_AND_ROLE_PROMPTS.md) — GPT-6, Claude Sonnet, optional OpenRouter, Python and local application.
7. [24-experiment matrix](prompts/EXPERIMENT_MATRIX_24.md).
8. [Data and backtest contract](prompts/DATA_AND_BACKTEST_CONTRACT.md).
9. [Results and approval schema](prompts/RESULTS_AND_APPROVAL_SCHEMA.md).
10. [Baseline test input](prompts/BASELINE_TEST_INPUT.md).

## Locked Wick Pro baseline
Lower-wick threshold 91.6; gap activation 0; session 09:15–15:30 Asia/Kolkata; SL 15 NIFTY points; TP 30; EOD exit 15:25; S/R offset 57; NIFTY strike interval 50.

## Core chart decision
NIFTY is the main chart. Stock breadth is synchronized over the same time axis: green Above%, red Below%, independent 0–100% scale, with eligible coverage and Inside/Not-formed/Unavailable counts visible. No separate default breadth chart.

## Status discipline
The docs preserve earlier Termux implementation checkpoints, including the WebView Lightweight Charts engine, SQLite cache and calculation engines. They distinguish implemented checkpoints from unstable/unverified live-feed behavior and planned terminal modules. This repository's prompt/spec files do not themselves prove that market data is live or that a trading edge has been validated.

Original Pine Script and backend source remain authoritative. No Streamlit, no automatic order placement, no fabricated candles or results.