import pytest

from app.engines.breadth import breadth_snapshot
from app.engines.stock_zones import calculate_stock_zone, stock_wick_threshold
from app.engines.strategy import Candle


def test_stock_threshold_uses_stock_own_open_reference():
    # 56 NIFTY points / 25,750 futures open, scaled to a 1,200 stock open.
    assert stock_wick_threshold(56, 25750, 1200) == pytest.approx(2.60970873786)


def test_stock_zone_uses_converted_threshold_and_own_candles():
    candles = [
        Candle("2026-12-31T09:15:00+05:30", 1200, 1201, 1197.5, 1199),
        Candle("2026-12-31T09:16:00+05:30", 1199, 1200, 1195.5, 1197),
    ]
    result = calculate_stock_zone(candles, 56, 25750, 1200)
    assert result["formed"] is True
    assert result["formation_time"] == candles[1].timestamp
    assert result["high"] == 1200
    assert result["low"] == 1195.5
    assert result["stock_threshold"] == pytest.approx(2.60970873786)


@pytest.mark.parametrize("values", [(0, 25000, 100), (50, 0, 100), (50, 25000, -1)])
def test_stock_threshold_rejects_non_positive_inputs(values):
    with pytest.raises(ValueError):
        stock_wick_threshold(*values)


def test_stock_threshold_rejects_non_finite_inputs():
    with pytest.raises(ValueError):
        stock_wick_threshold(float("nan"), 25000, 100)


def test_breadth_reports_not_formed_and_unavailable_without_denominator_pollution():
    result = breadth_snapshot([
        {"zone_formed": True, "zone_high": 101, "zone_low": 99, "close": 102},
        {"zone_formed": True, "zone_high": 101, "zone_low": 99, "close": 98},
        {"zone_formed": False},
        {"zone_formed": True, "zone_high": 101, "zone_low": 99, "close": None},
        {"zone_formed": False, "data_status": "UNAVAILABLE"},
    ])
    assert result["configured"] == 5
    assert result["eligible"] == 2
    assert result["coverage_pct"] == 40
    assert result["not_formed"] == 1
    assert result["unavailable"] == 2
    assert result["counts"] == {"ABOVE": 1, "BELOW": 1, "INSIDE": 0}
    assert result["percentages"] == {"ABOVE": 50, "BELOW": 50, "INSIDE": 0}


def test_breadth_empty_input_has_zero_coverage():
    result = breadth_snapshot([])
    assert result["configured"] == 0
    assert result["eligible"] == 0
    assert result["coverage_pct"] == 0
