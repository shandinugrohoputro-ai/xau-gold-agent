# XAU Gold Agent

A separate XAUUSD analysis and risk-control project. V1 is signal-only: it reads MT5 market data, calculates a transparent technical setup and applies broker-aware position-risk checks. It never sends orders.

## Starting configuration
- Planning capital: IDR 1,000,000
- Risk budget: 0.5% per hypothetical trade
- Daily loss guard: 2%
- One hypothetical position maximum
- M5 entry context, M15 and H1 trend confirmation
- EMA, RSI, ATR and ADX
- Skip if broker minimum lot exceeds the risk budget

## Run on Windows with MetaTrader 5
1. Install Python 3.11+ and your broker's MetaTrader 5 desktop terminal.
2. Log in to a DEMO account and make sure the XAU symbol is visible in Market Watch.
3. In PowerShell:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   copy .env.example .env
   python scripts/scan_xau.py
   streamlit run app.py
   ```
4. Set `MT5_SYMBOL` to the broker's exact symbol (XAUUSD, GOLD, or a suffix variant).

## Important
- GitHub Actions is used for tests, not as an always-on MT5 terminal. MT5 integration requires Windows and a running terminal.
- V1 has no order execution code. Do not add broker passwords or account credentials to GitHub.
- Verify tick size/value, contract size, volume minimum/step, spread and margin with your broker.
- Rp1m may be too small for the broker's minimum XAUUSD lot at the selected stop distance. In that case the correct action is SKIP, not forcing a trade.
- This is software for analysis and simulation, not a profit guarantee or investment advice.
