"""
Signal engine — quantitative + statistical + machine-learning only.

Deliberately uses NO retail technical indicators (no RSI, MACD, stochastics,
etc.). Every signal is one of:

  * Quantitative  — cross-sectional standardized factors (momentum, low-vol)
  * Statistical   — an OLS trend t-statistic and a short-term reversal factor
  * Machine learning — a logistic-regression probability of a positive forward
                       month, trained on the pooled historical factor panel.

These are combined into a single Composite score in roughly [-1, +1]:

    Bullish  if Composite >= +0.25
    Bearish  if Composite <= -0.25
    Neutral  otherwise

Everything is computed from adjusted monthly closing prices downloaded from
Yahoo Finance (up to ~20 years). Fundamentals are optional and best-effort.
"""

from datetime import datetime

import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf
from sklearn.linear_model import LogisticRegression

# Factor columns used everywhere (all quantitative / statistical)
FACTORS = ["Momentum", "Trend", "Reversal", "LowVol"]

BULLISH_CUTOFF = 0.25
BEARISH_CUTOFF = -0.25


# ----------------------------------------------------------------------
# 1. Price download (live, cached, batched)
# ----------------------------------------------------------------------
@st.cache_data(ttl=24 * 3600, show_spinner=False)
def download_prices(tickers, years=20, batch_size=100):
    """
    Download ~`years` of adjusted DAILY closing prices, then resample to
    month-end for the factor engine.

    Downloading daily means the most recent month-end bar reflects the latest
    trading day, so the signals update once per day. The long factor/ML history
    stays monthly (which is what the factors are designed for). Cached for a
    day; the sidebar Refresh button clears the cache to force a re-pull.

    Returns (monthly_prices, as_of) where `as_of` is the true last trading date.
    """
    start = f"{datetime.now().year - years}-01-01"
    frames = []
    for i in range(0, len(tickers), batch_size):
        batch = tickers[i : i + batch_size]
        try:
            data = yf.download(
                batch,
                start=start,
                interval="1d",
                auto_adjust=True,
                progress=False,
                threads=True,
            )
        except Exception:
            continue
        if data is None or data.empty:
            continue
        # With multiple tickers, columns are a MultiIndex (field, ticker).
        if isinstance(data.columns, pd.MultiIndex):
            close = data["Close"]
        else:
            close = data[["Close"]]
            close.columns = batch[:1]
        frames.append(close)

    if not frames:
        return pd.DataFrame(), None

    daily = pd.concat(frames, axis=1).dropna(how="all").sort_index()
    as_of = daily.index.max()

    # Resample to month-end last price. The current (incomplete) month takes the
    # most recent trading day's close, so it advances daily.
    monthly = daily.resample("ME").last().dropna(how="all")
    return monthly, as_of


# ----------------------------------------------------------------------
# 2. Statistical helper — OLS trend t-statistic
# ----------------------------------------------------------------------
def _ols_trend_t(log_prices: np.ndarray) -> float:
    """
    Fit log(price) = a + b * t by ordinary least squares and return the
    t-statistic of the slope b. A large positive t means a statistically
    strong upward trend; large negative means a strong downtrend.
    """
    n = len(log_prices)
    if n < 4 or np.any(~np.isfinite(log_prices)):
        return np.nan
    t = np.arange(n, dtype=float)
    t_mean = t.mean()
    y_mean = log_prices.mean()
    ss_t = ((t - t_mean) ** 2).sum()
    if ss_t == 0:
        return np.nan
    slope = ((t - t_mean) * (log_prices - y_mean)).sum() / ss_t
    intercept = y_mean - slope * t_mean
    resid = log_prices - (intercept + slope * t)
    dof = n - 2
    if dof <= 0:
        return np.nan
    sigma2 = (resid ** 2).sum() / dof
    se = np.sqrt(sigma2 / ss_t) if sigma2 > 0 else np.nan
    if se is None or not np.isfinite(se) or se == 0:
        return np.nan
    return slope / se


# ----------------------------------------------------------------------
# 3. Raw factor values for the latest month (per ticker)
# ----------------------------------------------------------------------
def _raw_factors_latest(prices: pd.DataFrame) -> pd.DataFrame:
    """Compute raw (un-standardized) factor values for every ticker."""
    rows = {}
    returns = prices.pct_change()
    for ticker in prices.columns:
        series = prices[ticker].dropna()
        if len(series) < 14:
            continue
        rets = series.pct_change().dropna()

        # 12-1 momentum: return from 12 months ago to 1 month ago
        mom = series.iloc[-2] / series.iloc[-13] - 1.0

        # Short-term reversal: negative of the last month's return
        reversal = -(series.iloc[-1] / series.iloc[-2] - 1.0)

        # Statistical trend strength over the last 12 months
        trend = _ols_trend_t(np.log(series.iloc[-12:].values))

        # Low-volatility factor: negative of annualized 12-month volatility
        vol = rets.iloc[-12:].std() * np.sqrt(12)
        low_vol = -vol if np.isfinite(vol) else np.nan

        rows[ticker] = {
            "Momentum": mom,
            "Trend": trend,
            "Reversal": reversal,
            "LowVol": low_vol,
            "Volatility": vol,
        }
    return pd.DataFrame.from_dict(rows, orient="index")


def _zscore(s: pd.Series) -> pd.Series:
    """Cross-sectional z-score, robust to all-NaN / zero-variance columns."""
    mean = s.mean()
    std = s.std()
    if not np.isfinite(std) or std == 0:
        return pd.Series(0.0, index=s.index)
    return (s - mean) / std


# ----------------------------------------------------------------------
# 4. Machine-learning probability of a positive forward month
# ----------------------------------------------------------------------
@st.cache_data(ttl=24 * 3600, show_spinner=False)
def _train_ml(prices: pd.DataFrame):
    """
    Train a logistic regression on the pooled historical factor panel.

    For each ticker and month we build the same factors used live, label it 1
    if the NEXT month's return was positive, and pool everything together. The
    fitted model gives P(up) for the current month. Purely statistical — it
    only sees price-derived factors, never technical indicators.
    """
    feats, labels = [], []
    for ticker in prices.columns:
        s = prices[ticker].dropna()
        if len(s) < 26:
            continue
        rets = s.pct_change()
        log_s = np.log(s)
        # Walk months, leaving one month ahead for the label
        for k in range(13, len(s) - 1):
            mom = s.iloc[k - 1] / s.iloc[k - 12] - 1.0
            reversal = -(s.iloc[k] / s.iloc[k - 1] - 1.0)
            trend = _ols_trend_t(log_s.iloc[k - 11 : k + 1].values)
            vol = rets.iloc[k - 11 : k + 1].std() * np.sqrt(12)
            low_vol = -vol if np.isfinite(vol) else np.nan
            fwd = s.iloc[k + 1] / s.iloc[k] - 1.0
            row = [mom, trend, reversal, low_vol]
            if not all(np.isfinite(row)) or not np.isfinite(fwd):
                continue
            feats.append(row)
            labels.append(1 if fwd > 0 else 0)

    if len(feats) < 200 or len(set(labels)) < 2:
        return None, None, None

    X = np.array(feats)
    y = np.array(labels)
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd[sd == 0] = 1.0
    Xs = (X - mu) / sd
    model = LogisticRegression(max_iter=1000)
    model.fit(Xs, y)
    return model, mu, sd


# ----------------------------------------------------------------------
# 5. Optional fundamentals (best-effort, slow — off by default)
# ----------------------------------------------------------------------
@st.cache_data(ttl=24 * 3600, show_spinner=False)
def fetch_fundamentals(tickers) -> pd.DataFrame:
    """
    Best-effort snapshot of a few balance-sheet / profitability ratios per
    ticker (ROE, profit margin, debt-to-equity, revenue growth). Slow because
    it needs one request per ticker; cached for a day. Missing values are left
    as NaN and treated as neutral downstream.
    """
    rows = {}
    for t in tickers:
        try:
            info = yf.Ticker(t).info
        except Exception:
            info = {}
        rows[t] = {
            "ROE": info.get("returnOnEquity"),
            "Margin": info.get("profitMargins"),
            "DebtEquity": info.get("debtToEquity"),
            "RevGrowth": info.get("revenueGrowth"),
        }
    return pd.DataFrame.from_dict(rows, orient="index")


def _fundamental_score(fund: pd.DataFrame) -> pd.Series:
    """Z-score fundamental ratios (debt is inverted) into one composite."""
    if fund is None or fund.empty:
        return pd.Series(dtype=float)
    parts = []
    for col, sign in [("ROE", 1), ("Margin", 1), ("RevGrowth", 1), ("DebtEquity", -1)]:
        if col in fund.columns:
            parts.append(sign * _zscore(fund[col].astype(float)))
    if not parts:
        return pd.Series(0.0, index=fund.index)
    return pd.concat(parts, axis=1).mean(axis=1)


# ----------------------------------------------------------------------
# 6. Assemble the full signal table
# ----------------------------------------------------------------------
def _reason(row) -> str:
    """One-line plain-language 'Why', from the strongest standardized factors."""
    labels = {
        "z_Momentum": ("strong 12-1 momentum", "weak momentum"),
        "z_Trend": ("significant upward OLS trend", "significant downtrend"),
        "z_Reversal": ("favorable short-term reversal", "adverse short-term reversal"),
        "z_LowVol": ("low volatility", "elevated volatility"),
        "z_Fundamental": ("solid fundamentals", "weak fundamentals"),
    }
    contribs = {k: row[k] for k in labels if k in row and np.isfinite(row[k])}
    if not contribs:
        return "Insufficient data"
    top = sorted(contribs.items(), key=lambda kv: abs(kv[1]), reverse=True)[:2]
    phrases = [labels[k][0] if v >= 0 else labels[k][1] for k, v in top]
    return " + ".join(p.capitalize() if i == 0 else p for i, p in enumerate(phrases))


def build_signals(universe: pd.DataFrame, prices: pd.DataFrame,
                  fundamentals: pd.DataFrame = None) -> pd.DataFrame:
    """
    Build the institutional signal table.

    Returns a DataFrame with company/sector metadata, each standardized factor,
    the ML P(up), the blended Composite score, and the Bullish/Neutral/Bearish
    Signal plus a short Why.
    """
    raw = _raw_factors_latest(prices)
    if raw.empty:
        return pd.DataFrame()

    # Cross-sectional z-scores for each quantitative / statistical factor
    z = pd.DataFrame(index=raw.index)
    for f in FACTORS:
        z["z_" + f] = _zscore(raw[f])

    # Optional fundamental factor
    if fundamentals is not None and not fundamentals.empty:
        fscore = _fundamental_score(fundamentals).reindex(raw.index)
        z["z_Fundamental"] = fscore.fillna(0.0)
        use_fundamental = True
    else:
        use_fundamental = False

    # ML probability of a positive forward month
    model, mu, sd = _train_ml(prices)
    if model is not None:
        Xnow = raw[FACTORS].to_numpy(dtype=float)
        Xnow = np.where(np.isfinite(Xnow), Xnow, np.nan)
        col_means = np.nanmean(Xnow, axis=0)
        inds = np.where(np.isnan(Xnow))
        Xnow[inds] = np.take(col_means, inds[1])
        Xs = (Xnow - mu) / sd
        p_up = model.predict_proba(Xs)[:, 1]
    else:
        p_up = np.full(len(raw), np.nan)
    z["ML_Pup"] = p_up

    # Composite: weighted blend of standardized factors + ML tilt.
    weights = {"z_Momentum": 0.30, "z_Trend": 0.25, "z_Reversal": 0.10, "z_LowVol": 0.10}
    if use_fundamental:
        weights["z_Fundamental"] = 0.25
    composite = sum(z[k] * w for k, w in weights.items())
    # ML tilt: map probability (0..1) to (-1..1) and add a modest weight
    ml_tilt = (z["ML_Pup"].fillna(0.5) - 0.5) * 2
    composite = composite + 0.20 * ml_tilt
    # Squash into a stable ~[-1, 1] range
    composite = np.tanh(composite)

    out = pd.DataFrame(index=raw.index)
    meta = universe.set_index("Symbol")
    out["Company"] = meta["Company"].reindex(raw.index)
    out["Sector"] = meta["Sector"].reindex(raw.index)
    out["Composite"] = composite.round(2)
    out["Momentum"] = raw["Momentum"].round(3)
    out["Trend_t"] = raw["Trend"].round(2)
    out["Reversal"] = raw["Reversal"].round(3)
    out["Volatility"] = raw["Volatility"].round(3)
    if use_fundamental:
        out["Fundamental"] = z["z_Fundamental"].round(2)
    out["ML_Pup"] = np.round(z["ML_Pup"], 2)

    def classify(c):
        if not np.isfinite(c):
            return "Neutral"
        if c >= BULLISH_CUTOFF:
            return "Bullish"
        if c <= BEARISH_CUTOFF:
            return "Bearish"
        return "Neutral"

    out["Signal"] = out["Composite"].apply(classify)

    zjoin = z.join(out[["Composite"]])
    out["Why"] = zjoin.apply(_reason, axis=1)

    out = out.reset_index().rename(columns={"index": "Ticker"})
    out = out.sort_values("Composite", ascending=False).reset_index(drop=True)
    return out
