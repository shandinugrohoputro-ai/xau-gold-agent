import pandas as pd

TIMEFRAMES={"M5":"TIMEFRAME_M5","M15":"TIMEFRAME_M15","H1":"TIMEFRAME_H1"}

def connect():
    try: import MetaTrader5 as mt5
    except ImportError as e: raise RuntimeError("Install package MetaTrader5 pada Windows.") from e
    if not mt5.initialize(): raise RuntimeError(f"MT5 initialize gagal: {mt5.last_error()}")
    return mt5

def rates(mt5,symbol,tf,count=300):
    if not mt5.symbol_select(symbol,True): raise RuntimeError(f"Symbol {symbol} tidak tersedia di Market Watch.")
    rows=mt5.copy_rates_from_pos(symbol,getattr(mt5,TIMEFRAMES[tf]),0,count)
    if rows is None or len(rows)<100: raise RuntimeError(f"Candle {tf} tidak cukup: {mt5.last_error()}")
    df=pd.DataFrame(rows); df["time"]=pd.to_datetime(df.time,unit="s",utc=True)
    return df.rename(columns={"tick_volume":"volume"})
