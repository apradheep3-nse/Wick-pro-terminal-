from app import main

def test_historical_candles_are_kept_in_chronological_order():
    main.candle_store.clear()
    main._upsert_candle("NIFTY", {"time": 120, "open": 101, "high": 103, "low": 100, "close": 102})
    main._upsert_candle("NIFTY", {"time": 60, "open": 99, "high": 101, "low": 98, "close": 100})
    assert [x["time"] for x in main.candle_store["NIFTY"]] == [60, 120]

def test_live_tick_merges_with_historical_minute_without_losing_open():
    main.candle_store.clear()
    main._upsert_candle("NIFTY", {"time": 60, "open": 100, "high": 102, "low": 99, "close": 101})
    main._upsert_candle("NIFTY", {"time": 60, "open": 101, "high": 104, "low": 98, "close": 103, "source": "live"})
    row = list(main.candle_store["NIFTY"])[0]
    assert row == {"time": 60, "open": 100, "high": 104, "low": 98, "close": 103, "source": "live"}

def test_late_historical_bar_does_not_overwrite_live_close():
    main.candle_store.clear()
    main._upsert_candle("NIFTY", {"time": 60, "open": 100, "high": 104, "low": 98, "close": 103, "source": "live"})
    main._upsert_candle("NIFTY", {"time": 60, "open": 99, "high": 102, "low": 97, "close": 100})
    row = list(main.candle_store["NIFTY"])[0]
    assert row == {"time": 60, "open": 99, "high": 104, "low": 97, "close": 103, "source": "live"}
