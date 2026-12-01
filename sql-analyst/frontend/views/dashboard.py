import streamlit as st

import api
import theme

theme.setup()
theme.brand("Your pinned charts. Every chart re-runs its query, so the numbers are always fresh.")

pins = api.get("/pins")
if not pins:
    st.info("Nothing pinned yet. Ask a question and press 📌 Pin to dashboard.")
cols = st.columns(2)
for k, p in enumerate(pins):
    with cols[k % 2]:
        with st.container(border=True):
            top = st.columns([5, 1])
            top[0].markdown(f"**{p['title']}**  \n<span style='color:#9AA3B2;font-size:13px'>{p['question']}</span>", unsafe_allow_html=True)
            if top[1].button("✕", key=f"del{p['id']}", help="Unpin"):
                api.delete(f"/pins/{p['id']}"); st.rerun()
            theme.show_result(p["chart"], p["columns"], p["rows"], key=f"p{p['id']}", height=300)
