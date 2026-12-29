import json
from pathlib import Path
import streamlit as st
st.set_page_config(page_title="XAU Gold Agent",page_icon="🟡",layout="wide")
st.title("🟡 XAU Gold Agent")
st.caption("Takeshi Gold Risk Manager · XAUUSD · Signal-only")
p=Path(__file__).parent/"data/latest_signal.json"
if not p.exists():
    st.info("Belum ada hasil scan. Jalankan python scripts/scan_xau.py di Windows saat MT5 demo terbuka.")
    st.metric("Modal perencanaan","Rp1.000.000")
    st.warning("Belum ada sinyal. Aplikasi tidak mengirim order.")
    st.stop()
d=json.loads(p.read_text()); s=d["signal"]; r=d.get("risk")
a,b,c=st.columns(3); a.metric("Symbol",d["symbol"]); b.metric("Status",s["status"]); c.metric("AI score",f'{s.get("score",0)}/100')
st.subheader("Takeshi Gold Risk Manager")
st.write(f'Modal rencana: **Rp{d["planning_capital_idr"]:,.0f}** · Kalkulasi akun: **{d["planning_equity_account_currency"]:,.2f} {d["account_currency"]}**')
if s.get("entry") is not None:
    x,y,z=st.columns(3); x.metric("Entry",f'{s["entry"]:.2f}'); y.metric("Stop Loss",f'{s["stop_loss"]:.2f}' if s.get("stop_loss") else "—"); z.metric("Take Profit",f'{s["take_profit"]:.2f}' if s.get("take_profit") else "—')
if r: st.json(r)
st.subheader("Alasan analisis")
for reason in s.get("reasons",[]): st.write("• "+reason)
with st.expander("Spesifikasi broker"): st.json(d.get("broker_specs",{}))
st.error("V1 hanya membaca data dan menghitung risiko. Tidak ada order yang dikirim dan tidak ada jaminan profit.")
