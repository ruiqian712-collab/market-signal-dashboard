"""
SignalDesk — S&P 500 Institutional Signal Terminal
====================================================
An end-of-day research view over the S&P 500. Signals are built from
QUANTITATIVE, STATISTICAL and MACHINE-LEARNING factors only — deliberately no
retail technical indicators (no RSI, MACD, stochastics, etc.).

Data: adjusted monthly closes from Yahoo Finance (up to ~20 years), fetched
live and cached. See the Methodology page for exact definitions.

Disclaimer: educational research tool only. Not investment advice.
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from sp500 import get_sp500
from signals import (
    BEARISH_CUTOFF,
    BULLISH_CUTOFF,
    build_signals,
    download_prices,
    fetch_fundamentals,
)

st.set_page_config(page_title="SignalDesk — S&P 500 Signal Terminal",
                   page_icon="📡", layout="wide")

# ----------------------------------------------------------------------
# Styling to match an institutional terminal look
# ----------------------------------------------------------------------
st.markdown(
    """
    <style>
      .block-container {padding-top: 2rem; padding-bottom: 2rem;}
      div[data-testid="stMetric"] {
          background: #161f2e; border: 1px solid #23304a;
          border-radius: 10px; padding: 14px 16px;
      }
      .tag {display:inline-block; padding:3px 10px; border-radius:6px;
            font-weight:600; font-size:0.85rem;}
      .bull {background:#123021; color:#3fb950; border:1px solid #204d32;}
      .bear {background:#3a1618; color:#f85149; border:1px solid #5c2226;}
      .neu  {background:#23304a; color:#9fb0c9; border:1px solid #2f3f5e;}
      .desk-title {font-size:1.6rem; font-weight:800; letter-spacing:.5px;}
      .desk-sub {color:#8ba0bd; font-size:0.9rem; margin-top:-6px;}
      .badge-quant {color:#f0b429; font-weight:600;}

      .ribbon {display:flex; flex-wrap:wrap; gap:22px; align-items:center;
               color:#9fb0c9; font-size:0.92rem; padding:6px 2px 2px;}
      .ribbon .lead {color:#58a6ff; font-weight:700; letter-spacing:.5px;}

      .kpi {background:#161f2e; border:1px solid #23304a; border-radius:12px;
            padding:16px 18px; height:118px;}
      .kpi-label {color:#9fb0c9; font-size:0.95rem; font-weight:600;}
      .kpi-value {font-size:2.3rem; font-weight:800; line-height:1.15; margin-top:6px;}
      .kpi-sub {color:#8ba0bd; font-size:0.82rem; margin-top:2px;}
      .warnbar {background:#2a2410; border:1px solid #5c4a12; color:#f0b429;
                border-radius:8px; padding:8px 14px; font-weight:600; font-size:0.9rem;}
    </style>
    """,
    unsafe_allow_html=True,
)

BULL_COLOR = "#3fb950"
BEAR_COLOR = "#f85149"
NEU_COLOR = "#7d8ea8"


# ----------------------------------------------------------------------
# Sidebar — navigation and controls
# ----------------------------------------------------------------------
st.sidebar.markdown('<div class="desk-title">📡 SignalDesk</div>', unsafe_allow_html=True)
st.sidebar.markdown('<div class="desk-sub">S&P 500 Institutional Signal Terminal</div>',
                    unsafe_allow_html=True)
st.sidebar.markdown("---")

page = st.sidebar.radio(
    "Navigate",
    ["Market Overview", "Signal Table", "Methodology"],
    label_visibility="collapsed",
)

st.sidebar.markdown("---")
years = st.sidebar.slider("History (years)", min_value=10, max_value=25, value=20)
include_fundamentals = st.sidebar.checkbox(
    "Include fundamentals (slower)", value=False,
    help="Fetches balance-sheet ratios per company — one request each, so the "
         "first load is slow. Cached for a day afterwards.",
)
if st.sidebar.button("🔄 Refresh data now", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

st.sidebar.markdown("---")
st.sidebar.caption("Data refreshes automatically once per day (end-of-day). "
                   "Use Refresh to force a re-pull.")
st.sidebar.caption("Quantitative + Statistical + ML only. "
                   "No RSI · No MACD · No retail technical indicators.")
st.sidebar.caption("Educational research tool — not investment advice.")


# ----------------------------------------------------------------------
# Load universe + build signals (cached downstream)
# ----------------------------------------------------------------------
@st.cache_data(ttl=12 * 3600, show_spinner=False)
def load_signal_table(years: int, include_fundamentals: bool):
    universe = get_sp500()
    tickers = universe["Symbol"].tolist()
    prices, as_of = download_prices(tickers, years=years)
    if prices.empty:
        return universe, pd.DataFrame(), len(universe), None
    fundamentals = fetch_fundamentals(tickers) if include_fundamentals else None
    table = build_signals(universe, prices, fundamentals)
    return universe, table, len(universe), as_of


with st.spinner("Loading S&P 500 prices and computing signals… "
                "(first run can take a minute)"):
    universe, table, universe_n, as_of = load_signal_table(years, include_fundamentals)

if table.empty:
    st.error("Could not load price data right now. Yahoo Finance may be rate-"
             "limiting; please reload in a moment.")
    st.stop()

covered = len(table)
n_bull = int((table["Signal"] == "Bullish").sum())
n_bear = int((table["Signal"] == "Bearish").sum())
n_neu = int((table["Signal"] == "Neutral").sum())


def signal_tag(sig: str) -> str:
    cls = {"Bullish": "bull", "Bearish": "bear", "Neutral": "neu"}[sig]
    return f'<span class="tag {cls}">{sig}</span>'


# ======================================================================
# PAGE 1 — MARKET OVERVIEW
# ======================================================================
if page == "Market Overview":
    as_of_str = as_of.strftime("%b %d, %Y") if as_of is not None else "—"
    quality = round(covered / universe_n * 100) if universe_n else 0
    pct_bull = n_bull / covered * 100 if covered else 0
    pct_neu = n_neu / covered * 100 if covered else 0
    pct_bear = n_bear / covered * 100 if covered else 0

    # --- Status ribbon ---
    st.markdown(
        f'<div class="ribbon">'
        f'<span class="lead">RESEARCH · END-OF-DAY</span>'
        f'<span>✓ Data coverage {covered} / {universe_n}</span>'
        f'<span>🕒 History {years} years</span>'
        f'<span>📅 As of {as_of_str}</span>'
        f'<span>💚 Model health</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # --- KPI cards ---
    def kpi(col, label, value, sub, color="#e6edf3"):
        col.markdown(
            f'<div class="kpi"><div class="kpi-label">{label}</div>'
            f'<div class="kpi-value" style="color:{color}">{value}</div>'
            f'<div class="kpi-sub">{sub}</div></div>',
            unsafe_allow_html=True,
        )

    k = st.columns(5)
    kpi(k[0], "Stocks covered", f"{covered}", "S&P 500 universe")
    kpi(k[1], "Bullish", f"{n_bull}", f"{pct_bull:.1f}% of universe", BULL_COLOR)
    kpi(k[2], "Neutral", f"{n_neu}", f"{pct_neu:.1f}% of universe", NEU_COLOR)
    kpi(k[3], "Bearish", f"{n_bear}", f"{pct_bear:.1f}% of universe", BEAR_COLOR)
    kpi(k[4], "Data quality", f"{quality}%", "Excellent" if quality >= 95 else "Partial",
        "#58a6ff")

    st.markdown("")
    left, right = st.columns(2)

    # --- Signal breakdown by sector (stacked horizontal bars) ---
    with left:
        st.subheader("Signal breakdown by sector")
        by_sector = (
            table.groupby(["Sector", "Signal"]).size().unstack(fill_value=0)
        )
        for col in ["Bullish", "Neutral", "Bearish"]:
            if col not in by_sector.columns:
                by_sector[col] = 0
        pct = by_sector[["Bullish", "Neutral", "Bearish"]].div(
            by_sector[["Bullish", "Neutral", "Bearish"]].sum(axis=1), axis=0
        ) * 100
        pct = pct.sort_values("Bullish", ascending=True)

        fig = go.Figure()
        for name, color in [("Bullish", BULL_COLOR), ("Neutral", NEU_COLOR),
                            ("Bearish", BEAR_COLOR)]:
            fig.add_bar(y=pct.index, x=pct[name], name=name, orientation="h",
                        marker_color=color)
        fig.update_layout(
            barmode="stack", height=430, template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=10, r=10, t=10, b=10),
            legend=dict(orientation="h", y=1.08),
            xaxis_title="% of sector",
        )
        st.plotly_chart(fig, use_container_width=True)

    # --- Composite score distribution ---
    with right:
        st.subheader("Composite score distribution")
        fig2 = go.Figure()
        fig2.add_histogram(x=table["Composite"], nbinsx=40, marker_color="#58a6ff")
        fig2.add_vline(x=BULLISH_CUTOFF, line_dash="dash", line_color=BULL_COLOR)
        fig2.add_vline(x=BEARISH_CUTOFF, line_dash="dash", line_color=BEAR_COLOR)
        fig2.update_layout(
            height=430, template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=10, r=10, t=10, b=10),
            xaxis_title="Composite score", yaxis_title="Number of stocks",
        )
        st.plotly_chart(fig2, use_container_width=True)

    rule_l, rule_r = st.columns([3, 2])
    rule_l.markdown(
        f"⚖️ **Bullish ≥ {BULLISH_CUTOFF:+}** · **Bearish ≤ {BEARISH_CUTOFF:+}** · "
        f"Quantitative + Statistical + ML only"
    )
    rule_r.markdown(
        '<div class="warnbar">⚠️ No RSI · No MACD · No retail technical indicators</div>',
        unsafe_allow_html=True,
    )


# ======================================================================
# PAGE 2 — SIGNAL TABLE
# ======================================================================
elif page == "Signal Table":
    st.subheader("Institutional Signal Table")
    tl, tr = st.columns([3, 2])
    tl.caption("Bullish ≥ +0.25 · Bearish ≤ −0.25 · Quantitative + Statistical + ML only")
    tr.markdown(
        '<div class="warnbar">⚠️ No RSI · No MACD · No retail technical indicators</div>',
        unsafe_allow_html=True,
    )

    f1, f2, f3 = st.columns([1.5, 2, 1.5])
    sig_filter = f1.multiselect("Signal", ["Bullish", "Neutral", "Bearish"],
                                default=["Bullish", "Neutral", "Bearish"])
    sectors = sorted(table["Sector"].dropna().unique().tolist())
    sec_filter = f2.multiselect("Sector", sectors, default=sectors)
    search = f3.text_input("Search ticker / company", "")

    view = table[table["Signal"].isin(sig_filter) & table["Sector"].isin(sec_filter)]
    if search.strip():
        s = search.strip().upper()
        view = view[view["Ticker"].str.contains(s) |
                    view["Company"].str.upper().str.contains(s)]

    st.caption(f"Showing {len(view)} of {covered} stocks")

    display_cols = ["Ticker", "Company", "Sector", "Signal", "Composite",
                    "Momentum", "Trend_t", "Reversal", "Volatility"]
    if "Fundamental" in view.columns:
        display_cols.append("Fundamental")
    display_cols += ["ML_Pup", "Why"]

    styled = view[display_cols].rename(columns={
        "Trend_t": "OLS Trend t", "ML_Pup": "ML P(up)", "Momentum": "12-1 Mom",
    })

    def color_signal(val):
        c = {"Bullish": BULL_COLOR, "Bearish": BEAR_COLOR, "Neutral": NEU_COLOR}.get(val, "")
        return f"color: {c}; font-weight: 700"

    def color_num(val):
        try:
            v = float(val)
        except (ValueError, TypeError):
            return ""
        if v > 0:
            return f"color: {BULL_COLOR}"
        if v < 0:
            return f"color: {BEAR_COLOR}"
        return ""

    num_cols = [c for c in ["Composite", "12-1 Mom", "OLS Trend t", "Reversal"] if c in styled.columns]
    styler = (styled.style
              .map(color_signal, subset=["Signal"])
              .map(color_num, subset=num_cols))
    st.dataframe(styler, hide_index=True, use_container_width=True, height=560)


# ======================================================================
# PAGE 3 — METHODOLOGY
# ======================================================================
elif page == "Methodology":
    st.subheader("Methodology — how Bullish vs Bearish is defined")

    st.markdown(f"""
Every signal is derived from **quantitative, statistical, or machine-learning**
factors computed from up to {years} years of adjusted monthly closing prices.
We deliberately use **no retail technical indicators** — no RSI, MACD,
stochastics, or chart patterns — because those are oscillator-based tools aimed
at short-horizon retail traders, not cross-sectional institutional research.

### The factors

- **12-1 Momentum** *(quantitative)* — total return from 12 months ago to 1
  month ago. The classic academic momentum factor; the most recent month is
  skipped to avoid short-term reversal contamination.
- **OLS Trend t-statistic** *(statistical)* — we regress log-price on time over
  the last 12 months and report the **t-statistic of the slope**. This measures
  how *statistically reliable* a trend is, not just its size.
- **1-Month Reversal** *(statistical)* — the negative of last month's return,
  capturing the well-documented short-horizon mean-reversion effect.
- **Low-Volatility** *(quantitative)* — the negative of annualized 12-month
  volatility; lower-risk names score higher, consistent with the low-vol anomaly.
- **Fundamental** *(quantitative, optional)* — a z-scored blend of ROE, profit
  margin, revenue growth, and (inverted) debt-to-equity, when enabled.
- **ML P(up)** *(machine learning)* — a logistic regression trained on the
  pooled historical panel of the factors above, predicting the probability that
  next month's return is positive. It sees only these price-derived factors.

### From factors to a Composite score

Each factor is **standardized cross-sectionally** (z-scored across all S&P 500
names each period), then blended with fixed weights and a modest tilt from the
ML probability. The result is squashed with `tanh` into a stable range of
roughly **−1 to +1**.

### Signal rule

| Composite score | Signal |
|---|---|
| ≥ **{BULLISH_CUTOFF:+}** | 🟢 Bullish |
| between the cutoffs | ⚪ Neutral |
| ≤ **{BEARISH_CUTOFF:+}** | 🔴 Bearish |

A positive composite means the stock ranks favorably on the blended factor set
relative to the rest of the index; negative means unfavorably. The **Why**
column names the two standardized factors contributing most to each score.

### Limitations (read this)

- Fundamentals from the free data source are a **recent snapshot**, not 20 years
  of history, so the fundamental factor is shallow when enabled.
- The ML model is a **simple, transparent logistic regression**, not a tuned or
  formally backtested production model.
- Prices are downloaded **daily** and resampled to month-end, so the newest bar
  refreshes each trading day; the factors themselves remain **monthly-horizon**.
  Data is end-of-day, **not real-time/intraday**, and refreshes about once a day.
- This is an **educational research tool, not investment advice.**
""")

st.markdown("---")
st.caption("SignalDesk · Data: Yahoo Finance (adjusted monthly closes) · "
           "Quantitative + Statistical + ML only · Educational use, not investment advice.")
