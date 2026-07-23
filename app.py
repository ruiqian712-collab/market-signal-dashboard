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
st.sidebar.markdown("---")
st.sidebar.caption("Quantitative + Statistical + ML only. "
                   "No RSI · No MACD · No retail technical indicators.")
st.sidebar.caption("Educational research tool — not investment advice.")


# ----------------------------------------------------------------------
# Load universe + build signals (cached downstream)
# ----------------------------------------------------------------------
@st.cache_data(ttl=6 * 3600, show_spinner=False)
def load_signal_table(years: int, include_fundamentals: bool):
    universe = get_sp500()
    tickers = universe["Symbol"].tolist()
    prices = download_prices(tickers, years=years)
    if prices.empty:
        return universe, pd.DataFrame(), 0
    fundamentals = fetch_fundamentals(tickers) if include_fundamentals else None
    table = build_signals(universe, prices, fundamentals)
    return universe, table, len(universe)


with st.spinner("Loading S&P 500 prices and computing signals… "
                "(first run can take a minute)"):
    universe, table, universe_n = load_signal_table(years, include_fundamentals)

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
    top = st.columns([3, 1, 1, 1])
    top[0].markdown(
        f"**RESEARCH · END-OF-DAY**  \nData coverage {covered} / {universe_n}  ·  "
        f"History {years} years"
    )
    top[1].markdown(f"**Bullish**\n\n<span style='color:{BULL_COLOR};font-size:1.6rem;"
                    f"font-weight:800'>{n_bull}</span>", unsafe_allow_html=True)
    top[2].markdown(f"**Neutral**\n\n<span style='color:{NEU_COLOR};font-size:1.6rem;"
                    f"font-weight:800'>{n_neu}</span>", unsafe_allow_html=True)
    top[3].markdown(f"**Bearish**\n\n<span style='color:{BEAR_COLOR};font-size:1.6rem;"
                    f"font-weight:800'>{n_bear}</span>", unsafe_allow_html=True)

    st.markdown("---")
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

    st.info(f"**Signal rule:** Bullish if Composite ≥ {BULLISH_CUTOFF:+}, "
            f"Bearish if Composite ≤ {BEARISH_CUTOFF:+}, else Neutral.  "
            f"Built from quantitative + statistical + ML factors only — "
            f"no RSI, no MACD, no retail technical indicators.")


# ======================================================================
# PAGE 2 — SIGNAL TABLE
# ======================================================================
elif page == "Signal Table":
    st.subheader("Institutional Signal Table")
    st.caption("Bullish ≥ +0.25 · Bearish ≤ −0.25 · Quantitative + Statistical + ML only")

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
- Prices are **monthly** to keep the live download feasible; intraday and daily
  effects are not captured.
- This is an **educational research tool, not investment advice.**
""")

st.markdown("---")
st.caption("SignalDesk · Data: Yahoo Finance (adjusted monthly closes) · "
           "Quantitative + Statistical + ML only · Educational use, not investment advice.")
