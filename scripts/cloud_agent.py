import json, math, os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config/settings.json").read_text(encoding="utf-8"))
STATE_PATH = ROOT / "public/data/state.json"
WIB = ZoneInfo("Asia/Jakarta")
BASE = "https://data-api.binance.vision"

def now_utc():
    return datetime.now(timezone.utc)

def fetch_klines(interval, limit=300):
    url = f"{BASE}/api/v3/klines"
    r = requests.get(url, params={"symbol": CFG["symbol"], "interval": interval, "limit": limit}, timeout=20)
    r.raise_for_status()
    rows = r.json()
    if not isinstance(rows, list) or len(rows) < 80:
        raise RuntimeError(f"Data candle {interval} tidak cukup.")
    df = pd.DataFrame(rows, columns=["open_time","open","high","low","close","volume","close_time","quote_volume","trades","taker_base","taker_quote","ignore"])
    for c in ["open","high","low","close","volume"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    df["close_time"] = pd.to_datetime(df["close_time"], unit="ms", utc=True)
    # Use only fully closed candles to avoid repainting.
    return df[df["close_time"] < pd.Timestamp(now_utc())].reset_index(drop=True)

def enrich(df):
    x = df.copy()
    c = x.close
    x["ema20"] = c.ewm(span=20, adjust=False, min_periods=20).mean()
    x["ema50"] = c.ewm(span=50, adjust=False, min_periods=50).mean()
    delta = c.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    rs = gain / loss.replace(0, float("nan"))
    x["rsi"] = (100 - 100/(1+rs)).where(loss.ne(0), 100.0)
    prev = c.shift(1)
    tr = pd.concat([(x.high-x.low),(x.high-prev).abs(),(x.low-prev).abs()],axis=1).max(axis=1)
    x["atr"] = tr.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    up, down = x.high.diff(), -x.low.diff()
    plus = up.where((up>down)&(up>0),0.0)
    minus = down.where((down>up)&(down>0),0.0)
    atr = x["atr"].replace(0,float("nan"))
    pdi = 100*plus.ewm(alpha=1/14,adjust=False).mean()/atr
    mdi = 100*minus.ewm(alpha=1/14,adjust=False).mean()/atr
    dx = 100*(pdi-mdi).abs()/(pdi+mdi).replace(0,float("nan"))
    x["adx"] = dx.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    return x

def market_decision(frames):
    m5,m15,h1,h4 = [enrich(frames[k]).iloc[-1] for k in ["5m","15m","1h","4h"]]
    if any(pd.isna(z) for z in [m5.ema50,m5.atr,m5.rsi,m5.adx,m15.ema50,h1.ema50,h4.ema50]):
        return {"status":"WAIT","score":0,"summary":"Indikator belum memiliki candle cukup."}
    long_checks = [
      (m15.ema20>m15.ema50,15,"Trend M15 bullish"),
      (h1.ema20>h1.ema50,15,"Trend H1 bullish"),
      (h4.ema20>h4.ema50,15,"Trend H4 bullish"),
      (m5.ema20>m5.ema50,15,"Momentum M5 bullish"),
      (50<=m5.rsi<=70,15,"RSI mendukung BUY"),
      (m5.adx>=18,10,"ADX menunjukkan tren"),
      (m5.close>m5.ema20,10,"Harga di atas EMA20"),
      (m5.close>m5.open,5,"Candle konfirmasi bullish")]
    short_checks = [
      (m15.ema20<m15.ema50,15,"Trend M15 bearish"),
      (h1.ema20<h1.ema50,15,"Trend H1 bearish"),
      (h4.ema20<h4.ema50,15,"Trend H4 bearish"),
      (m5.ema20<m5.ema50,15,"Momentum M5 bearish"),
      (30<=m5.rsi<=50,15,"RSI mendukung SELL"),
      (m5.adx>=18,10,"ADX menunjukkan tren"),
      (m5.close<m5.ema20,10,"Harga di bawah EMA20"),
      (m5.close<m5.open,5,"Candle konfirmasi bearish")]
    lscore=sum(points for ok,points,_ in long_checks if ok)
    sscore=sum(points for ok,points,_ in short_checks if ok)
    side = "LONG" if lscore>sscore else "SHORT" if sscore>lscore else "NONE"
    score=max(lscore,sscore)
    reasons=[label for ok,_,label in (long_checks if side=="LONG" else short_checks if side=="SHORT" else []) if ok]
    entry=float(m5.close); atrv=float(m5.atr)
    stop_dist=atrv*float(CFG["atr_stop_multiple"]); target_dist=atrv*float(CFG["atr_target_multiple"])
    rr=target_dist/stop_dist if stop_dist else 0
    extension_atr=abs(entry-float(m5.ema20))/atrv if atrv else 999
    extension_ok=extension_atr<=float(CFG.get("max_entry_extension_atr",0.75))
    # V3 entry quality gates: aligned higher timeframes, expanding participation,
    # and a close beyond the recent 5-candle structure (not a candle-color guess).
    aligned=(float(m15.ema20)>float(m15.ema50) and float(h1.ema20)>float(h1.ema50) and float(h4.ema20)>float(h4.ema50)) if side=="LONG" else (float(m15.ema20)<float(m15.ema50) and float(h1.ema20)<float(h1.ema50) and float(h4.ema20)<float(h4.ema50)) if side=="SHORT" else False
    prior=frames["5m"].iloc[-6:-1]
    vol_base=float(frames["5m"].volume.iloc[-21:-1].mean())
    volume_ratio=float(m5.volume)/vol_base if vol_base>0 else 0.0
    volume_ok=volume_ratio>=float(CFG.get("minimum_volume_ratio",1.1))
    structure_ok=(entry>float(prior.high.max())) if side=="LONG" else (entry<float(prior.low.min())) if side=="SHORT" else False
    ready=(side!="NONE" and score>=int(CFG["minimum_score"]) and rr>=float(CFG["minimum_risk_reward"])
      and extension_ok and aligned and volume_ok and structure_ok)
    if side!="NONE":
        if not extension_ok: reasons.append("Entry ditolak: harga terlalu jauh dari EMA20")
        if not aligned: reasons.append("Entry ditolak: trend M15/H1/H4 tidak searah")
        if not volume_ok: reasons.append(f"Entry ditolak: volume belum konfirmasi ({volume_ratio:.2f}x)")
        if not structure_ok: reasons.append("Entry ditolak: belum ada breakout struktur 5 candle")
    return {"status":"SETUP_"+side if ready else "WAIT","side":side,"score":int(score),
      "entry":entry,"stop_loss":entry-stop_dist if side=="LONG" else entry+stop_dist,
      "take_profit":entry+target_dist if side=="LONG" else entry-target_dist,
      "atr":atrv,"rsi":float(m5.rsi),"adx":float(m5.adx),"risk_reward":rr,"extension_atr":extension_atr,"extension_ok":extension_ok,
      "trend_alignment_ok":aligned,"volume_ratio":volume_ratio,"volume_ok":volume_ok,"structure_ok":structure_ok,
      "candle_time":m5.close_time.isoformat(),"reasons":reasons,
      "summary":(" / ".join(reasons) if reasons else "Belum ada konfluensi arah yang cukup.")}

def empty_state():
    capital=float(CFG["starting_capital_idr"])
    return {"version":3,"symbol":CFG["symbol"],"starting_capital_idr":capital,
      "equity_idr":capital,"cash_idr":capital,"total_pnl_idr":0.0,"trades":[],"position":None,
      "processed_candle":None,"day_key":None,"day_start_equity_idr":capital,
      "peak_equity_idr":capital,"updated_wib":None}

def load_state():
    STATE_PATH.parent.mkdir(parents=True,exist_ok=True)
    if STATE_PATH.exists():
        try:
            raw = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            state = raw.get("_engine", raw)
            if state.get("position") and isinstance(state["position"].get("entry_time"), str):
                state["position"]["entry_time"] = datetime.fromisoformat(state["position"]["entry_time"])
            return state
        except Exception:
            pass
    return empty_state()

def hour_session(dt):
    h=dt.astimezone(WIB).hour
    if 7<=h<14: return "Asia"
    if 14<=h<20: return "London"
    if 20<=h or h<4: return "New York"
    return "Transisi"

def floating_net_usdt(position, price):
    direction=1 if position["side"]=="LONG" else -1
    gross=(float(price)-float(position["entry"]))*float(position["qty"])*direction
    exit_fee=float(price)*float(position["qty"])*float(CFG["fee_rate_per_side"])
    return gross-float(position["entry_fee"])-exit_fee

def margin_snapshot(state, price):
    p=state.get("position")
    if not p:
        return {"used_margin_idr":0.0,"floating_pnl_idr":0.0,"equity_with_floating_idr":float(state["equity_idr"]),
                "free_margin_idr":float(state["equity_idr"]),"margin_level_pct":None,"status":"NO_POSITION"}
    fx=float(CFG["usd_idr"]); margin=float(p["margin_usdt"])*fx
    floating=floating_net_usdt(p,price)*fx
    equity=float(state["equity_idr"])+floating
    level=equity/margin*100 if margin>0 else 0.0
    call=float(CFG.get("margin_call_level_pct",100))
    stop=float(CFG.get("stop_out_level_pct",50))
    status="STOP_OUT" if level<=stop else "MARGIN_CALL" if level<=call else "SAFE"
    return {"used_margin_idr":margin,"floating_pnl_idr":floating,"equity_with_floating_idr":equity,
            "free_margin_idr":equity-margin,"margin_level_pct":level,"status":status}

def close_position(state, price, when, reason):
    p=state["position"]
    if not p: return
    direction=1 if p["side"]=="LONG" else -1
    gross=(float(price)-p["entry"])*p["qty"]*direction
    exit_fee=float(price)*p["qty"]*float(CFG["fee_rate_per_side"])
    net=gross-p["entry_fee"]-exit_fee
    fx=float(CFG["usd_idr"])
    start=p["entry_time"]
    duration=max(0,(when-start).total_seconds()/60)
    risk_usdt=p["risk_budget_usdt"]
    net_r=net/risk_usdt if risk_usdt else 0
    entry_wib=start.astimezone(WIB)
    result="WIN" if net>0.005 else "LOSS" if net< -0.005 else "BREAK EVEN"
    trade={**p,"exit":float(price),"exit_time":when.isoformat(),"exit_wib":when.astimezone(WIB).strftime("%Y-%m-%d %H:%M:%S"),
      "gross_pnl_usdt":gross,"fees_usdt":p["entry_fee"]+exit_fee,"net_pnl_usdt":net,
      "net_pnl_idr":net*fx,"duration_minutes":duration,
      "duration_label":duration_bucket(duration),"entry_wib":entry_wib.strftime("%Y-%m-%d %H:%M:%S"),
      "entry_hour_wib":entry_wib.hour,"weekday_wib":entry_wib.strftime("%A"),
      "session":hour_session(start),"result":result,"r_multiple":net_r,"exit_reason":reason}
    state["trades"].append(trade)
    state["equity_idr"]+=net*fx
    state["cash_idr"]=state["equity_idr"]
    state["total_pnl_idr"]=state["equity_idr"]-state["starting_capital_idr"]
    state["peak_equity_idr"]=max(state["peak_equity_idr"],state["equity_idr"])
    state["position"]=None

def duration_bucket(m):
    if m<15:return "<15m"
    if m<30:return "15–30m"
    if m<60:return "30–60m"
    if m<240:return "1–4h"
    return ">4h"

def open_position(state, decision, when, daily_risk_remaining_usdt):
    equity_usdt=max(0.0,float(state["equity_idr"]))/float(CFG["usd_idr"])
    entry=float(decision["entry"]); stop=float(decision["stop_loss"])
    stop_gap=abs(entry-stop)
    fee_rate=float(CFG["fee_rate_per_side"])
    # Reserve entry fee, exit fee at SL, and a configurable adverse-fill buffer.
    slippage=float(CFG.get("slippage_buffer_pct",0.0002))
    per_unit_risk=stop_gap + entry*fee_rate + stop*fee_rate + (entry+stop)*slippage
    requested_risk=equity_usdt*float(CFG["risk_per_trade_pct"])/100
    risk_budget=min(requested_risk,max(0.0,float(daily_risk_remaining_usdt)))
    if equity_usdt<=0 or stop_gap<=0 or per_unit_risk<=0 or risk_budget<=0:
        return "SKIP: risk budget harian habis atau parameter posisi tidak valid"
    leverage=min(float(CFG["leverage"]),float(CFG["max_leverage"]))
    max_notional=equity_usdt*float(CFG.get("max_position_notional_multiple",2.0))
    qty=min(risk_budget/per_unit_risk,max_notional/entry)
    if qty<=0:return "SKIP: ukuran posisi nol"
    notional=qty*entry
    margin=notional/leverage
    entry_fee=notional*fee_rate
    estimated_stop_loss=(stop_gap*qty)+entry_fee+(stop*qty*fee_rate)+((entry+stop)*qty*slippage)
    if estimated_stop_loss>risk_budget+1e-6:
        return "SKIP: estimasi kerugian bersih melewati anggaran risiko"
    state["cash_idr"]=state["equity_idr"]-margin*float(CFG["usd_idr"])-entry_fee*float(CFG["usd_idr"])
    state["position"]={"symbol":CFG["symbol"],"side":decision["side"],"entry":entry,
      "mark_price":entry,"stop_loss":stop,"take_profit":float(decision["take_profit"]),
      "qty":qty,"leverage":leverage,"notional_usdt":notional,"margin_usdt":margin,
      "margin_idr":margin*float(CFG["usd_idr"]),"risk_budget_usdt":risk_budget,
      "estimated_stop_loss_usdt":estimated_stop_loss,"entry_fee":entry_fee,
      "entry_time":when,"entry_time_iso":when.isoformat(),
      "score":decision["score"],"reasons":decision["reasons"],"entry_hour_wib":when.astimezone(WIB).hour}
    return f"Simulasi buka {decision['side']} · risiko bersih dibatasi"

def calc_stats(trades):
    n=len(trades); wins=[t for t in trades if t["net_pnl_usdt"]>0.005]
    losses=[t for t in trades if t["net_pnl_usdt"]< -0.005]
    be=n-len(wins)-len(losses)
    avgwin=sum(t["net_pnl_idr"] for t in wins)/len(wins) if wins else 0
    avgloss=sum(abs(t["net_pnl_idr"]) for t in losses)/len(losses) if losses else 0
    expectancy=sum(t["net_pnl_idr"] for t in trades)/n if n else 0
    gross_profit=sum(t["net_pnl_usdt"] for t in wins)
    gross_loss=sum(abs(t["net_pnl_usdt"]) for t in losses)
    return {"closed":n,"wins":len(wins),"losses":len(losses),"break_even":be,
      "win_rate":len(wins)/n*100 if n else 0,"avg_win_idr":avgwin,"avg_loss_idr":avgloss,
      "expectancy_idr":expectancy,"profit_factor":gross_profit/gross_loss if gross_loss else (None if not gross_profit else 999),
      "max_drawdown_pct":0}

def grouped(trades,key,labels):
    out=[]
    for k,label in labels:
        rows=[t for t in trades if t.get(key)==k]
        if not rows: continue
        wins=[t for t in rows if t["net_pnl_usdt"]>0.005]
        out.append({"label":label,"closed":len(rows),"win_rate":len(wins)/len(rows)*100,
          "expectancy_idr":sum(t["net_pnl_idr"] for t in rows)/len(rows)})
    return out

def analytics(trades):
    hours=[(i,f"{i:02d}:00–{i:02d}:59 WIB") for i in range(24)]
    durations=[(x,x) for x in ["<15m","15–30m","30–60m","1–4h",">4h"]]
    sessions=[(x,x) for x in ["Asia","London","New York","Transisi"]]
    sides=[(x,x) for x in ["LONG","SHORT"]]
    return {"by_hour":grouped(trades,"entry_hour_wib",hours),
      "by_duration":grouped(trades,"duration_label",durations),
      "by_session":grouped(trades,"session",sessions),
      "by_side":grouped(trades,"side",sides)}

def main():
    state=load_state(); now=now_utc()
    frames={tf:fetch_klines(tf) for tf in CFG["timeframes"]}
    latest=frames["5m"].iloc[-1]
    price=float(latest.close); candle_id=latest.close_time.isoformat()
    decision=market_decision(frames)
    dt=latest.close_time.to_pydatetime()
    day=dt.astimezone(WIB).date().isoformat()
    if state.get("day_key")!=day:
        state["day_key"]=day; state["day_start_equity_idr"]=state["equity_idr"]
    # Evaluate existing position against the newly closed candle. Conservative rule: if SL and TP both touched, SL wins.
    if state.get("position"):
        p=state["position"]; p["mark_price"]=price
        hi=float(latest.high); lo=float(latest.low); side=p["side"]
        hit_sl=(lo<=p["stop_loss"]) if side=="LONG" else (hi>=p["stop_loss"])
        hit_tp=(hi>=p["take_profit"]) if side=="LONG" else (lo<=p["take_profit"])
        if hit_sl: close_position(state,p["stop_loss"],dt,"STOP_LOSS" if not hit_tp else "STOP_LOSS_PRIORITY_BOTH_TOUCHED")
        elif hit_tp: close_position(state,p["take_profit"],dt,"TAKE_PROFIT")
        elif decision["side"] not in ("NONE",side) and decision["score"]>=80:
            close_position(state,price,dt,"AI_REVERSAL")
        if state.get("position"):
            margin_now=margin_snapshot(state,price)
            if margin_now["status"]=="STOP_OUT":
                close_position(state,price,dt,"TAKESHI_STOP_OUT")
    state["processed_candle"]=candle_id
    # Daily circuit breaker uses the same hard IDR cap displayed by Takeshi.
    today_wib=now.astimezone(WIB).date().isoformat()
    active_trades=[t for t in state["trades"] if not t.get("archived_before_pnl_reset", False)]
    today_trades=[t for t in active_trades if str(t.get("entry_wib","")).startswith(today_wib)]
    nominal_today_usdt=sum(float(t.get("notional_usdt",0)) for t in today_trades)
    if state.get("position") and isinstance(state["position"].get("entry_time"),datetime):
        if state["position"]["entry_time"].astimezone(WIB).date().isoformat()==today_wib:
            nominal_today_usdt+=float(state["position"].get("notional_usdt",0))
    realized_today_idr=sum(float(t.get("net_pnl_idr",0)) for t in active_trades if str(t.get("exit_wib","")).startswith(today_wib))
    floating_today_idr=(floating_net_usdt(state["position"],price)*float(CFG["usd_idr"])) if state.get("position") else 0.0
    nominal_today_idr=nominal_today_usdt*float(CFG["usd_idr"])
    capital_daily_cap=float(CFG["starting_capital_idr"])*float(CFG.get("daily_loss_cap_capital_pct",0.5))/100
    daily_loss_cap_idr=min(nominal_today_idr*float(CFG.get("daily_loss_cap_nominal_pct",2.0))/100,capital_daily_cap) if nominal_today_idr>0 else capital_daily_cap
    daily_loss_used_idr=max(0.0,-(realized_today_idr+floating_today_idr))
    daily_risk_remaining_idr=max(0.0,daily_loss_cap_idr-daily_loss_used_idr)
    daily_loss=max(0.0,daily_loss_used_idr/max(1.0,float(state["day_start_equity_idr"]))*100)
    drawdown=max(0.0,(state["peak_equity_idr"]-state["equity_idr"])/max(1.0,state["peak_equity_idr"])*100)
    circuit=daily_loss_used_idr>=daily_loss_cap_idr or drawdown>=float(CFG["max_drawdown_pct"])
    action="Tidak ada posisi baru."
    if not state.get("position") and not circuit and decision["status"].startswith("SETUP_"):
        action=open_position(state,decision,dt,daily_risk_remaining_idr/float(CFG["usd_idr"]))
    elif circuit:
        action="TAKESHI: ENTRY DIKUNCI — batas rugi harian tercapai."
    unreal=0
    if state.get("position"):
        p=state["position"]; p["mark_price"]=price
        unreal=floating_net_usdt(p,price)
    risk_monitor=margin_snapshot(state,price)
    margin_status=risk_monitor["status"]
    closed=state["trades"]
    active_closed=[t for t in closed if not t.get("archived_before_pnl_reset", False)]
    stats=calc_stats(active_closed)
    # Recompute drawdown only from trades since the latest PNL reset.
    curve=float(state["starting_capital_idr"]); peak=curve; maxdd=0
    for t in active_closed:
        curve+=float(t["net_pnl_idr"])
        peak=max(peak,curve)
        maxdd=max(maxdd,(peak-curve)/peak*100 if peak else 0)
    stats["max_drawdown_pct"]=maxdd
    state["updated_wib"]=now.astimezone(WIB).strftime("%Y-%m-%d %H:%M:%S")
    state["equity_idr"]=state["equity_idr"]
    state["cash_idr"]=state["equity_idr"]-(state["position"]["margin_idr"] if state.get("position") else 0)
    state["total_pnl_idr"]=state["equity_idr"]-state["starting_capital_idr"]
    # V36-style Takeshi daily risk snapshot (WIB day, net of estimated fees).
    today_wib=now.astimezone(WIB).date().isoformat()
    today_trades=[t for t in active_closed if str(t.get("entry_wib","")).startswith(today_wib)]
    nominal_today_usdt=sum(float(t.get("notional_usdt",0)) for t in today_trades)
    if state.get("position") and isinstance(state["position"].get("entry_time"),datetime):
        if state["position"]["entry_time"].astimezone(WIB).date().isoformat()==today_wib:
            nominal_today_usdt+=float(state["position"].get("notional_usdt",0))
    realized_today_idr=sum(float(t.get("net_pnl_idr",0)) for t in active_closed if str(t.get("exit_wib","")).startswith(today_wib))
    pnl_today_net_idr=realized_today_idr+unreal*float(CFG["usd_idr"])
    nominal_today_idr=nominal_today_usdt*float(CFG["usd_idr"])
    capital_daily_cap=float(CFG["starting_capital_idr"])*float(CFG.get("daily_loss_cap_capital_pct",0.5))/100
    daily_loss_cap_idr=min(nominal_today_idr*float(CFG.get("daily_loss_cap_nominal_pct",2.0))/100,capital_daily_cap) if nominal_today_idr>0 else capital_daily_cap
    daily_loss_used_idr=max(0.0,-pnl_today_net_idr)
    daily_loss_cap_usage_pct=daily_loss_used_idr/daily_loss_cap_idr*100 if daily_loss_cap_idr>0 else 0.0
    active_stop_risk_idr=0.0
    if state.get("position"):
        ap=state["position"]
        stop_gap=abs(float(ap["entry"])-float(ap["stop_loss"]))*float(ap["qty"])
        est_exit_fee=float(ap["stop_loss"])*float(ap["qty"])*float(CFG["fee_rate_per_side"])
        active_stop_risk_idr=(stop_gap+float(ap.get("entry_fee",0))+est_exit_fee)*float(CFG["usd_idr"])
    takeshi={"pnl_today_net_idr":pnl_today_net_idr,"nominal_entry_today_idr":nominal_today_idr,
      "daily_loss_cap_idr":daily_loss_cap_idr,"daily_loss_used_idr":daily_loss_used_idr,
      "daily_loss_cap_usage_pct":daily_loss_cap_usage_pct,"active_stop_risk_idr":active_stop_risk_idr,
      "portfolio_risk_cap_idr":float(CFG["starting_capital_idr"])*0.02}
    next_scan=now.astimezone(WIB)+timedelta(minutes=5)
    out={"version":3,"symbol":CFG["symbol"],"updated_wib":state["updated_wib"],"scan_status":"SUCCESS","next_scan_wib":next_scan.strftime("%Y-%m-%d %H:%M:%S"),"takeshi":takeshi,
      "price":price,"price_time":dt.isoformat(),"equity_idr":state["equity_idr"]+unreal*float(CFG["usd_idr"]),
      "cash_idr":state["cash_idr"],"total_pnl_idr":state["total_pnl_idr"]+unreal*float(CFG["usd_idr"]),
      "position":{**state["position"],"unrealized_pnl_idr":unreal*float(CFG["usd_idr"])} if state.get("position") else None,
      "trades":closed[-500:],"stats":stats,"analytics":analytics(active_closed),
      "decision":{"status":decision["status"],"score":decision["score"],"summary":decision["summary"],
       "market_agent":"Multi-timeframe trend & momentum","evaluator":"Closed-candle confluence scorer",
       "risk_agent":action,"side":decision.get("side"),"reasons":decision.get("reasons",[])},
      "settings":{"starting_capital_idr":CFG["starting_capital_idr"],"leverage":CFG["leverage"],
       "risk_per_trade_pct":CFG["risk_per_trade_pct"],"max_daily_loss_pct":CFG["max_daily_loss_pct"]},
      "risk_controls":{"one_position_only":True,"daily_loss_pct":daily_loss,"drawdown_pct":drawdown,
       "entry_locked":circuit,"paper_only":True,"entry_extension_limit_atr":CFG.get("max_entry_extension_atr",1.0),"daily_loss_cap_idr":daily_loss_cap_idr,"daily_loss_used_idr":daily_loss_used_idr},
      "risk_monitor":{**risk_monitor,"margin_call_level_pct":float(CFG.get("margin_call_level_pct",100)),
       "stop_out_level_pct":float(CFG.get("stop_out_level_pct",50))}}
    # Keep dashboard payload and engine ledger together in the same JSON.
    out["_engine"] = state
    STATE_PATH.write_text(json.dumps(out,indent=2,ensure_ascii=False,default=str),encoding="utf-8")
    print(json.dumps({"scan":"OK","symbol":CFG["symbol"],"candle":candle_id,"decision":decision["status"],"trades":len(closed),"position":bool(state.get("position"))},ensure_ascii=False))

if __name__=="__main__":
    main()
