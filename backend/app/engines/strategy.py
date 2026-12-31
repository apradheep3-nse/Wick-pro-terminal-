from dataclasses import dataclass
from typing import Iterable

@dataclass(frozen=True)
class Candle:
    timestamp: str
    open: float
    high: float
    low: float
    close: float

@dataclass(frozen=True)
class Zone:
    formed: bool
    formation_time: str | None
    high: float | None
    low: float | None
    mid: float | None
    cumulative_wick: float
    threshold: float
    candles_seen: int

def lower_wick(c: Candle) -> float:
    return max(0.0, min(c.open, c.close) - c.low)

def build_zone(candles: Iterable[Candle], threshold: float = 51.0) -> Zone:
    if threshold <= 0:
        raise ValueError('threshold must be greater than zero')
    total = 0.0
    seen = 0
    for candle in candles:
        if candle.high < max(candle.open, candle.close, candle.low) or candle.low > min(candle.open, candle.close):
            raise ValueError(f'invalid OHLC at {candle.timestamp}')
        total += lower_wick(candle)
        seen += 1
        if total >= threshold:
            return Zone(True, candle.timestamp, candle.high, candle.low, (candle.high+candle.low)/2.0, total, threshold, seen)
    return Zone(False, None, None, None, None, total, threshold, seen)

def direction_state(closes: Iterable[float], zone_low: float) -> dict:
    below = 0
    confirmed = False
    state = 'WORKING_CALL'
    for close in closes:
        if confirmed:
            continue
        if close < zone_low:
            below += 1
            state = 'BELOW_1' if below == 1 else 'PUT_PENDING' if below == 2 else 'CONFIRMED_PUT'
            confirmed = below >= 3
        else:
            below = 0
            state = 'WORKING_CALL'
    return {'state': state, 'below_streak': below, 'confirmed_put': confirmed}
