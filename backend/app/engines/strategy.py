from dataclasses import dataclass
from typing import Iterable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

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


def aggregate_candles(candles: Iterable[Candle], timeframe_minutes: int) -> list[Candle]:
    """Aggregate raw 1-minute candles into completed NSE-session candles."""
    if timeframe_minutes < 1 or timeframe_minutes > 60:
        raise ValueError("timeframe_minutes must be between 1 and 60")
    ist = ZoneInfo("Asia/Kolkata")
    ordered = sorted(candles, key=lambda c: _candle_datetime(c.timestamp))
    buckets: dict[tuple[str, int], list[Candle]] = {}
    for candle in ordered:
        dt = _candle_datetime(candle.timestamp).astimezone(ist)
        if dt.second != 0 or dt.microsecond != 0:
            dt = dt.replace(second=0, microsecond=0)
        minute_of_session = dt.hour * 60 + dt.minute - (9 * 60 + 15)
        if minute_of_session < 0 or minute_of_session >= 375:
            continue
        bucket_index = minute_of_session // timeframe_minutes
        key = (dt.date().isoformat(), bucket_index)
        buckets.setdefault(key, []).append(candle)

    result: list[Candle] = []
    for (session_date, bucket_index), rows in sorted(buckets.items()):
        start = datetime.fromisoformat(session_date).replace(tzinfo=ist) + timedelta(minutes=555 + bucket_index * timeframe_minutes)
        expected = min(timeframe_minutes, 375 - bucket_index * timeframe_minutes)
        # Only complete bars are eligible; never use a partial higher-timeframe candle.
        minute_keys = {_candle_datetime(row.timestamp).astimezone(ist).hour * 60 +
                       _candle_datetime(row.timestamp).astimezone(ist).minute for row in rows}
        expected_keys = {start.hour * 60 + start.minute + offset for offset in range(expected)}
        if not expected_keys.issubset(minute_keys):
            continue
        result.append(Candle(
            timestamp=start.isoformat(),
            open=rows[0].open,
            high=max(row.high for row in rows),
            low=min(row.low for row in rows),
            close=rows[-1].close
        ))
    return result


def _candle_datetime(value: str) -> datetime:
    try:
        if value.isdigit():
            return datetime.fromtimestamp(int(value), tz=ZoneInfo("UTC"))
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
        return parsed
    except (ValueError, OverflowError) as exc:
        raise ValueError(f"invalid candle timestamp: {value}") from exc
