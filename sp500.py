"""
S&P 500 universe.

Provides the list of S&P 500 constituents with company name and GICS sector.
Primary source is Wikipedia (fetched live and cached); if that fails, a small
static fallback keeps the app running.
"""

import pandas as pd
import streamlit as st

WIKI_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"

# Minimal fallback used only if the live fetch fails (keeps the app usable).
_FALLBACK = pd.DataFrame(
    [
        ("AAPL", "Apple Inc.", "Information Technology"),
        ("MSFT", "Microsoft Corp.", "Information Technology"),
        ("NVDA", "NVIDIA Corp.", "Information Technology"),
        ("AMZN", "Amazon.com Inc.", "Consumer Discretionary"),
        ("GOOGL", "Alphabet Inc.", "Communication Services"),
        ("META", "Meta Platforms Inc.", "Communication Services"),
        ("JPM", "JPMorgan Chase & Co.", "Financials"),
        ("XOM", "Exxon Mobil Corp.", "Energy"),
        ("JNJ", "Johnson & Johnson", "Health Care"),
        ("PG", "Procter & Gamble Co.", "Consumer Staples"),
    ],
    columns=["Symbol", "Company", "Sector"],
)


@st.cache_data(ttl=24 * 3600)  # refresh once a day
def get_sp500() -> pd.DataFrame:
    """
    Return a DataFrame with columns: Symbol, Company, Sector.

    Covers the full S&P 500 when the Wikipedia fetch succeeds.
    """
    try:
        tables = pd.read_html(WIKI_URL)
        table = tables[0]
        df = pd.DataFrame(
            {
                "Symbol": table["Symbol"].astype(str).str.upper().str.replace(".", "-", regex=False),
                "Company": table["Security"].astype(str),
                "Sector": table["GICS Sector"].astype(str),
            }
        )
        df = df.dropna().drop_duplicates(subset="Symbol").reset_index(drop=True)
        if len(df) < 400:  # sanity check — expect ~500
            return _FALLBACK.copy()
        return df
    except Exception:
        return _FALLBACK.copy()
