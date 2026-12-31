"""Durable PostgreSQL storage for market candles (Neon-compatible DATABASE_URL)."""
import os
import threading

class CandleRepository:
    def __init__(self):
        self.url=os.getenv("DATABASE_URL","").strip()
        self.ready=False; self.error=None; self.lock=threading.Lock(); self.pending=[]; self._flusher=None; self._stop=threading.Event()

    def _connect(self):
        import psycopg
        url=self.url
        if "sslmode=" not in url: url+=("&" if "?" in url else "?")+"sslmode=require"
        return psycopg.connect(url,connect_timeout=8)

    def initialize(self):
        if not self.url:
            self.error="DATABASE_URL is not configured"; return False
        try:
            with self._connect() as conn:
                conn.execute("""CREATE TABLE IF NOT EXISTS wickdesk_candles (
                    token TEXT NOT NULL, ts BIGINT NOT NULL, open DOUBLE PRECISION NOT NULL,
                    high DOUBLE PRECISION NOT NULL, low DOUBLE PRECISION NOT NULL,
                    close DOUBLE PRECISION NOT NULL, volume BIGINT NULL, day_volume BIGINT NULL,
                    source TEXT NOT NULL DEFAULT 'historical', updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    PRIMARY KEY(token,ts))""")
                conn.execute("CREATE INDEX IF NOT EXISTS wickdesk_candles_ts_idx ON wickdesk_candles(ts)")
            self.ready=True; self.error=None
            if self._flusher is None or not self._flusher.is_alive():
                self._stop.clear()
                self._flusher=threading.Thread(target=self._flush_loop,daemon=True,name="wickdesk-candle-writer")
                self._flusher.start()
            return True
        except Exception as exc:
            self.ready=False; self.error=f"{type(exc).__name__}: {str(exc)[:180]}"; return False

    def _flush_loop(self):
        while not self._stop.wait(5):
            self.flush()

    def enqueue(self,token,candle):
        if not self.ready: return
        row=(str(token),int(candle["time"]),float(candle["open"]),float(candle["high"]),
            float(candle["low"]),float(candle["close"]),
            int(candle["volume"]) if candle.get("volume") is not None else None,
            int(candle["day_volume"]) if candle.get("day_volume") is not None else None,
            "live" if candle.get("source")=="live" else "historical")
        with self.lock:
            self.pending.append(row); flush_now=len(self.pending)>=500
        if flush_now: self.flush()

    def flush(self):
        if not self.ready: return False
        with self.lock:
            if not self.pending: return True
            batch=self.pending[:]; self.pending.clear()
        try:
            with self._connect() as conn:
                # psycopg 3 exposes executemany() on Cursor, not Connection.
                with conn.cursor() as cur:
                    cur.executemany("""INSERT INTO wickdesk_candles
                        (token,ts,open,high,low,close,volume,day_volume,source) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT(token,ts) DO UPDATE SET
                        open=CASE WHEN EXCLUDED.source='historical' THEN EXCLUDED.open ELSE wickdesk_candles.open END,
                        high=GREATEST(wickdesk_candles.high,EXCLUDED.high),
                        low=LEAST(wickdesk_candles.low,EXCLUDED.low),
                        close=CASE WHEN EXCLUDED.source='live' OR wickdesk_candles.source<>'live' THEN EXCLUDED.close ELSE wickdesk_candles.close END,
                        volume=COALESCE(EXCLUDED.volume,wickdesk_candles.volume),
                        day_volume=COALESCE(EXCLUDED.day_volume,wickdesk_candles.day_volume),
                        source=CASE WHEN EXCLUDED.source='live' THEN 'live' ELSE wickdesk_candles.source END,
                        updated_at=NOW()""",batch)
            self.error=None
            return True
        except Exception as exc:
            with self.lock: self.pending=batch+self.pending
            self.error=f"{type(exc).__name__}: {str(exc)[:180]}"; return False

    def read(self,token,start=None,end=None,limit=100000):
        if not self.ready: return None
        self.flush()
        clauses=["token=%s"]; args=[str(token)]
        if start is not None: clauses.append("ts >= %s"); args.append(int(start))
        if end is not None: clauses.append("ts <= %s"); args.append(int(end))
        args.append(int(limit))
        try:
            with self._connect() as conn:
                rows=conn.execute("SELECT ts,open,high,low,close,volume,day_volume,source FROM wickdesk_candles WHERE "+
                    " AND ".join(clauses)+" ORDER BY ts ASC LIMIT %s",args).fetchall()
            return [{"time":x[0],"open":x[1],"high":x[2],"low":x[3],"close":x[4],
                "volume":x[5],"day_volume":x[6],"source":x[7]} for x in rows]
        except Exception as exc:
            self.error=f"{type(exc).__name__}: {str(exc)[:180]}"; return None

    def status(self):
        with self.lock: pending=len(self.pending)
        return {"ready":self.ready,"provider":"postgresql" if self.ready else "memory_only",
            "pending_rows":pending,"error":self.error}
