from datetime import datetime
from zoneinfo import ZoneInfo

from app.feed.angel_one import _minute_coverage


IST = ZoneInfo("Asia/Kolkata")


def test_minute_coverage_reports_gaps_and_excludes_forming_minute():
    start = datetime(2026, 12, 31, 9, 15, tzinfo=IST)
    end = datetime(2026, 12, 31, 9, 19, tzinfo=IST)
    now = datetime(2026, 12, 31, 9, 20, tzinfo=IST)
    seen = {
        int(datetime(2026, 12, 31, minute, tzinfo=IST).timestamp())
        for minute in (15, 16, 18, 19)
    }

    result = _minute_coverage(start, end, seen, now=now)

    assert result["expected"] == 5
    assert result["received"] == 4
    assert result["missing"] == 1
    assert result["missing_first"] == ["09:17"]
    assert result["complete"] is False


def test_minute_coverage_does_not_require_current_forming_minute():
    start = datetime(2026, 12, 31, 9, 15, tzinfo=IST)
    end = datetime(2026, 12, 31, 9, 20, tzinfo=IST)
    now = datetime(2026, 12, 31, 9, 20, tzinfo=IST)
    seen = {
        int(datetime(2026, 12, 31, minute, tzinfo=IST).timestamp())
        for minute in range(15, 20)
    }

    result = _minute_coverage(start, end, seen, now=now)

    assert result["expected"] == 5
    assert result["received"] == 5
    assert result["missing"] == 0
    assert result["complete"] is True


def test_minute_coverage_stops_at_last_nse_minute_after_market_close():
    start = datetime(2026, 12, 31, 9, 15, tzinfo=IST)
    end = datetime(2026, 12, 31, 15, 30, tzinfo=IST)
    now = datetime(2026, 12, 31, 16, 0, tzinfo=IST)
    seen = {
        int(datetime(2026, 12, 31, hour, minute, tzinfo=IST).timestamp())
        for hour in range(9, 16)
        for minute in range(60)
        if (hour, minute) >= (9, 15) and (hour, minute) <= (15, 29)
    }

    result = _minute_coverage(start, end, seen, now=now)

    assert result["expected"] == 375
    assert result["received"] == 375
    assert result["missing"] == 0
    assert result["complete"] is True
