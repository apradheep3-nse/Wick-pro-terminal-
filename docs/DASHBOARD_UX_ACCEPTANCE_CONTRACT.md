# Wick Desk dashboard and terminal UX acceptance contract

Status: product/layout acceptance reference. This document defines the required terminal experience; it does not claim the current frontend already meets it.

## 1. Product principle

Wick Desk must behave like a professional market terminal, not a long diagnostics webpage. The primary screen must answer immediately:
- What is the market doing?
- Where is NIFTY relative to the active Wick Zone?
- Is breadth confirming or diverging?
- Which stocks need attention?
- Is market data complete, live, stale, or partial?

Do not make users scroll through hundreds of symbols or repeated status rows to reach core trading information.

## 2. Information hierarchy

### Persistent compact header
Show only essential global state:
- Wick Desk identity
- Market session state (PRE-OPEN / LIVE / CLOSED)
- Feed state and last update time
- Data coverage indicator
- Connection/settings access

Do not place large diagnostic paragraphs in the header.

### Compact market strip
Use a single compact strip of validated quote tiles:
- NIFTY 50
- NIFTY Futures
- SENSEX
- India VIX (only when a correct instrument/data source is available)

Each tile shows price, change/change percent when valid, and a clear stale/unknown marker. Never show an incorrectly mapped price as a valid index quote.

### Main workspace
The NIFTY candlestick chart is the visual anchor and receives the largest usable area.
- Show historical session candles from 09:15 IST and continue with live updates.
- Overlay original Wick Zone levels and state.
- Overlay Above% and Below% breadth on the same time axis with a secondary percentage scale.
- Provide compact timeframe and date/session controls.
- Keep chart interactions usable on Android touch screens and desktop.
- Do not create separate, disconnected charts for information that belongs on the same timeline.

### Supporting workspace
Use a responsive two-column desktop layout and a compact mobile layout:
- Desktop: main chart/workspace with a narrow supporting rail.
- Mobile: chart first, then compact market/breadth summaries and instrument detail panels.
- Use tabs, collapsible panels, or a focused instrument drawer for secondary content.
- Avoid a single long page containing every subsystem expanded at once.

## 3. Stock universe and watchlist

The NIFTY 50 list and any larger 500-stock universe must never render as hundreds of full-width rows in the main page flow.

Required behavior:
- A compact watchlist panel with a fixed/max height and its own internal scrolling area.
- Search by symbol/company; filter by index/universe, sector, status, and price/zone condition where data supports it.
- Sort by symbol, change, volume, breadth state, zone distance, and data status when those values are available.
- Virtualized/windowed rendering for large lists (500+ instruments); only visible rows plus a small buffer should be mounted.
- Compact rows with consistent columns and no large cards per symbol.
- Pin/favourite a small set of instruments at the top.
- Selecting a row opens/focuses an instrument detail view; it must not append a new page section.
- Show all symbols' mapping/history/live status even before a tick arrives.
- Separate last traded price from candle-history readiness. A quote is not proof of a complete session.
- Show counts such as 50/50 mapped, 48/50 history-ready, 46/50 live; never hide missing or stale symbols.

## 4. Page length and navigation

The primary terminal should fit the main market picture and essential controls within one screen on common mobile and desktop viewports, subject to device size.
- No 500-row page.
- No duplicated stock tables.
- No giant diagnostics section between chart and stock analysis.
- No repeated cards for each instrument.
- Use internal panel scrolling for lists and logs.
- Use focused views/drawers for detailed instrument data.
- Keep primary navigation concise: Overview, Chart/Strategy, Watchlist, Research/Backtest, Settings.
- Do not add decorative buttons or navigation for features that do not work.

## 5. Data-density and visual rules

- Prioritize chart, active zone, breadth, and selected instruments.
- Use compact typography and spacing while retaining readable touch targets.
- Use consistent number formatting, price precision, percentage precision, and IST timestamps.
- Use colour as a semantic signal (up/down/inside/stale/error), not decoration.
- Distinguish LIVE, STALE, PARTIAL, HISTORY READY, and UNRESOLVED clearly.
- Keep diagnostics collapsed or in a dedicated system panel. Show concise actionable errors, not raw stack traces in the main workspace.
- Avoid placeholder values that resemble real prices.
- Never show unknown instrument names as if they were valid stock symbols.

## 6. Mobile-first requirements

The user operates primarily on an Android phone.
- No mandatory horizontal page scrolling.
- Main chart must remain usable at phone width.
- Watchlist uses a bounded internal scroll region and compact columns/cards.
- Search and filters must be reachable without scrolling to the bottom of the page.
- Important quote, zone, breadth, and feed-coverage information must be visible near the top.
- Avoid hover-only interactions; every action must work with touch.
- Do not rely on a laptop-only setup to configure or operate the terminal.

## 7. Performance requirements

- Do not create hundreds of DOM rows on every quote update.
- Update only the affected instrument row and chart series.
- Use list virtualization/windowing for 500+ instruments.
- Batch or throttle non-critical UI updates; do not rerender the whole dashboard for every tick.
- Keep chart history loading separate from quote refresh polling.
- Avoid repeatedly downloading historical candles on each dashboard refresh.
- Ensure chart resize, panel switching, and mobile orientation do not reload or duplicate candle history.

## 8. Acceptance tests

Before calling the dashboard complete, verify:
1. On a phone viewport, the header, market strip, main chart, zone state, and breadth summary are accessible without scrolling through the stock universe.
2. A 50-stock universe is displayed in a bounded watchlist, not an expanding page table.
3. A 500-stock test universe remains responsive and renders only visible list rows plus a buffer.
4. Searching/selecting a stock opens details without extending the page length.
5. Repeated live ticks update only the relevant quote/row and chart candle.
6. Switching views does not lose the loaded session or create duplicate chart series.
7. Missing, stale, partial, and live data are visually distinct.
8. The dashboard never implies that current LTP-only data is historical candle coverage.
9. No dead controls, fake data, or unimplemented feature claims appear in the primary navigation.
10. The core market view remains usable on Android without a laptop.

## 9. Current observed frontend gap

The inspected frontend currently places the chart, a stock monitor table, connection form, and research/diagnostic panels in one vertically flowing page. The stock table appends a row when a token quote arrives. It has no bounded watchlist viewport, no search/filter/sort, no virtualization, and no focused instrument detail view. The diagnostics and secondary panels also consume page space. This is not an acceptable final terminal layout.
