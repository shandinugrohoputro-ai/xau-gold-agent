import json, os
from pathlib import Path
from dotenv import load_dotenv
from src.mt5_feed import connect,rates,symbol_diagnostics
from src.strategy import analyze
from src.risk import idr_to_account_currency,size_from_symbol_info

ROOT=Path(__file__).resolve().parents[1]

def main():
    load_dotenv(ROOT/".env")
    cfg=json.loads((ROOT/"config/settings.json").read_text(encoding="utf-8"))
    symbol=os.getenv("MT5_SYMBOL","XAUUSD").strip()
    fx=float(os.getenv("USD_IDR",cfg["usd_idr"]))
    mt5=connect()
    try:
        acct=mt5.account_info()
        if acct is None: raise RuntimeError("Tidak bisa membaca akun MT5. Pastikan terminal sudah login.")
        # MT5 ACCOUNT_TRADE_MODE_DEMO is 0. Refuse real accounts in this demo-first build.
        if int(getattr(acct,"trade_mode",-1)) != 0:
            raise RuntimeError("MODE DITOLAK: terminal MT5 bukan akun DEMO. V1 hanya mengizinkan akun demo.")
        info=mt5.symbol_info(symbol)
        specs=symbol_diagnostics(info)
        if specs["tick_size"]<=0 or specs["tick_value_loss"]<=0 or specs["volume_step"]<=0:
            raise RuntimeError("Spesifikasi tick/volume Exness tidak valid; scan dihentikan demi keamanan.")
        m5=rates(mt5,symbol,"M5")
        m15=rates(mt5,symbol,"M15")
        h1=rates(mt5,symbol,"H1")
        sig=analyze(m5,m15,h1,cfg)
        planning_equity=idr_to_account_currency(cfg["starting_capital_idr"],fx,acct.currency)
        risk=None
        if sig.get("status")=="BUY_SETUP":
            risk=size_from_symbol_info(planning_equity,cfg["risk_per_trade_pct"],sig["entry"],sig["stop_loss"],
              specs["tick_size"],specs["tick_value_loss"],specs["volume_min"],specs["volume_max"],specs["volume_step"])
            if not risk["ok"]: sig["status"]="SKIP_RISK"
        out={
          "project":cfg["project_name"],"broker":"Exness","platform":"MetaTrader 5",
          "symbol":symbol,"signal":sig,"risk":risk,
          "planning_capital_idr":cfg["starting_capital_idr"],
          "planning_equity_account_currency":round(planning_equity,4),
          "account_currency":acct.currency,
          "demo_account":True,
          "broker_specs":specs,
          "execution_mode":"SIGNAL_ONLY_NO_ORDERS",
          "note":"Modal kalkulasi adalah modal rencana Rp1 juta, bukan saldo akun demo MT5."
        }
        (ROOT/"data").mkdir(exist_ok=True)
        (ROOT/"data/latest_signal.json").write_text(json.dumps(out,indent=2,default=str),encoding="utf-8")
        print(json.dumps(out,indent=2,default=str))
    finally:
        mt5.shutdown()

if __name__=="__main__":
    main()
