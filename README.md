# XAU Gold Agent — Cloud Paper Trading

GitHub-hosted, single-instrument gold-market proxy paper trader. It uses Binance Spot PAXGUSDT public klines from data-api.binance.vision and never sends exchange orders.

> **Important instrument note:** PAXG is a gold-backed token. PAXGUSDT is not the same instrument or quote feed as Exness XAUUSD CFD. Results are proxy paper results, not Binance Futures fills or Exness XAUUSD CFD execution results. Spot/perpetual basis and funding are not modeled yet.

## Architecture
- GitHub Actions scans the closed 5-minute candle on a scheduled workflow.
- Public Binance Spot PAXGUSDT klines: M5, M15, H1, H4. The leverage, margin and LONG/SHORT mechanics are simulated in our paper engine; the price feed itself is spot.
- AI-style specialist agents: Market Hunter, Trade Evaluator, Takeshi Kotegawa risk manager, and trade-learning analytics. These are deterministic rule-based agents; no paid LLM/API key is required.
- Exactly one open simulated position at a time; BUY/SELL (long/short).
- Persistent trade ledger and account state in `public/data/state.json`.
- GitHub Pages static dashboard in `public/index.html`.

## Initial simulation settings
- Starting capital: IDR 1,000,000
- USD/IDR planning conversion: 16,000 (configurable; fixed estimate, not a live FX quote)
- Default simulated leverage: 10x; configurable up to 75x, the announced maximum for this Binance contract at launch. Actual exchange limits may change.
- Risk budget: 0.5% of current equity per trade
- Daily loss guard: 2%; equity drawdown circuit breaker: 10%
- One position only; no averaging down, no martingale, no real orders
- Fees modeled at 0.05% per side; funding is not yet modeled and must be added before interpreting long-duration results.

## Enable GitHub Pages
1. Open repository **Settings → Pages**.
2. Under **Build and deployment**, choose **GitHub Actions**.
3. Save. The workflow publishes the `public/` folder.
4. Open **Actions → XAU Gold Cloud Paper Agent** and run workflow once with **Run workflow**, or wait for the schedule.

Dashboard URL:
`https://shandinugrohoputro-ai.github.io/xau-gold-agent/`

## Data and learning
Each completed trade stores entry/exit timestamps, side, prices, quantity, leverage, margin, SL/TP, gross/net PNL, fees, duration, entry hour (WIB), session, strategy score, reason, and R-multiple. Dashboard analytics report win rate and expectancy by WIB entry hour, holding duration, weekday, side, and session. Open positions are excluded from closed-trade win rate and expectancy.

Expectancy is calculated as average net PNL per closed trade and also as:
`(win probability × average win) − (loss probability × average absolute loss)`.
Break-even trades are reported separately.

## Safety / limitations
- Paper simulation only. No API key, private credentials, exchange order, Exness, or MT5 connection.
- A 10x leverage setting is a simulation parameter, not a recommendation. Leverage magnifies losses; the risk budget sizes the position and leverage caps its notional exposure.
- If price data is stale/unavailable, the scanner fails closed and does not invent a price.
- GitHub scheduled workflows are best-effort and can run late; this is not a tick-level real-time trading server.
- Historical outcomes do not guarantee future performance. Not investment advice.

## Local tests (optional)
`pip install -r requirements.txt`
`pytest -q`
