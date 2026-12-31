"""Angel One SmartAPI WebSocket adapter with automatic scrip-master discovery."""
import os, json, threading, time, logging, socket, ipaddress, requests
from datetime import datetime, date, time as clock_time, timedelta
from urllib.parse import urljoin
from zoneinfo import ZoneInfo
from app.feed.instrument_master import resolve_instruments
from logzero import logger as smartapi_logger

# OpenAlgo's Angel adapter uses one shared process-wide history limiter because
# Angel applies the historical request budget per client code, not per caller.
_HISTORY_RATE_LOCK = threading.Lock()
_HISTORY_NEXT_ALLOWED = 0.0
_HISTORY_MIN_INTERVAL = 0.5  # 2 requests/second, below Angel's documented 3/s.

def _pace_history_request():
    global _HISTORY_NEXT_ALLOWED
    with _HISTORY_RATE_LOCK:
        now = time.monotonic()
        slot = max(now, _HISTORY_NEXT_ALLOWED)
        _HISTORY_NEXT_ALLOWED = slot + _HISTORY_MIN_INTERVAL
    delay = slot - now
    if delay > 0:
        time.sleep(delay)

def _penalize_history_stream(seconds):
    global _HISTORY_NEXT_ALLOWED
    with _HISTORY_RATE_LOCK:
        _HISTORY_NEXT_ALLOWED = max(_HISTORY_NEXT_ALLOWED, time.monotonic()) + seconds

def _minute_coverage(from_dt, to_dt, seen_minutes, now=None):
    """Measure completed one-minute bars; the currently forming minute is excluded."""
    ist = ZoneInfo("Asia/Kolkata")
    current = (now or datetime.now(ist)).astimezone(ist).replace(second=0, microsecond=0)
    session_last_bar = from_dt.replace(hour=15, minute=29, second=0, microsecond=0)
    completed_to = min(to_dt, current - timedelta(minutes=1), session_last_bar)
    if completed_to < from_dt:
        return {"expected": 0, "received": 0, "missing": 0, "missing_first": [], "complete": True}
    expected = int((completed_to - from_dt).total_seconds() // 60) + 1
    missing_stamps = [
        int((from_dt + timedelta(minutes=i)).timestamp())
        for i in range(expected)
        if int((from_dt + timedelta(minutes=i)).timestamp()) not in seen_minutes
    ]
    return {
        "expected": expected,
        "received": expected - len(missing_stamps),
        "missing": len(missing_stamps),
        "missing_first": [
            datetime.fromtimestamp(stamp, ist).strftime("%H:%M")
            for stamp in missing_stamps[:12]
        ],
        "complete": not missing_stamps,
    }

def _build_history_windows(start_date, end_date):
    """Return newest-first windows: today's session first, then <=30-day chunks."""
    if start_date > end_date:
        return []
    windows = []
    if end_date.weekday() < 5:
        windows.append((end_date, end_date))
    cursor = end_date - timedelta(days=1)
    while cursor >= start_date:
        first = max(start_date, cursor - timedelta(days=29))
        if any((first + timedelta(days=offset)).weekday() < 5
               for offset in range((cursor - first).days + 1)):
            windows.append((first, cursor))
        cursor = first - timedelta(days=1)
    return windows

class AngelOneFeed:
    def __init__(self,on_tick,on_candle=None):
        self.on_tick=on_tick
        self.on_candle=on_candle or (lambda token, candle: None)
        self.history_thread=None
        self.thread=None
        self.history_session=requests.Session()
        self.instruments=None
        self.state={"provider":"angel_one","configured":False,"socket_open":False,"connected":False,"subscriptions":0,"last_message_at":None,"last_error":None,"auth_state":"not_started","instrument_master":"not loaded","stock_count":0}

    def start(self):
        keys=["ANGEL_API_KEY","ANGEL_CLIENT_CODE","ANGEL_PIN","ANGEL_TOTP_SECRET"]
        missing=[key for key in keys if not os.getenv(key)]
        if missing:
            self.state["last_error"]="Missing Angel One authentication settings: "+", ".join(missing)
            return
        self.state["configured"]=True
        self.thread=threading.Thread(target=self._run,daemon=True,name="angel-one-feed")
        self.thread.start()

    def _configure_smartapi_network_headers(self, smart):
        """Replace SmartAPI SDK's hard-coded IP headers with this Render instance's real network identity.

        The upstream SDK detects the public IP, then overwrites it with a fixed
        historical address and uses loopback for the local IP. SmartAPI REST
        requests require X-ClientPublicIP and X-ClientLocalIP, so correct them
        before login and all subsequent REST calls.
        """
        response = requests.get("https://api.ipify.org", timeout=8)
        response.raise_for_status()
        public_ip = str(response.text).strip()
        ipaddress.ip_address(public_ip)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("1.1.1.1", 80))
            local_ip = probe.getsockname()[0]
        ipaddress.ip_address(local_ip)
        smart.clientPublicIp = public_ip
        smart.clientLocalIp = local_ip
        self.state["rest_network_headers"] = "runtime_ip_configured"

    def _get_historical_candles(self, smart, params):
        """Send the official SmartAPI candle request using the proven adapter pattern.

        This mirrors SmartConnect.getCandleData's exact route, JSON body and
        requestHeaders(), while retaining HTTP status/content-type so a plain-text
        403 is diagnosed correctly instead of becoming a misleading JSON parse error.
        """
        headers = smart.requestHeaders()
        if getattr(smart, "access_token", None):
            headers["Authorization"] = "Bearer " + smart.access_token
        route = smart._routes["api.candle.data"]
        url = urljoin(smart.root, route)
        response = self.history_session.post(
            url,
            data=json.dumps(dict(params)),
            headers=headers,
            timeout=smart.timeout,
            verify=not getattr(smart, "disable_ssl", False),
            proxies=getattr(smart, "proxies", None) or {},
        )
        content_type = response.headers.get("Content-Type", "unknown")
        try:
            payload = response.json()
        except ValueError:
            body = (response.text or "")[:240]
            raise RuntimeError(
                f"Historical HTTP {response.status_code} [{content_type}]: {body}"
            )
        if not isinstance(payload, dict):
            raise RuntimeError(
                f"Historical HTTP {response.status_code} [{content_type}]: non-object JSON response"
            )
        if response.status_code >= 400:
            message = payload.get("message") or payload.get("error") or response.text[:180]
            raise RuntimeError(f"Historical HTTP {response.status_code}: {message}")
        payload["_http_status"] = response.status_code
        payload["_content_type"] = content_type
        return payload

    def _backfill_today(self, smart):
        """Load today's 09:15 session first, then six-month history in <=30-day chunks."""
        ist = ZoneInfo("Asia/Kolkata")
        now = datetime.now(ist).replace(second=0, microsecond=0)
        open_time = now.replace(hour=9, minute=15, second=0, microsecond=0)
        if now < open_time:
            end_date = now.date() - timedelta(days=1)
            end_clock = clock_time(15, 30)
        else:
            end_date = now.date()
            end_clock = min(now.time().replace(tzinfo=None), clock_time(15, 30))
        while end_date.weekday() >= 5:
            end_date -= timedelta(days=1)

        durable = bool(getattr(self.on_candle, "persistent", False))
        start_date = end_date - timedelta(days=182) if durable else end_date
        windows = _build_history_windows(start_date, end_date)
        # Cash constituents are the primary deliverable: request all 50 first.
        # Index/futures/other symbols must not consume the first slots in a partial run.
        items = [
            item for item in [
                *self.instruments["stocks"].values(),
                self.instruments["nifty"],
                self.instruments["futures"],
                self.instruments["sensex"],
            ] if item and item.get("token")
        ]
        expected = len(items) * len(windows)
        self.state.update(
            history_state="backfilling",
            history_started_at=datetime.now(ist).isoformat(),
            history_start_date=start_date.isoformat(),
            history_end_date=end_date.isoformat(),
            history_window_days=(end_date - start_date).days + 1,
            history_chunk_days=30,
            history_priority="today_first",
            history_storage="postgresql" if durable else "memory_only",
            history_storage_warning=None if durable else
                "Six-month replay requires reachable PostgreSQL storage; today's session is loaded first.",
            history_expected_symbols=len(items),
            history_symbols=0,
            history_today_symbols=0,
            history_total_symbols_completed=0,
            history_candles=0,
            history_requests_expected=expected,
            history_requests_completed=0,
            history_errors=[],
        )

        total = 0
        done_requests = 0
        today_done = set()
        today_coverage = {}
        completed_all = set()
        failed_symbols = set()
        errors = []

        for window_index, (first, last) in enumerate(windows):
            is_today = (first == end_date and last == end_date and window_index == 0)
            for item in items:
                symbol = item.get("symbol", "unknown")
                token = str(item["token"])
                from_dt = datetime.combine(first, clock_time(9, 15), tzinfo=ist)
                to_clock = end_clock if is_today else clock_time(15, 30)
                to_dt = datetime.combine(last, to_clock, tzinfo=ist)
                params = {
                    "exchange": item["exchange"],
                    "symboltoken": token,
                    "interval": "ONE_MINUTE",
                    "fromdate": from_dt.strftime("%Y-%m-%d %H:%M"),
                    "todate": to_dt.strftime("%Y-%m-%d %H:%M"),
                }
                self.state.update(
                    history_current_symbol=symbol,
                    history_current_from=first.isoformat(),
                    history_current_to=last.isoformat(),
                    history_retry_count=0,
                    history_last_error=None,
                    history_retry_seconds=0,
                )

                last_error = None
                success = False
                coverage_complete = not is_today
                attempt = 0
                while attempt < 3:
                    _pace_history_request()
                    try:
                        response = self._get_historical_candles(smart, params)
                        if not response.get("status"):
                            message = response.get("message", "historical API returned status=false")
                            code = response.get("errorcode", "")
                            raise RuntimeError(f"{code} {message}".strip())

                        rows = response.get("data")
                        if not isinstance(rows, list):
                            raise RuntimeError("Historical API returned no candle list")
                        accepted_rows = 0
                        seen_minutes = set()
                        for row in rows:
                            if not isinstance(row, (list, tuple)) or len(row) < 5:
                                continue
                            stamp = datetime.fromisoformat(str(row[0]).replace("Z", "+00:00"))
                            if stamp.tzinfo is None:
                                stamp = stamp.replace(tzinfo=ist)
                            stamp = stamp.astimezone(ist)
                            if stamp < from_dt or stamp > to_dt:
                                continue
                            candle = {
                                "time": int(stamp.timestamp()),
                                "open": float(row[1]),
                                "high": float(row[2]),
                                "low": float(row[3]),
                                "close": float(row[4]),
                                "volume": int(float(row[5])) if len(row) > 5 and row[5] not in (None, "") else None,
                                "source": "historical",
                            }
                            if candle["high"] < max(candle["open"], candle["close"], candle["low"]) or candle["low"] > min(candle["open"], candle["close"]):
                                continue
                            self.on_candle(token, candle)
                            total += 1
                            accepted_rows += 1
                            seen_minutes.add(int(stamp.timestamp()) - int(stamp.timestamp()) % 60)

                        if is_today:
                            coverage = _minute_coverage(from_dt, to_dt, seen_minutes)
                            coverage_complete = coverage["complete"]
                            today_coverage[symbol] = {
                                "token": token,
                                "expected": coverage["expected"],
                                "received": coverage["received"],
                                "missing": coverage["missing"],
                                "missing_first": coverage["missing_first"],
                                "complete": coverage["complete"],
                            }

                        # A 200/status=true response with no usable candles is NOT
                        # proof that today's symbol history was retrieved.
                        if is_today and accepted_rows == 0:
                            raise RuntimeError("Historical API returned zero valid 1-minute candles for today's session")
                        success = True
                        done_requests += 1
                        last_error = None
                        break
                    except Exception as exc:
                        last_error = f"{type(exc).__name__}: {str(exc)[:240]}"
                        lowered = last_error.lower()
                        rate_limited = (
                            "exceeding access rate" in lowered
                            or "access rate" in lowered
                            or "too many requests" in lowered
                            or "rate limit" in lowered
                        )
                        attempt += 1
                        if rate_limited:
                            # Do not repeat a request after an explicit access-rate
                            # denial. Repeating it cannot repair the response and
                            # risks extending the provider-side block.
                            errors.append({
                                "symbol": symbol, "token": token,
                                "from": first.isoformat(), "to": last.isoformat(),
                                "error": last_error,
                            })
                            self.state.update(
                                history_state="blocked",
                                history_retry_count=attempt,
                                history_last_error=last_error,
                                history_retry_seconds=0,
                                history_today_symbols=len(today_done),
                                history_symbols=len(today_done),
                                history_coverage=today_coverage,
                                history_coverage_complete=len(today_done),
                                history_coverage_incomplete=sum(1 for item in today_coverage.values() if not item["complete"]),
                                history_total_symbols_completed=len(completed_all),
                                history_candles=total,
                                history_requests_completed=done_requests,
                                history_errors=errors,
                                history_blocked_reason="Historical endpoint returned an explicit access-rate denial; stopped immediately without retrying.",
                            )
                            return
                        if attempt >= 2:
                            break

                if success:
                    if is_today and coverage_complete:
                        today_done.add(token)
                    if window_index == len(windows) - 1:
                        completed_all.add(token)
                else:
                    failed_symbols.add(token)
                    errors.append({
                        "symbol": symbol, "token": token,
                        "from": first.isoformat(), "to": last.isoformat(),
                        "error": last_error or "historical request failed",
                    })

                self.state.update(
                    history_state="backfilling",
                    history_today_symbols=len(today_done),
                    history_symbols=len(today_done),
                    history_coverage=today_coverage,
                    history_coverage_complete=len(today_done),
                    history_coverage_incomplete=sum(1 for item in today_coverage.values() if not item["complete"]),
                    history_total_symbols_completed=len(completed_all),
                    history_candles=total,
                    history_requests_completed=done_requests,
                    history_errors=errors,
                )

        self.state.update(
            history_state=("ready" if not errors and len(today_done) == len(items) else ("partial" if today_coverage or today_done else "error")),
            history_completed_at=datetime.now(ist).isoformat(),
            history_symbols=len(today_done),
            history_today_symbols=len(today_done),
            history_coverage=today_coverage,
            history_coverage_complete=len(today_done),
            history_coverage_incomplete=sum(1 for item in today_coverage.values() if not item["complete"]),
            history_total_symbols_completed=len(completed_all - failed_symbols),
            history_candles=total,
            history_requests_completed=done_requests,
            history_errors=errors,
        )

    def _run(self):
        try:
            import pyotp
            from SmartApi import SmartConnect
            from SmartApi.smartWebSocketV2 import SmartWebSocketV2
            # SmartAPI logs request headers on failed calls, including X-PrivateKey.
            # Suppress credential-bearing SDK logs; sanitized status remains available.
            smartapi_logger.disabled = True
            smartapi_logger.setLevel(logging.CRITICAL)
            self.state["instrument_master"]="downloading"
            self.instruments=resolve_instruments()
            self.state.update(instrument_master="loaded",subscriptions=sum(len(x["tokens"]) for x in self.instruments["token_list"]),stock_count=self.instruments["stock_count"],universe_source=self.instruments["universe_source"],missing_stocks=self.instruments["missing_stocks"],resolved_at=self.instruments["resolved_at"],instruments={"nifty":self.instruments["nifty"],"futures":self.instruments["futures"],"sensex":self.instruments["sensex"]})
            api_key,client=os.environ["ANGEL_API_KEY"],os.environ["ANGEL_CLIENT_CODE"]
            smart=SmartConnect(api_key=api_key)
            try:
                self._configure_smartapi_network_headers(smart)
            except Exception as exc:
                # Keep the live WebSocket available, but do not issue historical
                # requests with the SDK's known hard-coded/loopback IP headers.
                self.state.update(
                    rest_network_headers="unavailable",
                    history_state="error",
                    history_error_class="smartapi_network_identity_unavailable",
                    history_next_action="The server could not determine its public/local IP headers; retry after network access is restored.",
                    history_errors=[{"symbol":"NIFTY","error":f"REST network identity unavailable: {type(exc).__name__}"}]
                )
            self.state["auth_state"]="authenticating"
            session=smart.generateSession(client,os.environ["ANGEL_PIN"],pyotp.TOTP(os.environ["ANGEL_TOTP_SECRET"]).now())
            if not session or not session.get("status"):
                self.state["auth_state"]="failed"
                safe_message = (session or {}).get("message","Angel One rejected the login credentials") if isinstance(session,dict) else "Angel One returned an invalid login response"
                error_code = (session or {}).get("errorcode","") if isinstance(session,dict) else ""
                detail = f"{error_code} {safe_message}".strip()
                self.state["last_error"] = f"Angel One login rejected: {detail[:180]}"
                raise RuntimeError(f"Angel One login rejected: {detail[:180]}")
            self.state["auth_state"]="authenticated"
            if self.state.get("rest_network_headers") == "runtime_ip_configured":
                self.history_thread=threading.Thread(target=self._backfill_today,args=(smart,),daemon=True,name="angel-history-backfill")
                self.history_thread.start()
            ws=SmartWebSocketV2(session["data"]["jwtToken"],api_key,client,smart.getfeedToken())
            def opened(_):
                self.state.update(socket_open=True,connected=False,last_error=None)
                ws.subscribe("wickdesk-live",3,self.instruments["token_list"])
            def received(_,message):
                if isinstance(message,dict) and self.on_tick(message):
                    self.state.update(connected=True,last_message_at=time.time())
            def failed(_,error):
                self.state.update(socket_open=False,connected=False,last_error=str(error))
            def closed(_):
                self.state.update(socket_open=False,connected=False)
            ws.on_open,ws.on_data,ws.on_error,ws.on_close=opened,received,failed,closed
            ws.connect()
        except Exception as exc:
            if self.state.get("auth_state") == "authenticating":
                self.state["auth_state"]="failed"
            self.state.update(socket_open=False,connected=False,last_error=f"{type(exc).__name__}: {exc}")
