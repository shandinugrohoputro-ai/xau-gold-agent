from datetime import datetime, timezone
from .indicators import enrich

def analyze(m5,m15,h1,cfg):
    a=enrich(m5,cfg).iloc[-1]; b=enrich(m15,cfg).iloc[-1]; c=enrich(h1,cfg).iloc[-1]
    fields=["ema_fast","ema_slow","rsi","atr","adx"]
    if any(__import__("pandas").isna(a[k]) for k in fields) or __import__("pandas").isna(b.ema_slow) or __import__("pandas").isna(c.ema_slow):
        return {"status":"WAIT","score":0,"reason":"Candle belum cukup untuk indikator."}
    score=0; reasons=[]
    checks=[
      (b.ema_fast>b.ema_slow,20,"Trend M15 bullish"),
      (c.ema_fast>c.ema_slow,20,"Trend H1 bullish"),
      (a.ema_fast>a.ema_slow,20,"Momentum M5 bullish"),
      (50<=a.rsi<=68,15,"RSI M5 mendukung momentum"),
      (a.adx>=18,15,"ADX menunjukkan tren"),
      (a.close>a.ema_fast,10,"Harga di atas EMA cepat")]
    for ok,pts,label in checks:
        if ok: score+=pts; reasons.append(label)
    s=cfg["signal"]; entry=float(a.close); sd=float(a.atr)*float(s["atr_stop_multiple"]); td=float(a.atr)*float(s["atr_target_multiple"])
    rr=td/sd if sd>0 else 0
    status="BUY_SETUP" if score>=int(s["minimum_score"]) and rr>=float(s["minimum_risk_reward"]) else "WAIT"
    return {"status":status,"score":score,"side":"BUY_ONLY","entry":entry,
      "stop_loss":entry-sd if status=="BUY_SETUP" else None,
      "take_profit":entry+td if status=="BUY_SETUP" else None,
      "risk_reward":round(rr,2),"rsi":round(float(a.rsi),2),"adx":round(float(a.adx),2),
      "atr":round(float(a.atr),4),"reasons":reasons,"timestamp_utc":datetime.now(timezone.utc).isoformat()}
