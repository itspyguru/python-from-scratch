"""The data picker on every page: our shop, or a CSV / Excel file you upload."""
import streamlit as st

import api


def data_picker() -> str:
    sources = api.get("/sources")
    ids = [s["id"] for s in sources]
    if st.session_state.get("source") not in ids:
        st.session_state.source = "shop"
    with st.sidebar:
        st.markdown('<div class="label">Data</div>', unsafe_allow_html=True)
        choice = st.selectbox("Data", ids, index=ids.index(st.session_state.source), label_visibility="collapsed",
                              format_func=lambda i: next(s["label"] for s in sources if s["id"] == i))
        if choice != st.session_state.source:
            st.session_state.source = choice; st.session_state.chat = []; st.session_state.pop("inv", None); st.rerun()
        up = st.file_uploader("Add your own CSV or Excel", type=["csv", "xlsx"], key="up")
        if up and st.session_state.get("uploaded") != up.name:
            code, out = api.upload(up.name, up.getvalue())
            if code == 200:
                st.session_state.uploaded = up.name; st.session_state.source = out["id"]; st.session_state.chat = []
                st.toast(f"Loaded {len(out['tables'])} table(s) from {up.name}", icon="✅"); st.rerun()
            else:
                st.error(out.get("detail", "Upload failed"))
        for table, desc in api.get(f"/schema?source={st.session_state.source}").items():
            with st.expander(table):
                st.code(desc, language=None)
    return st.session_state.source
