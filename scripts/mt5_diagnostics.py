import os
from dotenv import load_dotenv
from src.mt5_feed import connect,symbol_diagnostics

def main():
    load_dotenv()
    mt5=connect()
    try:
        account=mt5.account_info()
        if account is None:
            raise RuntimeError(f"MT5 account not available: {mt5.last_error()}")
        mode={0:"DEMO",1:"CONTEST",2:"REAL"}.get(int(account.trade_mode),"UNKNOWN")
        print("ACCOUNT")
        print({"server":account.server,"currency":account.currency,"trade_mode":mode,
               "balance":float(account.balance),"equity":float(account.equity)})
        if mode!="DEMO":
            raise RuntimeError("Safety stop: use an Exness DEMO account for this project.")
        configured=os.getenv("MT5_SYMBOL","XAUUSD").strip()
        info=mt5.symbol_info(configured)
        if info is None:
            print(f"Configured symbol '{configured}' not found. Searching visible XAU/GOLD symbols.")
            matches=[]
            for pattern in ("*XAU*","*GOLD*"):
                found=mt5.symbols_get(pattern) or ()
                matches.extend(x.name for x in found)
            matches=sorted(set(matches))
            print("Candidates:",matches)
            raise RuntimeError("Set MT5_SYMBOL in .env to one exact symbol name shown above, then rerun.")
        print("SYMBOL")
        print(symbol_diagnostics(info))
        print("Diagnostic complete. No order was sent.")
    finally:
        mt5.shutdown()

if __name__=="__main__":
    main()
