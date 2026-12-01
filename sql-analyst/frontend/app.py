"""DataChai UI. Run: streamlit run frontend/app.py (with the API running on :8000)"""
import streamlit as st

st.set_page_config(page_title="DataChai", page_icon="☕", layout="wide")

pages = [
    st.Page("views/ask.py", title="Ask", icon=":material/chat:", default=True),
    st.Page("views/investigate.py", title="Investigate", icon=":material/search_insights:"),
    st.Page("views/dashboard.py", title="Dashboard", icon=":material/dashboard:"),
]
st.navigation(pages).run()
