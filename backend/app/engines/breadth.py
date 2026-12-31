"""Minute-by-minute stock breadth; missing candles are never forward-filled."""

def classify(close: float, zone_high: float, zone_low: float) -> str:
    if close > zone_high: return 'ABOVE'
    if close < zone_low: return 'BELOW'
    return 'INSIDE'

def breadth_snapshot(stock_rows: list[dict]) -> dict:
    counts = {'ABOVE': 0, 'BELOW': 0, 'INSIDE': 0}
    eligible = 0
    for row in stock_rows:
        if not row.get('zone_formed') or row.get('close') is None: continue
        eligible += 1
        counts[classify(float(row['close']), float(row['zone_high']), float(row['zone_low']))] += 1
    percentages = {k: (v / eligible * 100.0 if eligible else 0.0) for k, v in counts.items()}
    return {'eligible': eligible, 'counts': counts, 'percentages': percentages}
