# SignalDesk — S&P 500 Institutional Signal Terminal

**🔗 Live app: [market-signal-dashboard.streamlit.app](https://market-signal-dashboard-unfou9xw9adbfdatdm73jx.streamlit.app/)**

An end-of-day research terminal covering the **full S&P 500**. Every signal is
built from **quantitative, statistical, and machine-learning** factors computed
from up to **20 years** of adjusted monthly prices — with **no retail technical
indicators** (no RSI, MACD, stochastics, or chart patterns).

> ⚠️ **Disclaimer:** Educational research tool only. **Not investment advice.**
> Data may be delayed or inaccurate.

---

## Signals (no technical indicators)

- **12-1 Momentum** *(quantitative)* — return from 12 to 1 months ago.
- **OLS Trend t-statistic** *(statistical)* — t-stat of a log-price vs. time regression.
- **1-Month Reversal** *(statistical)* — short-horizon mean reversion.
- **Low-Volatility** *(quantitative)* — inverse of annualized volatility.
- **Fundamental** *(quantitative, optional)* — z-scored ROE, margin, growth, leverage.
- **ML P(up)** *(machine learning)* — logistic regression probability of a positive next month.

Factors are z-scored cross-sectionally, blended into a **Composite** score in
roughly −1…+1, then classified: **Bullish ≥ +0.25**, **Bearish ≤ −0.25**, else
**Neutral**. Full details on the in-app **Methodology** page.

## Pages

- **Market Overview** — coverage and bullish/neutral/bearish counts, signal breakdown by sector, composite-score distribution.
- **Signal Table** — every stock with its factors, ML P(up), composite, signal, and a plain-language "Why", filterable by signal/sector/search.
- **Methodology** — exact factor definitions, the composite formula, the signal rule, and limitations.

## Tech Stack

Streamlit · yfinance · pandas · numpy · scikit-learn · plotly

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy

Push to GitHub and deploy on [Streamlit Community Cloud](https://share.streamlit.io)
(main file `app.py`).

## Notes & limitations

- **Data loads live** from Yahoo Finance and is cached; the first load of the
  full index can take a minute (and occasionally hits rate limits).
- Fundamentals are a **recent snapshot**, not 20 years of history.
- The ML model is a **simple, transparent logistic regression**, not a tuned,
  formally backtested production model.
- Prices are **monthly** to keep the live download feasible.

## Project structure

```
dashboard/
├── app.py                 # UI: Overview, Signal Table, Methodology
├── signals.py             # Factor + composite + ML signal engine
├── sp500.py               # S&P 500 constituents (Wikipedia + fallback)
├── requirements.txt
├── .streamlit/config.toml # Dark institutional theme
└── README.md
```
