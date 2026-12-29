def idr_to_account_currency(capital_idr,usd_idr,currency):
    if usd_idr<=0: raise ValueError("USD_IDR harus positif")
    c=currency.upper()
    if c=="IDR": return float(capital_idr)
    if c=="USD": return float(capital_idr)/float(usd_idr)
    raise ValueError("Currency akun belum didukung (gunakan USD atau IDR).")

def size_from_symbol_info(equity,risk_pct,entry,stop,tick_size,tick_value,volume_min,volume_max,volume_step):
    vals=[equity,risk_pct,tick_size,tick_value,volume_min,volume_step]
    if any(v is None or float(v)<=0 for v in vals):
        return {"ok":False,"volume":0.0,"reason":"Modal atau spesifikasi broker tidak valid."}
    budget=float(equity)*float(risk_pct)/100
    ticks=abs(float(entry)-float(stop))/float(tick_size)
    loss_per_lot=ticks*float(tick_value)
    if loss_per_lot<=0: return {"ok":False,"volume":0.0,"reason":"Jarak SL/tick value tidak valid."}
    raw=budget/loss_per_lot
    volume=int(raw/float(volume_step))*float(volume_step)
    if volume<float(volume_min):
        return {"ok":False,"volume":0.0,"risk_budget":round(budget,2),
          "minimum_lot":float(volume_min),"minimum_lot_loss":round(loss_per_lot*float(volume_min),2),
          "reason":"SKIP: risiko lot minimum broker melebihi anggaran."}
    volume=min(volume,float(volume_max))
    loss=loss_per_lot*volume
    ok=loss<=budget+1e-8
    return {"ok":ok,"volume":round(volume,8),"risk_budget":round(budget,2),
      "estimated_loss":round(loss,2),"reason":"Lolos batas risiko." if ok else "SKIP: risiko melebihi batas."}
