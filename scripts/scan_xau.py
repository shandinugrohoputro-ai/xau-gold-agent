import json, os
from pathlib import Path
from dotenv import load_dotenv
from src.mt5_feed import connect,rates
from src.strategy import analyze
from src.risk import idr_to_account_currency,size_from_symbol_info

ROOT=Path(__file__).resolve().parents[1]
def main():
    load_dotenv(ROOT/".env")
    cfg=json.loads((ROOT/"config/settings.json").read_text())
    symbol=os.getenv("MT5_SYMBOL","XAUUSD"); fx=float(os.getenv("USD_IDR",cfg["usd_idr"]))
    mt5=connect()
    try:
        info=mt5.symbol_info(symbol); acct=mt5.account_info()
        if info is None or acct is None: raise RuntimeError("Info simbol/akun MT5 tidak terbaca.")
        sig=analyze(rates(mt5,symbol,"M5"),rates(mt5,symbol,"M15"),rates(mt5,symbol,"H1"),cfg)
        equity=idr_to_account_currency(cfg["starting_capital_idr"],fx,acct.currency)
        risk=None
        if sig["status"]=="BUY_SETUP":
            risk=size_from_symbol_info(equity,cfg["risk_per_trade_pct"],sig["entry"],sig["stop_loss"],
              info.trade_tick_size,info.trade_tick_value,info.volume_min,info.volume_max,info.volume_step)
            if not risk["ok"]: sig["status"]="SKIP_RISK"
        out={"symbol":symbol,"signal":sig,"risk":risk,"planning_capital_idr":cfg["starting_capital_idr"],
          "planning_equity_account_currency":round(equity,2),"account_currency":acct.currency,
          "broker_specs":{"digits":info.digits,"contract_size":info.trade_contract_size,
          "tick_size":info.trade_tick_size,"tick_value":info.trade_tick_value,
          "volume_min":info.volume_min,"volume_step":info.volume_step},
          "execution_mode":"SIGNAL_ONLY_NO_ORDERS"}
        (ROOT/"data").mkdir(exist_ok=True)
        (ROOT/"data/latest_signal.json").write_text(json.dumps(out,indent=2,default=str))
        print(json.dumps(out,indent=2,default=str))
    finally: mt5.shutdown()
if __name__=="__main__": main()
