import pandas as pd

def ema(s, n):
    return s.ewm(span=n, adjust=False, min_periods=n).mean()

def rsi(close, n=14):
    d=close.diff()
    gain=d.clip(lower=0).ewm(alpha=1/n, adjust=False, min_periods=n).mean()
    loss=(-d.clip(upper=0)).ewm(alpha=1/n, adjust=False, min_periods=n).mean()
    rs=gain/loss.replace(0, float("nan"))
    out=100-(100/(1+rs))
    return out.where(loss.ne(0), 100.0)

def atr(df, n=14):
    prev=df.close.shift(1)
    tr=pd.concat([df.high-df.low,(df.high-prev).abs(),(df.low-prev).abs()],axis=1).max(axis=1)
    return tr.ewm(alpha=1/n,adjust=False,min_periods=n).mean()

def adx(df, n=14):
    up=df.high.diff(); down=-df.low.diff()
    plus=up.where((up>down)&(up>0),0.0)
    minus=down.where((down>up)&(down>0),0.0)
    a=atr(df,n).replace(0,float("nan"))
    p=100*plus.ewm(alpha=1/n,adjust=False).mean()/a
    m=100*minus.ewm(alpha=1/n,adjust=False).mean()/a
    dx=100*(p-m).abs()/(p+m).replace(0,float("nan"))
    return dx.ewm(alpha=1/n,adjust=False,min_periods=n).mean()

def enrich(df,cfg):
    x=df.copy(); c=cfg["indicators"]
    x["ema_fast"]=ema(x.close,int(c["ema_fast"]))
    x["ema_slow"]=ema(x.close,int(c["ema_slow"]))
    x["rsi"]=rsi(x.close,int(c["rsi_period"]))
    x["atr"]=atr(x,int(c["atr_period"]))
    x["adx"]=adx(x,int(c["adx_period"]))
    return x
