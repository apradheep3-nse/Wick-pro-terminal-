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

def _credential_cipher():
    from cryptography.fernet import Fernet
    password = os.getenv("WICKDESK_SETTINGS_PASSWORD", "")
    if len(password) < 12:
        raise RuntimeError("WICKDESK_SETTINGS_PASSWORD is not configured.")
    # Stable key derivation: the same server settings password decrypts credentials
    # after redeploys; the derived key is never stored in the database.
    salt = b"wickdesk-angel-one-credentials-v1"
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000, dklen=32)
    return Fernet(base64.urlsafe_b64encode(key))

def _db_connect():
    url = os.getenv("DATABASE_URL", "")
    if not url:
        raise RuntimeError("DATABASE_URL is not configured; refusing volatile credential storage.")
    import psycopg
    return psycopg.connect(url, connect_timeout=10)

def _init_credential_store():
    with _db_connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS public.wickdesk_private_settings (
                setting_id SMALLINT PRIMARY KEY CHECK (setting_id = 1),
                encrypted_payload TEXT NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)

def _credential_store_status():
    try:
        with _db_connect() as conn:
            row = conn.execute(
                "SELECT updated_at FROM public.wickdesk_private_settings WHERE setting_id=1"
            ).fetchone()
        return {"database_reachable": True, "credentials_saved": bool(row),
                "credentials_updated_at": row[0].isoformat() if row else None}
    except Exception as exc:
        return {"database_reachable": False, "credentials_saved": False,
                "credentials_updated_at": None, "database_error": type(exc).__name__}

def _load_saved_credentials():
    with _db_connect() as conn:
        row = conn.execute(
            "SELECT encrypted_payload FROM public.wickdesk_private_settings WHERE setting_id=1"
        ).fetchone()
    if not row:
        return False
    payload = json.loads(_credential_cipher().decrypt(row[0].encode()).decode())
    for key, value in payload.items():
        os.environ[key] = value
    return True

def _save_credentials(payload):
    encrypted = _credential_cipher().encrypt(json.dumps(payload).encode()).decode()
    with _db_connect() as conn:
        conn.execute("""
            INSERT INTO public.wickdesk_private_settings(setting_id, encrypted_payload, updated_at)
            VALUES (1, %s, NOW())
            ON CONFLICT(setting_id) DO UPDATE
            SET encrypted_payload=EXCLUDED.encrypted_payload, updated_at=NOW()
        """, (encrypted,))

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
    settings_password: str = Field(min_length=12, max_length=256)
    api_key: str | None = Field(default=None, max_length=256)
    client_code: str | None = Field(default=None, max_length=128)
    pin: str | None = Field(default=None, max_length=128)
    totp_secret: str | None = Field(default=None, max_length=256)



def _upsert_candle(token: str, candle: dict):
    """Merge historical and streaming bars by minute; retain chronological order."""
    with candle_lock:
        existing=list(candle_store.get(token,[]))
        by_time={int(row["time"]):dict(row) for row in existing}
        stamp=int(candle["time"])
        old=by_time.get(stamp)
        if old:
            is_live=candle.get("source")=="live"
            if is_live:
                merged={"time":stamp,"open":old["open"],"high":max(old["high"],candle["high"]),
                        "low":min(old["low"],candle["low"]),"close":candle["close"],"source":"live"}
            else:
                # Historical OHLC is authoritative for the minute open; preserve
                # the latest streaming close if live data arrived first.
                merged={"time":stamp,"open":candle["open"],"high":max(old["high"],candle["high"]),
                        "low":min(old["low"],candle["low"]),
                        "close":old["close"] if old.get("source")=="live" else candle["close"],
                        "source":old.get("source","historical")}
            candle=merged
        else:
            incoming_source=candle.get("source")
            candle={k:candle[k] for k in ("time","open","high","low","close")}
            candle["source"]="live" if incoming_source=="live" else "historical"
        by_time[stamp]=candle
        candle_store[token]=deque([by_time[k] for k in sorted(by_time)][-1500:],maxlen=1500)

def ingest_historical_candle(token: str, candle: dict):
    _upsert_candle(token,candle)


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
            if previous:
                bar={"time":minute,"open":previous["open"],"high":max(previous["high"],price),"low":min(previous["low"],price),"close":price,"source":"live"}
            else:
                bar={"time":minute,"open":price,"high":price,"low":price,"close":price,"source":"live"}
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
    feed = AngelOneFeed(ingest_tick,ingest_historical_candle)
    try:
        _init_credential_store()
        restored = _load_saved_credentials()
        if restored:
            feed.start()
    except Exception as exc:
        feed.state["last_error"] = f"Credential store unavailable: {type(exc).__name__}"
        feed.state["credential_store"] = "unavailable"

@app.get("/api/v1/settings/status")
def settings_status():
    keys = ["ANGEL_API_KEY", "ANGEL_CLIENT_CODE", "ANGEL_PIN", "ANGEL_TOTP_SECRET"]
    configured = all(bool(os.getenv(key)) for key in keys)
    store = _credential_store_status()
    state = dict(feed.state) if feed else {}
    return {"provider": "angel_one", "configured": configured,
            "credential_store": "reachable" if store["database_reachable"] else "unavailable",
            **store, "auth_state": state.get("auth_state", "not_started"),
            "feed_state": "socket_open" if state.get("socket_open") else "offline",
            "data_fresh": bool(state.get("last_message_at") and time.time()-state.get("last_message_at")<=15),
            "last_error": state.get("last_error"),
            "instrument_master": state.get("instrument_master", "not loaded")}

@app.post("/api/v1/settings/angel-one/reconnect")
def reconnect_saved_angel_one():
    global feed
    try:
        _init_credential_store()
        restored = _load_saved_credentials()
        if not restored:
            raise HTTPException(status_code=404, detail="No saved Angel One credentials found. Enter them once in Connection Settings.")
        feed = AngelOneFeed(ingest_tick,ingest_historical_candle)
        feed.start()
        return {"saved": True, "started": True,
                "message": "Using the existing encrypted credentials. No API key or TOTP re-entry required."}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not restore saved credentials: {type(exc).__name__}. Your saved record has not been deleted.")

@app.post("/api/v1/settings/angel-one")
def save_angel_one_settings(request: AngelOneSettingsRequest):
    import hmac
    expected = os.getenv("WICKDESK_SETTINGS_PASSWORD", "")
    if len(expected) < 12 or not hmac.compare_digest(request.settings_password, expected):
        raise HTTPException(status_code=401, detail="Settings password is incorrect or not configured on the server.")
    global feed
    # Persist encrypted credentials before starting the feed. Never silently fall back
    # to process memory: Render Free restarts and redeploys discard in-memory state.
    # Allow a targeted credential correction (for example, API key only)
    # without making the user re-enter PIN/TOTP or changing the Neon store.
    payload = {}
    submitted = {
        "ANGEL_API_KEY": request.api_key,
        "ANGEL_CLIENT_CODE": request.client_code,
        "ANGEL_PIN": request.pin,
        "ANGEL_TOTP_SECRET": request.totp_secret,
    }
    for key, value in submitted.items():
        if value and value.strip():
            payload[key] = value.strip()
        elif os.getenv(key):
            payload[key] = os.environ[key]
    if set(payload) != set(submitted):
        raise HTTPException(status_code=422, detail="Enter the missing Angel One credentials. For an existing setup, you can update only the API key and leave the other credential fields blank.")
    api_key_value = payload["ANGEL_API_KEY"].lower()
    if "credentials are encrypted in neon" in api_key_value or "after the first save" in api_key_value:
        raise HTTPException(status_code=422, detail="The API Key field contains the Neon help message, not an Angel One SmartAPI key. Enter the API key from your existing SmartAPI app.")
    try:
        _save_credentials(payload)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Secure credential storage unavailable: {type(exc).__name__}. Configure DATABASE_URL and verify the database connection.")
    for key, value in payload.items():
        os.environ[key] = value
    feed = AngelOneFeed(ingest_tick,ingest_historical_candle)
    feed.start()
    return {"saved": True, "persistent": True,
            "message": "Saved securely to Neon. Angel One login is starting; check connection status below."}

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
def market_candles(token: str):
    with candle_lock:
        rows=list(candle_store.get(token,[]))
    return {"token":token,"candles":rows,"count":len(rows),"source":"historical_plus_live" if rows else "no_data"}

@app.get("/api/v1/market/history-status")
def market_history_status():
    state=dict(feed.state) if feed else {}
    return {"state":state.get("history_state","not_started"),
            "symbols_completed":state.get("history_symbols",0),
            "symbols_expected":state.get("history_expected_symbols",0),
            "candles_loaded":state.get("history_candles",0),
            "started_at":state.get("history_started_at"),
            "errors":state.get("history_errors",[]),
            "completed_at":state.get("history_completed_at")}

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
