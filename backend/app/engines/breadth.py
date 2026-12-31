"""Minute-by-minute stock breadth with explicit coverage and missing-data states."""

def classify(close: float, zone_high: float, zone_low: float) -> str:
    if close > zone_high:
        return "ABOVE"
    if close < zone_low:
        return "BELOW"
    return "INSIDE"


def breadth_snapshot(stock_rows: list[dict]) -> dict:
    """Classify only formed zones with a valid same-time close.

    Rows without a formed zone are counted as NOT_FORMED unless explicitly
    marked unavailable. Formed rows without a close are UNAVAILABLE. Neither
    category enters the eligible denominator.
    """
    counts = {"ABOVE": 0, "BELOW": 0, "INSIDE": 0}
    not_formed = 0
    unavailable = 0
    configured = len(stock_rows)

    for row in stock_rows:
        status = str(row.get("data_status", "")).upper()
        if status == "UNAVAILABLE":
            unavailable += 1
            continue
        if not row.get("zone_formed"):
            not_formed += 1
            continue
        if row.get("close") is None:
            unavailable += 1
            continue
        if row.get("zone_high") is None or row.get("zone_low") is None:
            unavailable += 1
            continue

        counts[classify(float(row["close"]), float(row["zone_high"]),
                        float(row["zone_low"]))] += 1

    eligible = sum(counts.values())
    percentages = {
        key: (value / eligible * 100.0 if eligible else 0.0)
        for key, value in counts.items()
    }
    return {
        "configured": configured,
        "eligible": eligible,
        "coverage_pct": (eligible / configured * 100.0 if configured else 0.0),
        "not_formed": not_formed,
        "unavailable": unavailable,
        "counts": counts,
        "percentages": percentages,
    }
