import pandas as pd
import streamlit as st

import api
import theme
from sidebar import data_picker

theme.setup()
theme.brand("Ask your shop's data anything, in plain English.")

EXAMPLES = ["Which 5 cities brought the most revenue this year?", "Show monthly revenue for the last 12 months",
            "Which payment method gets returned the most?", "What share of revenue comes from each category?"]

if "chat" not in st.session_state:
    st.session_state.chat = []
source = data_picker()
if source != "shop":
    EXAMPLES = ["What is in this data? Give me a quick summary.", "Show the main numbers month by month",
                "What are the top 5 groups by count?", "Is anything unusual in this data?"]

with st.sidebar:
    st.markdown('<div class="label">Recent questions</div>', unsafe_allow_html=True)
    for h in api.get("/history")[:8]:
        if h["kind"] == "ask" and st.button(h["question"], key=f"h{h['id']}", width="stretch"):
            item = api.get(f"/history/{h['id']}")
            st.session_state.chat.append({"question": item["question"], "answer": item["result"], "steps": []})


def render(entry: dict, i: int) -> None:
    a = entry["answer"]
    with st.chat_message("user", avatar="🧑"):
        st.markdown(f"**{entry['question']}**")
    with st.chat_message("assistant", avatar="☕"):
        st.markdown(f'<div class="card"><div class="label">Answer</div><div class="insight">{a["insight"]}</div></div>',
                    unsafe_allow_html=True)
        st.markdown(f'<div class="label">{a["chart"]["title"]}</div>', unsafe_allow_html=True)
        theme.show_result(a["chart"], a["columns"], a["rows"], key=f"c{i}")
        sql_tab, data_tab, how_tab = st.tabs(["SQL", f"Data · {len(a['rows'])} rows", "How it worked"])
        with sql_tab:
            st.caption(a["explanation"])
            edited = st.text_area("SQL", a["sql"], height=180, key=f"sql{i}", label_visibility="collapsed")
            if st.button("▶ Run my SQL", key=f"run{i}"):
                code, out = api.post("/sql", {"sql": edited, "source": source})
                if code == 200:
                    a.update(sql=out["sql"], columns=out["columns"], rows=out["rows"]); st.rerun()
                else:
                    st.error(out["detail"])
        with data_tab:
            st.dataframe(pd.DataFrame(a["rows"], columns=a["columns"]), width="stretch", hide_index=True)
        with how_tab:
            steps = "".join(theme.step_html(s) for s in entry.get("steps", []))
            st.markdown(steps or "From history.", unsafe_allow_html=True)
            st.caption(f"{a.get('queries', 0)} queries tried · {a.get('tokens', 0):,} tokens")
        cols = st.columns([1, 3])
        if cols[0].button("📌 Pin to dashboard", key=f"pin{i}"):
            api.post("/pins", {"title": a["chart"]["title"], "question": entry["question"], "sql": a["sql"], "chart": a["chart"], "source": source})
            st.toast("Pinned. It's on your Dashboard now.", icon="📌")
        if a.get("follow_ups") and i == len(st.session_state.chat) - 1:
            st.markdown('<div class="label">Ask next</div>', unsafe_allow_html=True)
            for j, f in enumerate(a["follow_ups"]):
                if st.button(f, key=f"f{i}-{j}"):
                    st.session_state.pending = f; st.rerun()


for i, entry in enumerate(st.session_state.chat):
    render(entry, i)

if not st.session_state.chat and source == "shop":
    kcols = st.columns(4)
    for k, item in enumerate(api.get("/overview")):
        with kcols[k]:
            theme.kpi_card(item["title"], item["value"], item["series"], theme.PALETTE[k], key=f"kpi{k}")
if not st.session_state.chat:
    st.markdown('<div class="label" style="margin-top:18px">Try one of these</div>', unsafe_allow_html=True)
    cols = st.columns(2)
    icons = ["🏙️", "📈", "↩️", "🥧"] if source == "shop" else ["🔎", "📈", "🏆", "⚠️"]
    for j, q in enumerate(EXAMPLES):
        if cols[j % 2].button(f"{icons[j]}  {q}", key=f"ex{j}", width="stretch"):
            st.session_state.pending = q; st.rerun()

question = st.chat_input("Ask about revenue, customers, products, returns…") or st.session_state.pop("pending", None)
if question:
    with st.chat_message("user", avatar="🧑"):
        st.markdown(f"**{question}**")
    with st.chat_message("assistant", avatar="☕"):
        steps, box = [], st.status("Thinking…", expanded=True)
        previous = [{"question": e["question"], "sql": e["answer"]["sql"]} for e in st.session_state.chat]
        answer = None
        for event in api.stream("/ask", {"question": question, "previous": previous, "source": source}):
            if event["type"] == "step":
                steps.append(event); box.markdown(theme.step_html(event), unsafe_allow_html=True)
                if event.get("sql"):
                    box.code(event["sql"], language="sql")
            elif event["type"] == "answer":
                answer = event["answer"]
            elif event["type"] == "error":
                box.update(label="Something went wrong", state="error"); st.error(event["text"])
        if answer:
            box.update(label=f"Done · {len(steps)} steps", state="complete", expanded=False)
            st.session_state.chat.append({"question": question, "answer": answer, "steps": steps})
            st.rerun()
