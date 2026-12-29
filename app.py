import json
from pathlib import Path
import streamlit as st

st.set_page_config(page_title="XAU Gold Agent",page_icon="🟡",layout="wide")
st.title("🟡 XAU Gold Agent")
st.caption("Exness MT5 · Takeshi Gold Risk Manager · Demo / Signal-only")
p=Path(__file__).parent/"data/latest_signal.json"
if not p.exists():
    st.info("Belum ada hasil scan MT5. Jalankan python scripts/scan_xau.py di Windows saat terminal Exness MT5 akun DEMO terbuka.")
    st.metric("Modal perencanaan","Rp1.000.000")
    st.warning("Belum ada data broker. Pastikan nama simbol XAUUSD/GOLD sesuai Market Watch Exness.")
    st.stop()

d=json.loads(p.read_text(encoding="utf-8")); s=d["signal"]; r=d.get("risk")
a,b,c=st.columns(3)
a.metric("Symbol",d["symbol"]); b.metric("Status",s.get("status","WAIT")); c.metric("AI score",f'{s.get("score",0)}/100')
st.subheader("Takeshi Gold Risk Manager")
st.write(f'Modal rencana: **Rp{d["planning_capital_idr"]:,.0f}** · Kalkulasi: **{d["planning_equity_account_currency"]:,.2f} {d["account_currency"]}**')
st.caption("Perhitungan memakai modal rencana Rp1 juta, bukan saldo akun demo.")
if s.get("entry") is not None:
    x,y,z=st.columns(3)
    x.metric("Entry referensi",f'{s["entry"]:.2f}')
    y.metric("Stop Loss",f'{s["stop_loss"]:.2f}' if s.get("stop_loss") is not None else "—")
    z.metric("Take Profit",f'{s["take_profit"]:.2f}' if s.get("take_profit") is not None else "—")
if r: st.json(r)
elif s.get("status")=="WAIT": st.info(s.get("reason","Belum ada setup BUY yang lolos filter."))
st.subheader("Alasan analisis")
for reason in s.get("reasons",[]): st.write("• "+reason)
with st.expander("Spesifikasi broker Exness MT5"):
    st.json(d.get("broker_specs",{}))
st.error("V1 tidak mengirim order. Akun real ditolak. Hasil demo bukan jaminan hasil live.")
