"""Look and feel: one palette, one font, one chart style for every page."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PALETTE = ["#F5A524", "#2DD4BF", "#60A5FA", "#E36B3A", "#A78BFA", "#F472B6", "#A3E635"]
CARD, BORDER, MUTED, TEXT = "#161A22", "#262B36", "#9AA3B2", "#E8E6E3"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap');
html, body, [class*="css"], .stMarkdown, p, li, input, textarea, button { font-family: 'Inter', sans-serif !important; }
code, pre, .stCode * { font-family: 'JetBrains Mono', monospace !important; }
.block-container { padding-top: 3rem; max-width: 1180px; }
div[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 18px !important; background: #161A22; border-color: #262B36 !important; }
.kcard { background: #161A22; border: 1px solid #262B36; border-radius: 18px; padding: 16px 18px 4px 18px; }
.kval { font-size: 30px; font-weight: 800; letter-spacing: -0.02em; }
.qcard button { text-align:left !important; justify-content:flex-start !important; padding: 14px 18px !important; border-radius: 16px !important; min-height: 64px; }
h1, h2, h3 { letter-spacing: -0.02em; }
.brand { display:flex; align-items:center; gap:14px; margin-bottom: 4px; }
.brand .logo { width:46px; height:46px; border-radius:14px; display:grid; place-items:center; font-size:26px;
  background: linear-gradient(135deg, #F5A524, #E36B3A); box-shadow: 0 8px 30px rgba(245,165,36,.25); }
.brand .name { font-size: 28px; font-weight: 800; }
.brand .name span { color: #F5A524; }
.tagline { color: #9AA3B2; margin: 0 0 22px 60px; font-size: 15px; }
.card { background: #161A22; border: 1px solid #262B36; border-radius: 18px; padding: 18px 22px; margin: 10px 0; }
.insight { font-size: 19px; line-height: 1.55; font-weight: 500; }
.insight b, .insight strong { color: #F5A524; }
.label { text-transform: uppercase; letter-spacing: .08em; font-size: 11px; font-weight: 700; color: #9AA3B2; margin-bottom: 6px; }
.step { display:flex; gap:10px; align-items:flex-start; padding: 5px 0; color: #C9CED8; font-size: 14px; }
.step .dot { width: 22px; height: 22px; border-radius: 50%; display:grid; place-items:center; font-size: 12px; flex: none; }
.dot.table { background: rgba(96,165,250,.15); color:#60A5FA; } .dot.values { background: rgba(167,139,250,.15); color:#A78BFA; }
.dot.sql { background: rgba(245,165,36,.15); color:#F5A524; } .dot.error { background: rgba(227,107,58,.18); color:#E36B3A; }
.pill { display:inline-block; padding: 3px 10px; border-radius: 999px; background:#1F2430; border:1px solid #2E3441;
  color:#C9CED8; font-size: 12px; margin-right: 6px; }
.hero { background: radial-gradient(1200px 300px at 0% 0%, rgba(245,165,36,.16), transparent 60%), #161A22;
  border: 1px solid #3A3222; border-radius: 22px; padding: 26px 28px; margin: 14px 0; }
.hero h2 { margin: 0 0 8px 0; font-size: 26px; }
.cause { border-left: 4px solid #F5A524; padding: 10px 16px; background: rgba(245,165,36,.07); border-radius: 0 12px 12px 0; margin: 14px 0; }
.kpi { font-size: 54px; font-weight: 800; color: #F5A524; line-height: 1.1; }
div[data-testid="stChatMessage"] { background: transparent; }
.stButton button { border-radius: 999px; border: 1px solid #2E3441; background: #1A1F29; }
.stButton button:hover { border-color: #F5A524; color: #F5A524; }
</style>
"""


def setup(title: str = "DataChai") -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def brand(tagline: str) -> None:
    st.markdown(f'<div class="brand"><div class="logo">☕</div><div class="name">Data<span>Chai</span></div></div>'
                f'<div class="tagline">{tagline}</div>', unsafe_allow_html=True)


STEP_ICON = {"describe_table": ("table", "▦"), "column_values": ("values", "≡"), "run_sql": ("sql", "▶"), "error": ("error", "!")}


def step_html(event: dict) -> str:
    cls, icon = STEP_ICON.get(event.get("tool", ""), ("sql", "•"))
    return f'<div class="step"><div class="dot {cls}">{icon}</div><div>{event["text"]}</div></div>'


def money_like(col: str) -> bool:
    return any(w in col.lower() for w in ("revenue", "amount", "value", "aov", "spend", "profit", "sales", "gmv", "cac", "discount"))


def figure(chart: dict, columns: list[str], rows: list[list], height: int = 380):
    """a Plotly figure in the house style, or None for number/table charts"""
    df = pd.DataFrame(rows, columns=columns)
    kind, x, y, color = chart.get("kind"), chart.get("x"), chart.get("y"), chart.get("color")
    if kind in ("number", "table") or x not in df.columns or y not in df.columns or df.empty:
        return None   # also when edited SQL no longer has the chart's columns: show the table instead
    if kind == "line":
        fig = px.line(df, x=x, y=y, color=color, markers=True, color_discrete_sequence=PALETTE)
        fig.update_traces(line=dict(width=3), marker=dict(size=7))
        if not color:
            fig.update_traces(fill="tozeroy", fillcolor="rgba(245,165,36,0.10)")
    elif kind == "pie":
        fig = px.pie(df, names=x, values=y, hole=0.58, color_discrete_sequence=PALETTE)
        fig.update_traces(textinfo="percent+label", textfont_size=13, marker=dict(line=dict(color="#0E1015", width=3)))
    else:
        fig = px.bar(df, x=x, y=y, color=color, color_discrete_sequence=PALETTE, barmode="group")
        fig.update_traces(marker_line_width=0, marker_cornerradius=8)
    fig.update_layout(
        height=height, margin=dict(l=8, r=8, t=10, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=TEXT, size=13), legend=dict(orientation="h", y=-0.18, title=None),
        hoverlabel=dict(bgcolor=CARD, bordercolor=BORDER, font_family="Inter"),
    )
    fig.update_xaxes(showgrid=False, title=None, linecolor=BORDER)
    fig.update_yaxes(gridcolor="#1F2430", zeroline=False, title=None,
                     tickprefix="₹" if money_like(y) else "", separatethousands=True)
    return fig


def show_result(chart: dict, columns: list[str], rows: list[list], key: str, height: int = 380) -> None:
    fig = figure(chart, columns, rows, height)
    if fig is not None:
        st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})
    elif chart.get("kind") == "number" and rows:
        col = chart.get("y") if chart.get("y") in columns else columns[0]
        val = rows[0][columns.index(col)]
        txt = f"₹{val:,.0f}" if isinstance(val, (int, float)) and money_like(col) else (f"{val:,}" if isinstance(val, (int, float)) else str(val))
        st.markdown(f'<div class="kpi">{txt}</div><div class="label">{col.replace("_", " ")}</div>', unsafe_allow_html=True)
    else:
        st.dataframe(pd.DataFrame(rows, columns=columns), width="stretch", hide_index=True)


def kpi_card(title: str, value, series: list, color: str, key: str) -> None:
    """a number with a tiny trend line under it"""
    if "rate" in title.lower():
        txt = f"{value}%"
    elif "revenue" in title.lower():
        txt = f"₹{value / 1e5:,.1f} L"
    else:
        txt = f"{value:,}"
    box = st.container(border=True)
    box.markdown(f'<div class="label">{title}</div><div class="kval">{txt}</div>', unsafe_allow_html=True)
    fig = go.Figure(go.Scatter(y=series, mode="lines", line=dict(color=color, width=2.5, shape="spline"),
                               fill="tozeroy"))
    r, g, b = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
    fig.update_traces(fillcolor=f"rgba({r},{g},{b},0.12)")
    fig.update_layout(height=70, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      xaxis=dict(visible=False), yaxis=dict(visible=False), showlegend=False)
    box.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False, "staticPlot": True})
