def idr_to_account_currency(capital_idr,usd_idr,currency):
    if usd_idr<=0: raise ValueError("USD_IDR harus positif")
    c=currency.upper()
    if c=="IDR": return float(capital_idr)
    if c=="USD": return float(capital_idr)/float(usd_idr)
    if c=="USC": return float(capital_idr)/float(usd_idr)*100.0
    raise ValueError(f"Currency akun {c} belum didukung. Gunakan akun USD/USC/IDR.")

def size_from_symbol_info(equity,risk_pct,entry,stop,tick_size,tick_value,volume_min,volume_max,volume_step):
    vals=[equity,risk_pct,tick_size,tick_value,volume_min,volume_max,volume_step]
    try:
        if any(v is None or float(v)<=0 for v in vals): raise ValueError()
        if float(volume_max)<float(volume_min): raise ValueError()
    except (TypeError,ValueError):
        return {"ok":False,"volume":0.0,"reason":"Modal atau spesifikasi broker tidak valid."}
    budget=float(equity)*float(risk_pct)/100.0
    ticks=abs(float(entry)-float(stop))/float(tick_size)
    loss_per_lot=ticks*float(tick_value)
    if loss_per_lot<=0:
        return {"ok":False,"volume":0.0,"reason":"Jarak SL/tick value tidak valid."}
    raw=min(budget/loss_per_lot,float(volume_max))
    steps=int((raw+1e-12)/float(volume_step))
    volume=round(steps*float(volume_step),8)
    if volume+1e-10<float(volume_min):
        min_loss=loss_per_lot*float(volume_min)
        return {"ok":False,"volume":0.0,"risk_budget":round(budget,4),
          "minimum_lot":float(volume_min),"minimum_lot_loss":round(min_loss,4),
          "reason":"SKIP: risiko lot minimum broker melebihi anggaran."}
    loss=loss_per_lot*volume
    ok=loss<=budget+1e-8
    return {"ok":ok,"volume":volume,"risk_budget":round(budget,4),
      "estimated_loss":round(loss,4),"loss_per_lot":round(loss_per_lot,4),
      "reason":"Lolos batas risiko." if ok else "SKIP: risiko melebihi batas."}
