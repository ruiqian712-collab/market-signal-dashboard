"""
S&P 500 universe.

Reads the bundled `constituents.csv` (Symbol, Company, Sector) that ships with
the app, so the full ~503-name index is always available with no network
dependency. Falls back to a live Wikipedia fetch, then a tiny static list, only
if the bundled file is missing.
"""

import os

import pandas as pd
import streamlit as st

_DIR = os.path.dirname(os.path.abspath(__file__))
_CSV = os.path.join(_DIR, "constituents.csv")
WIKI_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"

_FALLBACK = pd.DataFrame(
    [
        ("AAPL", "Apple Inc.", "Information Technology"),
        ("MSFT", "Microsoft Corp.", "Information Technology"),
        ("NVDA", "NVIDIA Corp.", "Information Technology"),
        ("AMZN", "Amazon.com Inc.", "Consumer Discretionary"),
        ("GOOGL", "Alphabet Inc.", "Communication Services"),
        ("JPM", "JPMorgan Chase & Co.", "Financials"),
        ("XOM", "Exxon Mobil Corp.", "Energy"),
        ("JNJ", "Johnson & Johnson", "Health Care"),
    ],
    columns=["Symbol", "Company", "Sector"],
)


@st.cache_data(ttl=24 * 3600)
def get_sp500() -> pd.DataFrame:
    """Return the full S&P 500 as columns: Symbol, Company, Sector."""
    # 1) Bundled CSV — the reliable primary source
    try:
        df = pd.read_csv(_CSV, dtype=str)
        df = df.dropna(subset=["Symbol"]).drop_duplicates("Symbol").reset_index(drop=True)
        if len(df) >= 400:
            return df[["Symbol", "Company", "Sector"]]
    except Exception:
        pass

    # 2) Live Wikipedia fetch as a backup
    try:
        table = pd.read_html(WIKI_URL)[0]
        df = pd.DataFrame({
            "Symbol": table["Symbol"].astype(str).str.upper().str.replace(".", "-", regex=False),
            "Company": table["Security"].astype(str),
            "Sector": table["GICS Sector"].astype(str),
        }).dropna().drop_duplicates("Symbol").reset_index(drop=True)
        if len(df) >= 400:
            return df
    except Exception:
        pass

    # 3) Last-resort tiny list
    return _FALLBACK.copy()
