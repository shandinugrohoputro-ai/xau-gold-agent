import pandas as pd

TIMEFRAMES={"M5":"TIMEFRAME_M5","M15":"TIMEFRAME_M15","H1":"TIMEFRAME_H1"}

def connect():
    try:
        import MetaTrader5 as mt5
    except ImportError as e:
        raise RuntimeError("Package MetaTrader5 hanya berjalan di Windows. Install MT5 desktop dan package MetaTrader5.") from e
    if not mt5.initialize():
        raise RuntimeError(f"MT5 initialize gagal: {mt5.last_error()}")
    return mt5

def rates(mt5,symbol,tf,count=400):
    if tf not in TIMEFRAMES:
        raise ValueError(f"Timeframe tidak didukung: {tf}")
    if not mt5.symbol_select(symbol,True):
        raise RuntimeError(f"Symbol {symbol} tidak tersedia/aktif di Market Watch: {mt5.last_error()}")
    rows=mt5.copy_rates_from_pos(symbol,getattr(mt5,TIMEFRAMES[tf]),0,count)
    if rows is None or len(rows)<100:
        raise RuntimeError(f"Candle {tf} tidak cukup: {mt5.last_error()}")
    df=pd.DataFrame(rows)
    required={"time","open","high","low","close"}
    if not required.issubset(df.columns):
        raise RuntimeError(f"Data MT5 {tf} tidak memiliki kolom OHLC lengkap.")
    df["time"]=pd.to_datetime(df["time"],unit="s",utc=True)
    if "tick_volume" in df.columns:
        df=df.rename(columns={"tick_volume":"volume"})
    return df.sort_values("time").drop_duplicates("time").reset_index(drop=True)

def symbol_diagnostics(info):
    if info is None:
        raise RuntimeError("Symbol info kosong. Periksa nama XAUUSD pada Market Watch Exness.")
    return {
      "name":getattr(info,"name",None),
      "description":getattr(info,"description",None),
      "digits":int(info.digits),
      "contract_size":float(info.trade_contract_size),
      "tick_size":float(info.trade_tick_size),
      "tick_value":float(info.trade_tick_value),
      "tick_value_profit":float(getattr(info,"trade_tick_value_profit",info.trade_tick_value)),
      "tick_value_loss":float(getattr(info,"trade_tick_value_loss",info.trade_tick_value)),
      "volume_min":float(info.volume_min),
      "volume_max":float(info.volume_max),
      "volume_step":float(info.volume_step),
      "spread_points":int(getattr(info,"spread",0)),
      "trade_mode":int(getattr(info,"trade_mode",0))
    }
