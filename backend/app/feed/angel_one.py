"""Angel One SmartAPI WebSocket adapter. Secrets are environment-only."""
import json, os, threading, time

class AngelOneFeed:
    def __init__(self, on_tick):
        self.on_tick = on_tick
        self.thread = None
        self.state = {"provider":"angel_one","configured":False,"connected":False,"subscriptions":0,"last_message_at":None,"last_error":None}

    def start(self):
        keys = ["ANGEL_API_KEY","ANGEL_CLIENT_CODE","ANGEL_PIN","ANGEL_TOTP_SECRET","ANGEL_SYMBOL_TOKENS"]
        missing = [k for k in keys if not os.getenv(k)]
        if missing:
            self.state["last_error"] = "Missing environment variables: " + ", ".join(missing)
            return
        self.state["configured"] = True
        self.thread = threading.Thread(target=self._run, daemon=True, name="angel-one-feed")
        self.thread.start()

    def _run(self):
        try:
            import pyotp
            from SmartApi import SmartConnect
            from SmartApi.smartWebSocketV2 import SmartWebSocketV2
            api_key, client = os.environ["ANGEL_API_KEY"], os.environ["ANGEL_CLIENT_CODE"]
            smart = SmartConnect(api_key=api_key)
            session = smart.generateSession(client, os.environ["ANGEL_PIN"], pyotp.TOTP(os.environ["ANGEL_TOTP_SECRET"]).now())
            if not session or not session.get("status"):
                raise RuntimeError("Angel One authentication failed; verify SmartAPI access and credentials.")
            ws = SmartWebSocketV2(session["data"]["jwtToken"], api_key, client, smart.getfeedToken())
            tokens = json.loads(os.environ["ANGEL_SYMBOL_TOKENS"])
            if not isinstance(tokens, list) or not tokens:
                raise ValueError("ANGEL_SYMBOL_TOKENS must be a JSON list of exchangeType/tokens objects.")
            self.state["subscriptions"] = sum(len(x.get("tokens", [])) for x in tokens)
            def opened(_):
                self.state.update(connected=True,last_error=None)
                ws.subscribe("wickdesk-live", 3, tokens)
            def received(_, message):
                self.state.update(connected=True,last_message_at=time.time())
                if isinstance(message, dict): self.on_tick(message)
            def failed(_, error):
                self.state.update(connected=False,last_error=str(error))
            def closed(_):
                self.state["connected"] = False
            ws.on_open, ws.on_data, ws.on_error, ws.on_close = opened, received, failed, closed
            ws.connect()
        except Exception as exc:
            self.state.update(connected=False,last_error=f"{type(exc).__name__}: {exc}")
