from collections import deque
from datetime import datetime, timezone
from pathlib import Path
import asyncio, os, time, threading
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import base64, hashlib, json
from app.engines.strategy import Candle, aggregate_candles, build_zone, direction_state
from app.engines.breadth import breadth_snapshot
from app.feed.angel_one import AngelOneFeed
from app.storage import CandleRepository

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
if not FRONTEND.exists():
    FRONTEND = ROOT.parent / "frontend"
app = FastAPI(title="Wick Desk Quant Terminal", version="1.0.0")
app.mount("/static", StaticFiles(directory=FRONTEND), name="static")
clients, ticks, latest = set(), deque(maxlen=5000), {}
candle_store = {}
feed, event_loop = None, None
candle_lock = threading.RLock()
repository = CandleRepository()
_live_persisted_at = {}

class CandleInput(BaseModel):
    timestamp: str
    open: float
    high: float
    low: float
    close: float

class ZoneRequest(BaseModel):
    candles: list[CandleInput]
    threshold: float = Field(default=91.6, gt=0)

class TimeframeZoneRequest(ZoneRequest):
    timeframe_minutes: int = Field(default=1, ge=1, le=60)

class BreadthRequest(BaseModel):
    stocks: list[dict]

class AngelOneSettingsRequest(BaseModel):
    api_key: str = Field(min_length=1, max_length=256)
    client_code: str = Field(min_length=1, max_length=128)
    pin: str = Field(min_length=1, max_length=128)
    totp_secret: str = Field(min_length=1, max_length=256)


def _upsert_candle(token: str, candle: dict):
    """Merge candles by minute, preserve OHLCV, and queue durable persistence."""
    with candle_lock:
        existing=list(candle_store.get(token,[]))
        by_time={int(row["time"]):dict(row) for row in existing}
        stamp=int(candle["time"]); old=by_time.get(stamp)
        if old:
            live=candle.get("source")=="live"
            candle={"time":stamp,"open":old["open"] if live else candle["open"],
                "high":max(old["high"],candle["high"]),"low":min(old["low"],candle["low"]),
                "close":candle["close"] if live or old.get("source")!="live" else old["close"],
                "volume":candle.get("volume") if candle.get("volume") is not None else old.get("volume"),
                "day_volume":candle.get("day_volume") if candle.get("day_volume") is not None else old.get("day_volume"),
                "source":"live" if live or old.get("source")=="live" else "historical"}
        else:
            incoming_source=candle.get("source")
            candle={k:candle.get(k) for k in ("time","open","high","low","close","volume","day_volume")}
            candle["source"]="live" if incoming_source=="live" else "historical"
        by_time[stamp]=candle
        candle_store[token]=deque([by_time[k] for k in sorted(by_time)][-1500:],maxlen=1500)
    if candle.get("source")!="live":
        repository.enqueue(token,candle)
    else:
        now=time.time()
        if now-_live_persisted_at.get(token,0)>=5:
            repository.enqueue(token,candle); _live_persisted_at[token]=now

def ingest_historical_candle(token: str, candle: dict):
    _upsert_candle(token,candle)

ingest_historical_candle.persistent = False


def ingest_tick(message: dict):
    ticks.append(message)
    token = str(message.get("token") or message.get("symbolToken") or "UNKNOWN")
    raw_price = message.get("last_traded_price", message.get("ltp"))
    if raw_price is not None:
        try:
            # SmartAPI V2 last_traded_price is expressed in paise.
            price = float(raw_price) / 100.0 if "last_traded_price" in message else float(raw_price)
            raw_time = message.get("exchange_timestamp") or message.get("exchangeTimestamp")
            stamp = int(float(raw_time) / 1000) if raw_time else int(time.time())
            minute = stamp - stamp % 60
            bucket = candle_store.get(token,deque())
            previous=next((bar for bar in reversed(bucket) if bar["time"]==minute),None)
            qty=message.get("last_traded_quantity",message.get("last_traded_qty"))
            day_volume=message.get("volume_trade_for_the_day",message.get("volumeTradedToday"))
            incremental=int(float(qty)) if qty not in (None,"") else None
            cumulative=int(float(day_volume)) if day_volume not in (None,"") else None
            if previous:
                prior=previous.get("volume")
                minute_volume=(prior+incremental) if incremental is not None and prior is not None else (incremental if incremental is not None else prior)
                bar={"time":minute,"open":previous["open"],"high":max(previous["high"],price),
                    "low":min(previous["low"],price),"close":price,"volume":minute_volume,
                    "day_volume":cumulative if cumulative is not None else previous.get("day_volume"),"source":"live"}
            else:
                bar={"time":minute,"open":price,"high":price,"low":price,"close":price,
                    "volume":incremental,"day_volume":cumulative,"source":"live"}
            _upsert_candle(token,bar)
            quote = {"token":token,"last":price,"time":stamp,"received_at":datetime.now(timezone.utc).isoformat()}
            latest[token] = quote
            if event_loop and event_loop.is_running():
                asyncio.run_coroutine_threadsafe(broadcast({"type":"tick","data":quote}),event_loop)
            return True
        except (TypeError,ValueError,OverflowError):
            return False
    return False

async def broadcast(payload):
    stale = []
    for client in list(clients):
        try: await client.send_json(payload)
        except Exception: stale.append(client)
    for client in stale: clients.discard(client)

@app.on_event("startup")
async def startup():
    global feed,event_loop
    event_loop = asyncio.get_running_loop()
    repository.initialize()
    ingest_historical_candle.persistent=repository.ready
    feed = AngelOneFeed(ingest_tick,ingest_historical_candle)


@app.get("/api/v1/settings/status")
def settings_status():
    keys = ["ANGEL_API_KEY", "ANGEL_CLIENT_CODE", "ANGEL_PIN", "ANGEL_TOTP_SECRET"]
    configured = all(bool(os.getenv(key)) for key in keys)
    state = dict(feed.state) if feed else {}
    return {"provider":"angel_one", "configured":configured,
            "credential_store":"memory_only", "credentials_saved":configured,
            "auth_state":state.get("auth_state","not_started"),
            "feed_state":"socket_open" if state.get("socket_open") else "offline",
            "data_fresh":bool(state.get("last_message_at") and time.time()-state.get("last_message_at")<=15),
            "last_error":state.get("last_error"),
            "instrument_master":state.get("instrument_master","not loaded")}


@app.post("/api/v1/settings/angel-one")
def save_angel_one_settings(request: AngelOneSettingsRequest):
    global feed
    payload = {
        "ANGEL_API_KEY": request.api_key.strip(),
        "ANGEL_CLIENT_CODE": request.client_code.strip(),
        "ANGEL_PIN": request.pin.strip(),
        "ANGEL_TOTP_SECRET": request.totp_secret.strip(),
    }
    if not all(payload.values()):
        raise HTTPException(status_code=422, detail="Enter all four Angel One credentials.")
    for key,value in payload.items():
        os.environ[key] = value
    repository.initialize()
    ingest_historical_candle.persistent=repository.ready
    feed = AngelOneFeed(ingest_tick,ingest_historical_candle)
    feed.start()
    return {"configured":True, "started":True, "credential_store":"memory_only",
            "message":"Angel One login and 09:15 history backfill are starting."}


@app.get("/")
def home():
    return FileResponse(FRONTEND / "index.html")

@app.get("/health")
def health():
    return {"status":"healthy","service":"wickdesk","version":"1.0.0"}

@app.get("/api/v1/config")
def public_config():
    instruments = feed.instruments if feed else None
    resolved = instruments or {}
    return {
        "nifty_token":(resolved.get("nifty") or {}).get("token"),
        "futures_token":(resolved.get("futures") or {}).get("token"),
        "sensex_token":(resolved.get("sensex") or {}).get("token"),
        "nifty_symbol":(resolved.get("nifty") or {}).get("symbol"),
        "futures_symbol":(resolved.get("futures") or {}).get("symbol"),
        "sensex_symbol":(resolved.get("sensex") or {}).get("symbol"),
        "stock_count":resolved.get("stock_count",0),
        "stock_tokens":{symbol:item["token"] for symbol,item in (resolved.get("stocks") or {}).items()},
        "universe_source":resolved.get("universe_source"),
        "timezone":"Asia/Kolkata"
    }

@app.get("/api/v1/feed/status")
def feed_status():
    state = dict(feed.state) if feed else {"socket_open":False,"connected":False,"configured":False}
    last_tick = state.get("last_message_at")
    fresh = bool(last_tick and time.time() - last_tick <= 15)
    # A quiet market is not a disconnected socket. Report transport and tick
    # freshness separately so the UI does not show a false disconnect.
    state["connected"] = bool(state.get("socket_open"))
    state["data_fresh"] = fresh
    state["stale"] = bool(last_tick and not fresh)
    state["waiting_for_first_tick"] = bool(state.get("socket_open") and not last_tick)
    return {"provider":"angel_one","state":state,"ticks_received":len(ticks),"symbols_with_latest_price":len(latest)}

@app.get("/api/v1/market/latest")
def market_latest():
    return {"quotes":list(latest.values()),"as_of":datetime.now(timezone.utc).isoformat()}

@app.get("/api/v1/market/candles")
def market_candles(token: str, from_time: int | None = None, to_time: int | None = None, limit: int = 100000):
    if from_time is not None or to_time is not None:
        rows=repository.read(token,from_time,to_time,min(max(int(limit),1),300000))
        if rows is None:
            raise HTTPException(status_code=503,detail="Durable six-month history is unavailable; configure a reachable PostgreSQL DATABASE_URL.")
        return {"token":token,"candles":rows,"count":len(rows),"source":"postgresql_history"}
    with candle_lock:
        rows=list(candle_store.get(token,[]))
    return {"token":token,"candles":rows,"count":len(rows),"source":"recent_memory_cache" if rows else "no_data"}

@app.get("/api/v1/market/history-status")
def market_history_status():
    state=dict(feed.state) if feed else {}
    return {"state":state.get("history_state","not_started"),
            "symbols_completed":state.get("history_symbols",0),
            "today_symbols":state.get("history_today_symbols",0),
            "total_symbols_completed":state.get("history_total_symbols_completed",0),
            "symbols_expected":state.get("history_expected_symbols",0),
            "candles_loaded":state.get("history_candles",0),
            "started_at":state.get("history_started_at"),
            "errors":state.get("history_errors",[]),
            "completed_at":state.get("history_completed_at"),"start_date":state.get("history_start_date"),"end_date":state.get("history_end_date"),"window_days":state.get("history_window_days"),"requests_completed":state.get("history_requests_completed",0),"requests_expected":state.get("history_requests_expected",0),"coverage_complete":state.get("history_coverage_complete",0),"coverage_incomplete":state.get("history_coverage_incomplete",0),"coverage_by_symbol":state.get("history_coverage",{}),"storage":repository.status(),"storage_warning":state.get("history_storage_warning")}

@app.post("/api/v1/calculate/zone")
def calculate_zone(request: ZoneRequest):
    try:
        zone = build_zone([Candle(**x.model_dump()) for x in request.candles],request.threshold)
        return zone.__dict__
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc))


@app.post("/api/v1/calculate/zone/timeframe")
def calculate_timeframe_zone(request: TimeframeZoneRequest):
    try:
        raw = [Candle(**x.model_dump()) for x in request.candles]
        derived = aggregate_candles(raw, request.timeframe_minutes)
        zone = build_zone(derived, request.threshold)
        result = zone.__dict__.copy()
        result.update({
            "timeframe_minutes": request.timeframe_minutes,
            "raw_candles_received": len(raw),
            "timeframe_candles_used": len(derived),
            "source": "raw_1m_aggregated",
            "execution_data": "raw_1m_preserved",
            "session_timezone": "Asia/Kolkata"
        })
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

@app.post("/api/v1/calculate/breadth")
def calculate_breadth(request: BreadthRequest):
    return breadth_snapshot(request.stocks)

@app.post("/api/v1/calculate/direction")
def calculate_direction(payload: dict):
    if "closes" not in payload or "zone_low" not in payload:
        raise HTTPException(status_code=422,detail="closes and zone_low are required")
    return direction_state(payload["closes"],float(payload["zone_low"]))

@app.websocket("/ws/market")
async def market_socket(socket: WebSocket):
    await socket.accept()
    clients.add(socket)
    await socket.send_json({"type":"status","data":feed.state if feed else {"connected":False}})
    try:
        while True: await socket.receive_text()
    except WebSocketDisconnect:
        clients.discard(socket)
