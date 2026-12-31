"""Angel One SmartAPI WebSocket adapter with automatic scrip-master discovery."""
import os, threading, time, logging, socket, ipaddress, requests
from datetime import datetime, time as clock_time
from zoneinfo import ZoneInfo
from app.feed.instrument_master import resolve_instruments
from logzero import logger as smartapi_logger

class AngelOneFeed:
    def __init__(self,on_tick,on_candle=None):
        self.on_tick=on_tick
        self.on_candle=on_candle or (lambda token, candle: None)
        self.history_thread=None
        self.thread=None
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
        """Use the official Angel One SmartAPI SDK historical-data method.

        This deliberately delegates URL, authentication headers, JSON encoding,
        and response handling to SmartConnect._request, matching the upstream
        smartapi-python implementation instead of maintaining a second HTTP client.
        """
        return smart.getCandleData(dict(params))

    def _backfill_today(self, smart):
        """Fetch six months in <=30-day windows when durable storage is configured."""
        from datetime import timedelta
        ist=ZoneInfo("Asia/Kolkata")
        now=datetime.now(ist).replace(second=0,microsecond=0)
        open_time=now.replace(hour=9,minute=15,second=0,microsecond=0)
        if now < open_time:
            end_date=now.date()-timedelta(days=1)
            end_clock=clock_time(15,30)
        else:
            end_date=now.date()
            end_clock=now.time().replace(tzinfo=None)
        durable=bool(getattr(self.on_candle,"persistent",False))
        start_date=end_date-timedelta(days=182) if durable else end_date
        # Fetch 14-calendar-day windows (well below SmartAPI's 30-day
        # maximum). This reduces ~130 requests per symbol to ~14 while
        # keeping each 1m response to roughly 3,750 candles.
        windows=[]
        cursor=start_date
        while cursor<=end_date:
            last=min(cursor+timedelta(days=13),end_date)
            if any((cursor+timedelta(days=offset)).weekday()<5
                   for offset in range((last-cursor).days+1)):
                windows.append((cursor,last))
            cursor=last+timedelta(days=1)
        items=[x for x in [self.instruments["nifty"],*self.instruments["stocks"].values(),
                           self.instruments["futures"],self.instruments["sensex"]] if x and x.get("token")]
        self.state.update(history_state="backfilling",history_started_at=datetime.now(ist).isoformat(),
            history_start_date=start_date.isoformat(),history_end_date=end_date.isoformat(),
            history_window_days=(end_date-start_date).days+1,
            history_storage="postgresql" if durable else "memory_only",
            history_storage_warning=None if durable else
              "Six-month replay requires DATABASE_URL with reachable PostgreSQL storage; only today's session is loaded.",
            history_expected_symbols=len(items),history_symbols=0,history_candles=0,
            history_requests_expected=len(items)*len(windows),history_requests_completed=0,history_errors=[])
        total=0; done_symbols=0; done_requests=0; errors=[]
        for item in items:
            failed=False
            for first,last in windows:
                from_dt=datetime.combine(first,clock_time(9,15),tzinfo=ist)
                to_clock=end_clock if last==end_date else clock_time(15,30)
                to_dt=datetime.combine(last,to_clock,tzinfo=ist)
                last_error=None
                attempt=0
                self.state.update(history_current_symbol=item.get("symbol","unknown"),
                    history_current_from=first.isoformat(),history_current_to=last.isoformat(),
                    history_retry_count=0,history_last_error=None,history_retry_seconds=0)
                while True:
                    # Access-rate denials receive an adaptive cooldown and retry
                    # the exact same date window. Upserts make safe retries idempotent.
                    wait=min(60*(2**min(attempt-1,4)),900) if attempt else 0
                    if wait:
                        self.state.update(history_state="rate_limited",history_retry_seconds=wait)
                        time.sleep(wait)
                    try:
                        params={"exchange":item["exchange"],"symboltoken":str(item["token"]),
                            "interval":"ONE_MINUTE","fromdate":from_dt.strftime("%Y-%m-%d %H:%M"),
                            "todate":to_dt.strftime("%Y-%m-%d %H:%M")}
                        response=self._get_historical_candles(smart,params)
                        if not isinstance(response,dict) or not response.get("status"):
                            message=(response or {}).get("message","historical API returned no success status") if isinstance(response,dict) else "invalid historical API response"
                            code=(response or {}).get("errorcode","") if isinstance(response,dict) else ""
                            detail=f"{code} {message}".strip()
                            if "AG8004" in detail.upper() or "INVALID API KEY" in detail.upper():
                                safe="Angel One rejected Historical Data with AG8004 Invalid API Key. Live login/socket can still work; check Historical Data endpoint access with Angel One support."
                                self.state.update(history_state="error",history_blocked_reason=safe,
                                    history_error_code="AG8004",history_error_class="angel_one_data_endpoint_key_rejection",
                                    history_next_action="Check SmartAPI Historical Data endpoint access with Angel One support.",
                                    history_errors=[{"symbol":item.get("symbol","unknown"),"error":safe}])
                                return
                            raise RuntimeError(detail)
                        for row in response.get("data") or []:
                            if not isinstance(row,(list,tuple)) or len(row)<5: continue
                            stamp=datetime.fromisoformat(str(row[0]).replace("Z","+00:00"))
                            if stamp.tzinfo is None: stamp=stamp.replace(tzinfo=ist)
                            stamp=stamp.astimezone(ist)
                            if stamp<from_dt or stamp>to_dt: continue
                            candle={"time":int(stamp.timestamp()),"open":float(row[1]),"high":float(row[2]),
                                "low":float(row[3]),"close":float(row[4]),
                                "volume":int(float(row[5])) if len(row)>5 and row[5] not in (None,"") else None,
                                "source":"historical"}
                            if candle["high"]<max(candle["open"],candle["close"],candle["low"]) or candle["low"]>min(candle["open"],candle["close"]): continue
                            self.on_candle(str(item["token"]),candle); total+=1
                        last_error=None; done_requests+=1
                        self.state.update(history_state="backfilling",history_retry_count=attempt,
                            history_last_error=None,history_retry_seconds=0)
                        break
                    except Exception as exc:
                        last_error=f"{type(exc).__name__}: {str(exc)[:220]}"
                        lowered=last_error.lower()
                        if "exceeding access rate" in lowered or "access rate" in lowered or "too many requests" in lowered:
                            attempt+=1
                            if attempt>=3:
                                last_error=f"Angel One historical endpoint rate-limited this request after {attempt} attempts: {last_error}"
                                errors.append({"symbol":item.get("symbol","unknown"),"token":str(item.get("token","")),
                                    "from":first.isoformat(),"to":last.isoformat(),"error":last_error})
                                self.state.update(history_state="blocked",history_current_symbol=item.get("symbol","unknown"),
                                    history_current_from=first.isoformat(),history_current_to=last.isoformat(),
                                    history_retry_count=attempt,history_last_error=last_error,history_retry_seconds=0,
                                    history_symbols=done_symbols,history_candles=total,
                                    history_requests_completed=done_requests,history_errors=errors,
                                    history_blocked_reason="Angel One Historical Data REST endpoint is rejecting requests for access rate. Live WebSocket may remain healthy.")
                                return
                            self.state.update(history_state="rate_limited",history_retry_count=attempt,
                                history_last_error=last_error,history_retry_seconds=min(60*(2**(attempt-1)),900))
                            continue
                        if attempt>=2: break
                        attempt+=1
                if last_error:
                    failed=True
                    errors.append({"symbol":item.get("symbol","unknown"),"token":str(item.get("token","")),
                        "from":first.isoformat(),"to":last.isoformat(),"error":last_error})
                self.state.update(history_symbols=done_symbols,history_candles=total,
                    history_requests_completed=done_requests,history_errors=errors)
                # Leave room for concurrent live REST traffic and stay comfortably
                # below SmartAPI's published request-rate ceilings.
                time.sleep(1.2)
            if not failed: done_symbols+=1
            self.state.update(history_symbols=done_symbols,history_candles=total,
                history_requests_completed=done_requests,history_errors=errors)
        self.state.update(history_state="ready" if not errors else ("partial" if done_symbols else "error"),
            history_completed_at=datetime.now(ist).isoformat(),history_symbols=done_symbols,
            history_candles=total,history_requests_completed=done_requests,history_errors=errors)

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
