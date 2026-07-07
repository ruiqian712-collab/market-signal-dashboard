"""
Market Signal Dashboard
A minimal, beginner-friendly financial dashboard built with Streamlit + Yahoo Finance.

Run locally:  streamlit run app.py

Disclaimer: For educational purposes only. Not financial advice.
"""

import streamlit as st
import yfinance as yf
import pandas as pd
from datetime import datetime

# ----------------------------------------------------------------------
# Page setup
# ----------------------------------------------------------------------
st.set_page_config(
    page_title="Market Signal Dashboard",
    page_icon="📈",
    layout="wide",
)

st.title("📈 Market Signal Dashboard")
st.caption("Educational use only — not financial advice. Data from Yahoo Finance.")

# These placeholders sit near the top and are filled in after the data loads.
status_placeholder = st.empty()
overview_container = st.container()

# ----------------------------------------------------------------------
# Sidebar controls
# ----------------------------------------------------------------------
st.sidebar.header("⚙️ Controls")

tickers_raw = st.sidebar.text_input(
    "Stock tickers (comma-separated)",
    value="AAPL, MSFT, NVDA",
)

period = st.sidebar.selectbox(
    "Time range",
    options=["1mo", "6mo", "1y"],
    index=2,
    format_func=lambda p: {"1mo": "1 Month", "6mo": "6 Months", "1y": "1 Year"}[p],
)

show_signal = st.sidebar.checkbox("Show per-ticker signal banner", value=True)

st.sidebar.markdown("---")
st.sidebar.caption(
    "Data from Yahoo Finance, cached for 10 minutes. "
    "Educational use only — not financial advice."
)

# Clean up the ticker list: split on commas, strip spaces, uppercase, drop blanks
tickers = [t.strip().upper() for t in tickers_raw.split(",") if t.strip()]


# ----------------------------------------------------------------------
# Data fetching (cached so repeated inputs are fast)
# ----------------------------------------------------------------------
@st.cache_data(ttl=600)  # cache for 10 minutes
def load_history(ticker: str, period: str) -> pd.DataFrame:
    """
    Return historical price data for a single ticker.

    Always returns a DataFrame (empty if the ticker is invalid, the download
    fails, or Yahoo returns nothing). Flattens multi-index columns so the rest
    of the app can rely on plain 'Close', 'High', 'Low', 'Volume' names.
    """
    try:
        data = yf.Ticker(ticker).history(period=period)
    except Exception:
        # Network error, bad symbol, or any yfinance failure -> treat as no data
        return pd.DataFrame()

    if data is None or data.empty:
        return pd.DataFrame()

    # yfinance can return multi-index columns (e.g. ('Close', 'AAPL')).
    # Keep only the price-field level so column names stay simple.
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = data.columns.get_level_values(0)

    return data


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def format_price(value) -> str:
    """Format a number as a price string, or 'N/A' if missing."""
    if value is None or pd.isna(value):
        return "N/A"
    return f"${value:,.2f}"


def compute_signal(history: pd.DataFrame):
    """
    Return a simple trend signal based on the 20-day vs 50-day moving average.

    MA20 above MA50 -> "Bullish" (recent trend is up)
    MA20 below MA50 -> "Bearish" (recent trend is down)
    Not enough data -> "Neutral"

    This is a descriptive technical indicator only, NOT financial advice.
    """
    closes = history["Close"]
    ma20 = closes.rolling(window=20).mean().iloc[-1]
    ma50 = closes.rolling(window=50).mean().iloc[-1]

    if pd.isna(ma20) or pd.isna(ma50):
        return "Neutral", "Not enough data for a full 20/50-day signal.", "info"
    if ma20 > ma50:
        return "🟢 Bullish", "20-day average is above the 50-day average (upward trend).", "success"
    return "🔴 Bearish", "20-day average is below the 50-day average (downward trend).", "warning"


# ----------------------------------------------------------------------
# Indicator calculations (all from real Close / Volume data)
# ----------------------------------------------------------------------
def compute_rsi(close, period=14):
    """Relative Strength Index (0-100). Returns None if not enough data."""
    if len(close) <= period:
        return None
    delta = close.diff()
    gain = delta.clip(lower=0)          # keep only up-moves
    loss = -delta.clip(upper=0)         # keep only down-moves (as positive numbers)
    avg_gain = gain.rolling(window=period).mean().iloc[-1]
    avg_loss = loss.rolling(window=period).mean().iloc[-1]
    if pd.isna(avg_gain) or pd.isna(avg_loss):
        return None
    if avg_loss == 0:
        return 100.0                    # only gains -> maximum RSI
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def compute_momentum(close, window=10):
    """Percentage price change over the last `window` days. None if too short."""
    if len(close) <= window:
        return None
    return (close.iloc[-1] / close.iloc[-1 - window] - 1) * 100


def compute_volatility(close):
    """Annualized volatility (%) from daily returns. None if too short."""
    daily = close.pct_change().dropna()
    if len(daily) < 2:
        return None
    return daily.std() * (252 ** 0.5) * 100


def compute_volume_signal(volume):
    """Compare latest volume to its recent average -> High / Normal / Low."""
    latest = volume.iloc[-1]
    if pd.isna(latest):
        return "N/A"
    window = 20 if len(volume) >= 20 else len(volume)
    avg = volume.tail(window).mean()
    if pd.isna(avg) or avg == 0:
        return "N/A"
    ratio = latest / avg
    if ratio > 1.2:
        return "🔺 High"
    if ratio < 0.8:
        return "🔻 Low"
    return "▪️ Normal"


def build_signal_row(ticker, history):
    """
    Build one table row of indicators for a ticker.

    Five directional indicators (Trend, Price vs MA50, RSI, Momentum, Daily
    Return) each cast a bullish or bearish vote. Volume and Volatility are
    shown for context only and do NOT vote. The overall Signal is a simple
    tally of the votes. Descriptive only — not trading advice.
    """
    close = history["Close"]
    volume = history["Volume"]
    row = {"Ticker": ticker}
    bull = 0
    bear = 0

    ma20 = close.rolling(window=20).mean().iloc[-1]
    ma50 = close.rolling(window=50).mean().iloc[-1]

    # Trend (MA20 vs MA50)
    if pd.isna(ma20) or pd.isna(ma50):
        row["Trend"] = "N/A"
    elif ma20 > ma50:
        row["Trend"] = "🟢 Bullish"; bull += 1
    else:
        row["Trend"] = "🔴 Bearish"; bear += 1

    # Price vs MA50
    if pd.isna(ma50):
        row["Price vs MA50"] = "N/A"
    elif close.iloc[-1] > ma50:
        row["Price vs MA50"] = "🟢 Above"; bull += 1
    else:
        row["Price vs MA50"] = "🔴 Below"; bear += 1

    # RSI (14)
    rsi = compute_rsi(close)
    if rsi is None or pd.isna(rsi):
        row["RSI (14)"] = "N/A"
    elif rsi < 30:
        row["RSI (14)"] = f"🟢 {rsi:.0f} (oversold)"; bull += 1
    elif rsi > 70:
        row["RSI (14)"] = f"🔴 {rsi:.0f} (overbought)"; bear += 1
    else:
        row["RSI (14)"] = f"⚪ {rsi:.0f}"

    # Momentum (10-day)
    mom = compute_momentum(close)
    if mom is None or pd.isna(mom):
        row["Momentum (10d)"] = "N/A"
    elif mom > 0:
        row["Momentum (10d)"] = f"🟢 +{mom:.1f}%"; bull += 1
    else:
        row["Momentum (10d)"] = f"🔴 {mom:.1f}%"; bear += 1

    # Daily return
    daily = close.pct_change().iloc[-1] * 100
    if pd.isna(daily):
        row["Daily Return"] = "N/A"
    elif daily > 0:
        row["Daily Return"] = f"🟢 +{daily:.2f}%"; bull += 1
    else:
        row["Daily Return"] = f"🔴 {daily:.2f}%"; bear += 1

    # Volume signal (context only, no vote)
    row["Volume"] = compute_volume_signal(volume)

    # Annualized volatility (context only, no vote)
    vol = compute_volatility(close)
    row["Volatility (ann.)"] = "N/A" if vol is None or pd.isna(vol) else f"{vol:.0f}%"

    # Overall signal = simple tally of the directional votes
    total = bull + bear
    if total == 0:
        row["Signal"] = "⚪ Mixed/Neutral"
    elif bull > bear:
        row["Signal"] = f"🟢 Leaning bullish ({bull}/{total})"
    elif bear > bull:
        row["Signal"] = f"🔴 Leaning bearish ({bear}/{total})"
    else:
        row["Signal"] = f"⚪ Mixed/Neutral ({bull}-{bear})"

    return row


def render_ticker_detail(ticker, history):
    """Render the metrics, signal banner and charts for one ticker (inside a tab)."""
    close_prices = history["Close"]

    # --- Summary metrics (row 1: price / volume stats) ---
    latest_close = close_prices.iloc[-1]
    prev_close = close_prices.iloc[-2] if len(history) > 1 else latest_close
    daily_change_pct = ((latest_close - prev_close) / prev_close * 100) if prev_close else 0

    day_high = history["High"].iloc[-1]
    day_low = history["Low"].iloc[-1]
    latest_volume = history["Volume"].iloc[-1]
    avg_volume = history["Volume"].mean()
    period_high = history["High"].max()
    period_low = history["Low"].min()

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Price", format_price(latest_close), f"{daily_change_pct:.2f}%")
    c2.metric("Day High", format_price(day_high))
    c3.metric("Day Low", format_price(day_low))
    c4.metric(
        "Volume",
        f"{int(latest_volume):,}" if not pd.isna(latest_volume) else "N/A",
        help=f"Average over period: {int(avg_volume):,}" if not pd.isna(avg_volume) else None,
    )
    c5.metric(
        "Range (period)",
        f"{format_price(period_low)} - {format_price(period_high)}",
    )

    # --- Summary metrics (row 2: indicators) ---
    rsi_value = compute_rsi(close_prices)
    momentum_value = compute_momentum(close_prices)
    volatility_value = compute_volatility(close_prices)

    m1, m2, m3 = st.columns(3)
    m1.metric(
        "RSI (14)",
        f"{rsi_value:.0f}" if rsi_value is not None and not pd.isna(rsi_value) else "N/A",
    )
    m2.metric(
        "Momentum (10d)",
        f"{momentum_value:+.1f}%" if momentum_value is not None and not pd.isna(momentum_value) else "N/A",
    )
    m3.metric(
        "Volatility (ann.)",
        f"{volatility_value:.0f}%" if volatility_value is not None and not pd.isna(volatility_value) else "N/A",
    )

    # --- Trend signal banner ---
    if show_signal:
        signal_label, signal_desc, signal_style = compute_signal(history)
        if signal_style == "success":
            st.success(f"**Signal: {signal_label}** — {signal_desc}")
        elif signal_style == "warning":
            st.warning(f"**Signal: {signal_label}** — {signal_desc}")
        else:
            st.info(f"**Signal: {signal_label}** — {signal_desc}")

    # --- Charts, grouped in sub-tabs to save vertical space ---
    price_tab, volume_tab, return_tab = st.tabs(["Price", "Volume", "Daily Return"])

    with price_tab:
        chart_df = pd.DataFrame({"Close": close_prices})
        chart_df["MA 20"] = close_prices.rolling(window=20).mean()
        chart_df["MA 50"] = close_prices.rolling(window=50).mean()
        st.line_chart(chart_df)

    with volume_tab:
        st.bar_chart(history["Volume"])

    with return_tab:
        st.line_chart(close_prices.pct_change() * 100)


# ======================================================================
# STEP 1 — Load data for every ticker (loading is separated from display)
# ======================================================================
valid_history = {}
failed_tickers = []
required_columns = {"Close", "High", "Low", "Volume"}

for ticker in tickers:
    history = load_history(ticker, period)
    if history.empty or not required_columns.issubset(history.columns):
        failed_tickers.append(ticker)
        continue
    valid_history[ticker] = history


# ======================================================================
# STEP 2 — Data status line (fills the placeholder near the top)
# ======================================================================
if tickers:
    updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    status_placeholder.info(
        f"📡 **Data status:** {len(valid_history)} of {len(tickers)} tickers loaded  •  "
        f"Source: Yahoo Finance  •  Last updated: {updated}"
    )
else:
    st.info("👈 Enter one or more tickers in the sidebar to get started.")

if failed_tickers:
    st.warning(
        "Couldn't load: " + ", ".join(failed_tickers) + ". Check the symbols and try again."
    )


# ======================================================================
# STEP 3 — Overview: signal table + comparison (the at-a-glance view)
# ======================================================================
if valid_history:
    with overview_container:
        st.subheader("📊 Signal Table")
        st.caption(
            "Descriptive technical indicators only — not trading advice. "
            "Volume and volatility are context only and do not affect the overall signal."
        )
        signal_rows = [build_signal_row(t, h) for t, h in valid_history.items()]
        st.dataframe(pd.DataFrame(signal_rows), hide_index=True, use_container_width=True)

        if len(valid_history) > 1:
            st.markdown("**Performance comparison** — each line starts at 100 for fair comparison")
            comparison = pd.DataFrame()
            for t, h in valid_history.items():
                closes = h["Close"]
                comparison[t] = closes / closes.iloc[0] * 100
            st.line_chart(comparison)


# ======================================================================
# STEP 4 — Per-ticker details, one tab each (no more endless scrolling)
# ======================================================================
if valid_history:
    st.markdown("---")
    st.subheader("🔎 Ticker details")
    detail_tabs = st.tabs(list(valid_history.keys()))
    for detail_tab, (ticker, history) in zip(detail_tabs, valid_history.items()):
        with detail_tab:
            render_ticker_detail(ticker, history)


# ======================================================================
# Planned features (collapsed so they stay out of the way)
# ======================================================================
st.markdown("---")
with st.expander("🧪 Coming soon"):
    st.write("- 📊 More indicators (MACD, Bollinger Bands)")
    st.write("- 📰 Latest news headlines per ticker")
    st.write("- ⭐ Save a personal watchlist")
    st.write("- ⬇️ Export the displayed data as CSV")

st.caption("Data source: Yahoo Finance via yfinance. Educational use only — not financial advice.")
