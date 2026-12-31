import json
from datetime import date, timedelta

import pytest

from app.feed.angel_one import AngelOneFeed, _build_history_windows


def test_history_windows_fetch_today_first_and_never_exceed_30_days():
    start = date(2026, 7, 2)
    end = date(2026, 12, 31)

    windows = _build_history_windows(start, end)

    assert windows[0] == (end, end)
    assert windows[1][1] == end - timedelta(days=1)
    assert all((last - first).days < 30 for first, last in windows)

    covered = set()
    for first, last in windows:
        day = first
        while day <= last:
            covered.add(day)
            day += timedelta(days=1)
    assert covered == {start + timedelta(days=i) for i in range((end - start).days + 1)}


def test_history_windows_for_single_trading_day():
    day = date(2026, 12, 31)
    assert _build_history_windows(day, day) == [(day, day)]


class FakeResponse:
    def __init__(self, status_code=200, body=None, text=None, content_type="application/json"):
        self.status_code = status_code
        self._body = body
        self.text = text if text is not None else json.dumps(body)
        self.headers = {"Content-Type": content_type}

    def json(self):
        if self._body is None:
            raise ValueError("not JSON")
        return self._body


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.call = None

    def post(self, url, **kwargs):
        self.call = (url, kwargs)
        return self.response


class FakeSmartConnect:
    root = "https://apiconnect.angelone.in"
    _routes = {
        "api.candle.data": "/rest/secure/angelbroking/historical/v1/getCandleData"
    }
    access_token = "test-jwt"
    timeout = 7
    disable_ssl = False
    proxies = {}

    def requestHeaders(self):
        return {
            "Content-type": "application/json",
            "X-PrivateKey": "test-key",
            "X-ClientPublicIP": "203.0.113.10",
        }


def test_history_request_matches_smartapi_route_headers_and_payload():
    response = FakeResponse(body={"status": True, "data": []})
    session = FakeSession(response)
    feed = AngelOneFeed(lambda *_: None)
    feed.history_session = session
    params = {
        "exchange": "NSE",
        "symboltoken": "99926000",
        "interval": "ONE_MINUTE",
        "fromdate": "2026-12-31 09:15",
        "todate": "2026-12-31 14:20",
    }

    result = feed._get_historical_candles(FakeSmartConnect(), params)

    url, kwargs = session.call
    assert url.endswith("/rest/secure/angelbroking/historical/v1/getCandleData")
    assert kwargs["headers"]["Authorization"] == "Bearer test-jwt"
    assert kwargs["headers"]["X-PrivateKey"] == "test-key"
    assert json.loads(kwargs["data"]) == params
    assert result["status"] is True


def test_plain_text_rate_limit_preserves_http_status_and_body():
    response = FakeResponse(
        status_code=403,
        body=None,
        text="Access denied because of exceeding access rate",
        content_type="text/plain",
    )
    feed = AngelOneFeed(lambda *_: None)
    feed.history_session = FakeSession(response)

    with pytest.raises(RuntimeError, match="Historical HTTP 403.*exceeding access rate"):
        feed._get_historical_candles(FakeSmartConnect(), {"exchange": "NSE"})
