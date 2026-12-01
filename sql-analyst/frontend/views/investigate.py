import streamlit as st

import api
import theme
from sidebar import data_picker

theme.setup()
theme.brand("Ask why. DataChai runs the checks an analyst would, in parallel, and writes up what it finds.")

EXAMPLES = ["Why did revenue drop in July 2026?", "Why are returns so high in Uttar Pradesh?",
            "Is the FIRST50 coupon worth it?"]
source = data_picker()
if source != "shop":
    EXAMPLES = ["Why do people leave?", "What drives the biggest numbers here?", "What changed in the last 3 months?"]


def finding_card(f: dict, key: str, height: int = 300) -> None:
    a = f["answer"]
    st.markdown(f'<div class="card"><span class="pill">[{f["id"]}]</span><b>{f["question"]}</b>'
                f'<div style="margin-top:8px;color:#C9CED8">{a["insight"]}</div></div>', unsafe_allow_html=True)
    theme.show_result(a["chart"], f["columns"], f["rows"], key=key, height=height)


def report_view(report: dict, findings: list[dict], prefix: str) -> None:
    by_id = {f["id"]: f for f in findings}
    nxt = "".join(f"<li>{s}</li>" for s in report["next_steps"])
    st.markdown(f'<div class="hero"><div class="label">Investigation result</div><h2>{report["headline"]}</h2>'
                f'<div style="color:#C9CED8;line-height:1.6">{report["summary"]}</div>'
                f'<div class="cause"><div class="label">Most likely cause</div>{report["cause"]}</div>'
                f'<div class="label">What to do next</div><ul>{nxt}</ul></div>', unsafe_allow_html=True)
    st.markdown('<div class="label">The evidence</div>', unsafe_allow_html=True)
    cols = st.columns(2)
    for k, fid in enumerate(report["key_findings"][:4]):
        with cols[k % 2]:
            if fid in by_id:
                finding_card(by_id[fid], key=f"{prefix}k{fid}")
    with st.expander(f"All {len(findings)} findings"):
        for f in findings:
            finding_card(f, key=f"{prefix}a{f['id']}", height=240)


question = None
cols = st.columns(len(EXAMPLES))
for j, q in enumerate(EXAMPLES):
    if cols[j].button(q, key=f"ex{j}", width="stretch"):
        question = q
question = st.chat_input("Ask a why question…") or question

if question:
    st.markdown(f"### {question}")
    plan_box = st.status("Planning the checks…", expanded=True)
    live = st.container()
    findings, done_id = [], None
    for event in api.stream("/investigate", {"question": question, "source": source}):
        t = event["type"]
        if t == "plan":
            plan_box.update(label=f"Running {len(event['checks'])} checks in parallel…")
            for c in event["checks"]:
                plan_box.markdown(f"◌ {c['question']}  \n<span style='color:#9AA3B2;font-size:13px'>{c['why']}</span>", unsafe_allow_html=True)
        elif t == "finding":
            findings.append(event["finding"])
            with live:
                finding_card(event["finding"], key=f"live{event['finding']['id']}", height=240)
        elif t == "deeper":
            plan_box.update(label="Digging deeper…")
            for c in event["checks"]:
                plan_box.markdown(f"↳ {c['question']}")
        elif t == "writing":
            plan_box.update(label="Writing the report…")
        elif t == "done":
            done_id = event["id"]
        elif t == "error":
            st.error(event["text"])
    if done_id:
        plan_box.update(label=f"Done · {len(findings)} findings", state="complete", expanded=False)
        st.session_state.inv = done_id
        st.rerun()

if st.session_state.get("inv"):
    item = api.get(f"/history/{st.session_state.inv}")
    st.markdown(f"### {item['question']}")
    report_view(item["result"]["report"], item["result"]["findings"], prefix="r")
