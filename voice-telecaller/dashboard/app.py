import os

import httpx
import streamlit as st

CRM = os.getenv("CRM_URL", "http://127.0.0.1:8000")
st.set_page_config(page_title="Smile Dental · Calls", page_icon="🦷", layout="wide")
st.title("🦷 Smile Dental · AI receptionist")

calls = httpx.get(f"{CRM}/calls").json()
leads = httpx.get(f"{CRM}/leads").json()
bookings = httpx.get(f"{CRM}/appointments").json()

a, b, c, d = st.columns(4)
a.metric("Calls", len(calls))
b.metric("Bookings", len(bookings))
c.metric("Leads", len(leads))
d.metric("Need a callback", sum(1 for lead in leads if lead["status"] == "callback"))

left, right = st.columns([3, 2])
with left:
    st.subheader("📞 Calls")
    icons = {"booked": "✅", "handoff": "🙋", "info": "ℹ️"}
    for call in calls:
        with st.expander(f"{icons.get(call['outcome'], '📞')} {call['started_at']} · {call['outcome']}"):
            for line in call["transcript"]:
                with st.chat_message("assistant" if line["role"] == "assistant" else "user"):
                    st.write(line["text"])
with right:
    st.subheader("📅 Appointments")
    st.dataframe(bookings, hide_index=True, use_container_width=True)
    st.subheader("👥 Leads")
    st.dataframe(leads, hide_index=True, use_container_width=True)
    if st.button("🔄 Refresh"):
        st.rerun()
