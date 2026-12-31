"""Independent stock Wick Zone threshold conversion and calculation."""
from math import isfinite
from typing import Iterable

from app.engines.strategy import Candle, Zone, build_zone


def stock_wick_threshold(
    nifty_wick_input: float,
    nifty_futures_open: float,
    stock_open: float,
) -> float:
    """Convert the NIFTY wick input to one stock's own opening-price scale.

    Formula: stock_open * nifty_wick_input / nifty_futures_open.
    Opening references must be validated by the caller; this function never
    substitutes or estimates a missing 09:15 reference.
    """
    values = (nifty_wick_input, nifty_futures_open, stock_open)
    if not all(isfinite(float(value)) for value in values):
        raise ValueError("wick input and opening references must be finite")
    wick, nifty_open, share_open = map(float, values)
    if wick <= 0 or nifty_open <= 0 or share_open <= 0:
        raise ValueError("wick input and opening references must be greater than zero")
    return share_open * wick / nifty_open


def calculate_stock_zone(
    candles: Iterable[Candle],
    nifty_wick_input: float,
    nifty_futures_open: float,
    stock_open: float,
) -> dict:
    """Build a stock's independent zone from its own chronological candles."""
    threshold = stock_wick_threshold(
        nifty_wick_input, nifty_futures_open, stock_open
    )
    zone: Zone = build_zone(candles, threshold)
    return {
        **zone.__dict__,
        "stock_threshold": threshold,
        "nifty_wick_input": float(nifty_wick_input),
        "nifty_futures_open": float(nifty_futures_open),
        "stock_open": float(stock_open),
    }
