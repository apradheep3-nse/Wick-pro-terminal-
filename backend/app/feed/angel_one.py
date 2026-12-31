"""Angel One SmartAPI WebSocket adapter with automatic scrip-master discovery."""
import os, threading, time
from app.feed.instrument_master import resolve_instruments

class AngelOneFeed:
    def __init__(self,on_tick):
        self.on_tick=on_tick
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

    def _run(self):
        try:
            import pyotp
            from SmartApi import SmartConnect
            from SmartApi.smartWebSocketV2 import SmartWebSocketV2
            self.state["instrument_master"]="downloading"
            self.instruments=resolve_instruments()
            self.state.update(instrument_master="loaded",subscriptions=sum(len(x["tokens"]) for x in self.instruments["token_list"]),stock_count=self.instruments["stock_count"],universe_source=self.instruments["universe_source"],missing_stocks=self.instruments["missing_stocks"],resolved_at=self.instruments["resolved_at"],instruments={"nifty":self.instruments["nifty"],"futures":self.instruments["futures"],"sensex":self.instruments["sensex"]})
            api_key,client=os.environ["ANGEL_API_KEY"],os.environ["ANGEL_CLIENT_CODE"]
            smart=SmartConnect(api_key=api_key)
            self.state["auth_state"]="authenticating"
            session=smart.generateSession(client,os.environ["ANGEL_PIN"],pyotp.TOTP(os.environ["ANGEL_TOTP_SECRET"]).now())
            if not session or not session.get("status"):
                self.state["auth_state"]="failed"
                raise RuntimeError("Angel One authentication failed. Saved credentials were kept; use Reconnect to retry.")
            self.state["auth_state"]="authenticated"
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
