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

## Exness MT5 demo integration
1. Install Exness MT5 from your Exness Personal Area and sign in to an Exness **Demo** account.
2. Open Market Watch, right-click and choose Show All. Confirm the exact gold symbol name; do not assume it is always `XAUUSD`.
3. Copy `.env.example` to `.env` and set `MT5_SYMBOL` to the exact Market Watch symbol.
4. Run `python scripts/mt5_diagnostics.py` first. It prints account mode/currency and the broker-reported symbol contract/tick/volume properties. It does not print credentials.
5. Only if diagnostics are valid, run `python scripts/scan_xau.py`.

For Exness Standard Cent accounts, MT5 may report currency `USC`; the calculator converts the Rp1m planning capital to USC using the configured USD/IDR estimate. The broker-reported tick value is used for risk sizing. If your account uses another currency, the scanner fails closed rather than guessing.

Never share your MT5 password or investor password in chat or commit them to this repository. This build does not send trade orders.
