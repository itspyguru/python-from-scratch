import re
from pathlib import Path
from urllib.parse import urlparse

import streamlit as st

import api
from export import to_markdown, to_pdf

st.set_page_config(page_title="pyGuru Research", page_icon="🔎", layout="wide")
st.html(f"<style>{(Path(__file__).parent / 'style.css').read_text()}</style>")

EXAMPLES = [
    "Are solid-state batteries ready for electric cars?",
    "How does UPI work behind the scenes?",
    "Is it worth learning Rust in 2026?",
]
ICONS = {"search": "🔎", "read": "📄", "plan": "🧭", "notes": "📝", "gaps": "🔁", "verified": "🛡️", "error": "⚠️"}


def domain(url: str) -> str:
    return urlparse(url).netloc.removeprefix("www.")


def favicon(url: str) -> str:
    return f"https://www.google.com/s2/favicons?domain={domain(url)}&sz=64"


def source_cards(sources: list[dict]):
    cards = "".join(
        f'<a class="source-card" href="{s["url"]}" target="_blank">'
        f'<div class="source-top"><img src="{favicon(s["url"])}"><span>{domain(s["url"])}</span>'
        f'<b>{s["id"]}</b></div><div class="source-title">{s["title"]}</div></a>'
        for s in sources
    )
    st.html(f'<div class="sources">{cards}</div>')


def link_citations(report: str, sources: list[dict]) -> str:
    urls = {s["id"]: s["url"] for s in sources}

    def replace(match):
        n = int(match.group(1))
        if n not in urls:
            return match.group(0)
        return f'<a class="cite" href="{urls[n]}" target="_blank">{n}</a>'

    return re.sub(r"\[(\d+)\]", replace, report)


def timeline_line(event: dict) -> str | None:
    kind = event["type"]
    if kind == "search":
        return f'{ICONS["search"]} Searching **{event["query"]}**'
    if kind == "read":
        return f'{ICONS["read"]} Reading [{event["title"][:70]}]({event["url"]})'
    if kind == "notes":
        return f'{ICONS["notes"]} {event["count"]} findings for *{event["question"][:80]}*'
    if kind == "gaps":
        return f'{ICONS["gaps"]} Found gaps, researching {len(event["questions"])} more questions'
    if kind == "verified":
        return f'{ICONS["verified"]} Verified **{event["facts"]} facts**, {len(event["conflicts"])} conflicts'
    if kind == "error":
        return f'{ICONS["error"]} {event["text"]}'
    return None


def show_result(result: dict):
    stats = result["stats"]
    st.html(
        '<div class="stats">'
        f'<span>⏱️ {stats["seconds"]:.0f}s</span><span>📄 {stats["pages_read"]} pages read</span>'
        f'<span>🛡️ {stats["facts"]} facts</span><span>🔢 {stats["tokens"]:,} tokens</span>'
        f'<span>🤖 {stats["requests"]} model calls</span></div>'
    )
    source_cards(result["sources"])
    with st.container(border=True, key="report"):
        st.markdown(link_citations(result["report"], result["sources"]), unsafe_allow_html=True)

    st.markdown("#### Keep exploring")
    st.pills("Follow-up questions", result["follow_ups"], label_visibility="collapsed",
             key="follow_up", on_change=pick, args=("follow_up", result["depth"]))

    md, pdf = st.columns(2)
    name = re.sub(r"[^a-z0-9]+", "-", result["question"].lower()).strip("-")[:50]
    md.download_button("⬇️ Download Markdown", to_markdown(result), f"{name}.md", use_container_width=True)
    pdf.download_button("⬇️ Download PDF", to_pdf(result), f"{name}.pdf", use_container_width=True)


def run_research(question: str, depth: str):
    st.markdown(f'<h1 class="question">{question}</h1>', unsafe_allow_html=True)
    status = st.status("Planning the research...", expanded=True)
    sources_box = st.empty()
    report_box = st.empty()
    report = ""
    sources = []
    result = None

    for event in api.stream_research(question, depth):
        kind = event["type"]
        if kind == "status":
            status.update(label=event["text"] + "...", expanded=True)
        elif kind in ("plan", "gaps"):
            questions = "\n".join(f"{i}. {q}" for i, q in enumerate(event["questions"], start=1))
            title = "🧭 **Research plan**" if kind == "plan" else timeline_line(event)
            status.markdown(f"{title}\n\n{questions}")
        elif kind == "researching":
            status.update(label="Searching the web and reading pages...", expanded=True)
            status.markdown(f'🔬 Researching *{event["question"]}*')
        elif kind == "sources":
            sources = event["sources"]
            with sources_box.container():
                source_cards(sources)
        elif kind == "restart":
            report = event["text"]
        elif kind == "token":
            report += event["text"]
            report_box.markdown(link_citations(report, sources), unsafe_allow_html=True)
        elif kind == "done":
            result = event["result"]
        elif event.get("fatal"):
            status.update(label="Research failed", state="error")
            st.error(event["text"])
            return None
        elif line := timeline_line(event):
            status.markdown(line)

    status.update(label="Research complete", state="complete", expanded=False)
    sources_box.empty()
    report_box.empty()
    return result


def start_research(question: str, depth: str):
    st.session_state.pending = (question, depth)
    st.session_state.result = None


def pick(key: str, depth: str):
    """Runs when a pill is clicked: start that question, then clear the pill."""
    if st.session_state[key]:
        start_research(st.session_state[key], depth)
    st.session_state[key] = None


st.session_state.setdefault("result", None)
st.session_state.setdefault("pending", None)

with st.sidebar:
    st.markdown('<div class="brand">🔎 pyGuru <span>Research</span></div>', unsafe_allow_html=True)
    if st.button("New research", icon=":material/add:", use_container_width=True, type="primary"):
        st.session_state.result = None
        st.rerun()
    st.caption("HISTORY")
    for item in api.list_reports():
        label = ("🔬 " if item["depth"] == "deep" else "⚡ ") + item["question"][:42]
        if st.button(label, key=f"h{item['id']}", use_container_width=True):
            st.session_state.result = api.get_report(item["id"])
            st.rerun()

if st.session_state.pending:
    question, depth = st.session_state.pending
    st.session_state.pending = None
    st.session_state.result = run_research(question, depth)
    st.rerun()

if st.session_state.result:
    st.markdown(f'<h1 class="question">{st.session_state.result["question"]}</h1>', unsafe_allow_html=True)
    show_result(st.session_state.result)
else:
    st.markdown('<div class="hero"><h1>What do you want to <span>research</span>?</h1>'
                '<p>An AI agent plans, searches the web, reads the pages, checks the facts '
                'and writes you a report with sources.</p></div>', unsafe_allow_html=True)
    with st.form("ask", border=False):
        question = st.text_input("Question", placeholder="Ask anything...", label_visibility="collapsed")
        left, right = st.columns([3, 1])
        depth = left.segmented_control("Depth", ["⚡ Quick", "🔬 Deep"], default="⚡ Quick",
                                       label_visibility="collapsed")
        submitted = right.form_submit_button("Research →", type="primary", use_container_width=True)
    if submitted and len(question.strip()) >= 5:
        start_research(question.strip(), "deep" if depth == "🔬 Deep" else "quick")
        st.rerun()
    st.pills("Try one", EXAMPLES, label_visibility="collapsed", key="example", on_change=pick, args=("example", "quick"))
