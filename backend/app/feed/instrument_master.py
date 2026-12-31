"""Resolve Angel One tokens from the public daily scrip master; no manual tokens required."""
import csv, io, requests
from datetime import date, datetime

MASTER_URL = "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json"
NIFTY50_CSV = "https://www.niftyindices.com/IndexConstituent/ind_nifty50list.csv"
FALLBACK = {"ADANIENT","ADANIPORTS","APOLLOHOSP","ASIANPAINT","AXISBANK","BAJAJ-AUTO","BAJFINANCE","BAJAJFINSV","BEL","BHARTIARTL","CIPLA","COALINDIA","DRREDDY","EICHERMOT","GRASIM","HCLTECH","HDFCBANK","HDFCLIFE","HEROMOTOCO","HINDALCO","HINDUNILVR","ICICIBANK","INDUSINDBK","INFY","ITC","JIOFIN","JSWSTEEL","KOTAKBANK","LT","M&M","MARUTI","NESTLEIND","NTPC","ONGC","POWERGRID","RELIANCE","SBILIFE","SBIN","SHRIRAMFIN","SUNPHARMA","TATACONSUM","TATASTEEL","TCS","TECHM","TITAN","TRENT","ULTRACEMCO","WIPRO","BAJAJHLDNG"}

def get(url):
    r=requests.get(url,timeout=40,headers={"User-Agent":"Mozilla/5.0 WickDesk/1.0"})
    r.raise_for_status()
    return r

def constituents():
    try:
        rows=csv.DictReader(io.StringIO(get(NIFTY50_CSV).text))
        symbols={str(row.get("Symbol","")).strip().upper() for row in rows}
        symbols.discard("")
        if len(symbols)>=45:
            return symbols,"NIFTY Indices official constituent CSV"
    except Exception:
        pass
    return set(FALLBACK),"built-in fallback universe; confirm current index composition"

def resolve_instruments():
    rows=get(MASTER_URL).json()
    if not isinstance(rows,list) or len(rows)<1000:
        raise RuntimeError("Angel One scrip master is incomplete or has an unexpected format")
    universe,source=constituents()
    cash={}
    futures=[]
    nifty=sensex=None
    for row in rows:
        seg=str(row.get("exch_seg","")).upper()
        sym=str(row.get("symbol","")).strip()
        name=str(row.get("name","")).strip().upper()
        token=str(row.get("token","")).strip()
        itype=str(row.get("instrumenttype","")).upper()
        if not sym or not token: continue
        if seg=="NSE":
            upper=sym.upper()
            if upper.endswith("-EQ"):
                cash[upper[:-3]]={"token":token,"symbol":sym,"exchangeType":1,"exchange":"NSE"}
            if "NIFTY 50" in name or upper in {"NIFTY 50","NIFTY50"}:
                nifty={"token":token,"symbol":sym,"exchangeType":1,"exchange":"NSE"}
        elif seg=="BSE" and ("SENSEX" in name or sym.upper() in {"SENSEX","SENSEX-INDEX"}):
            sensex={"token":token,"symbol":sym,"exchangeType":3,"exchange":"BSE"}
        elif seg=="NFO" and itype in {"FUTIDX","FUT"} and sym.upper().startswith("NIFTY") and sym.upper().endswith("FUT"):
            raw=str(row.get("expiry","")).strip()
            try: exp=datetime.strptime(raw,"%d%b%Y").date()
            except ValueError:
                try: exp=date.fromisoformat(raw[:10])
                except ValueError: continue
            if exp>=date.today():
                futures.append((exp,{"token":token,"symbol":sym,"exchangeType":2,"exchange":"NFO","expiry":exp.isoformat()}))
    if not nifty:
        for row in rows:
            if str(row.get("exch_seg","")).upper()=="NSE" and str(row.get("symbol","")).strip().upper()=="NIFTY 50":
                nifty={"token":str(row["token"]),"symbol":str(row["symbol"]),"exchangeType":1,"exchange":"NSE"}
                break
    if not nifty: raise RuntimeError("NIFTY 50 index token not found in the latest scrip master")
    if not sensex: raise RuntimeError("SENSEX token not found in the latest scrip master")
    if not futures: raise RuntimeError("No unexpired NIFTY index future found in the latest scrip master")
    future=sorted(futures,key=lambda x:x[0])[0][1]
    stocks={s:cash[s] for s in sorted(universe) if s in cash}
    missing=sorted(universe-set(stocks))
    if len(stocks)<45:
        raise RuntimeError(f"Only {len(stocks)} of 50 NIFTY stocks resolved; refusing incomplete breadth")
    groups={}
    for item in [nifty,*stocks.values(),future,sensex]:
        groups.setdefault(item["exchangeType"],[]).append(item["token"])
    token_list=[{"exchangeType":k,"tokens":sorted(set(v))} for k,v in sorted(groups.items())]
    return {"nifty":nifty,"futures":future,"sensex":sensex,"stocks":stocks,"token_list":token_list,"stock_count":len(stocks),"missing_stocks":missing,"universe_source":source,"resolved_at":datetime.utcnow().isoformat()+"Z"}
