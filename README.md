# Market Signal Dashboard

A simple, beginner-friendly financial market dashboard built with **Streamlit** and **Yahoo Finance** data. Enter one or more stock tickers and view key stats, price charts with moving averages, and a normalized multi-ticker performance comparison.

> ⚠️ **Disclaimer:** This project is for educational purposes only. It does **not** provide financial or trading advice. Data may be delayed or inaccurate.

---

## Features

- **Ticker input** — enter one or more tickers, comma-separated (e.g. `AAPL, MSFT, NVDA`)
- **Selectable time range** — 1M / 6M / 1Y
- **Key stats per ticker** — current price, daily % change, day high/low, volume, 52-week range
- **Price chart** — closing price with 20-day and 50-day simple moving averages
- **Multi-ticker comparison** — all tickers rebased to 100 for fair performance comparison

---

## Tech Stack

- [Streamlit](https://streamlit.io/) — UI and app framework
- [yfinance](https://pypi.org/project/yfinance/) — Yahoo Finance market data
- [pandas](https://pandas.pydata.org/) — data handling

No database, no login, no backend framework — just one Python file.

---

## Getting Started (Local)

1. **Clone the repository**

   ```bash
   git clone https://github.com/<your-username>/market-signal-dashboard.git
   cd market-signal-dashboard
   ```

2. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

3. **Run the app**

   ```bash
   streamlit run app.py
   ```

4. Open the local URL shown in your terminal (usually `http://localhost:8501`).

---

## Deployment (Streamlit Community Cloud)

1. Push `app.py` and `requirements.txt` to a **public GitHub repository**.
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Click **New app**, select your repo, branch, and `app.py`.
4. Deploy — you'll get a shareable public dashboard link. Every push auto-redeploys.

---

## Project Structure

```
market-signal-dashboard/
├── app.py             # Main Streamlit application
├── requirements.txt   # Python dependencies
└── README.md          # This file
```

---

## Requirements

```
streamlit
yfinance
pandas
```

---

## Roadmap / Out of Scope (v1)

Intentionally excluded to keep the first version minimal:

- ❌ Polymarket or prediction-market data
- ❌ Trading signals or financial advice
- ❌ User accounts / login
- ❌ Database
- ❌ React / FastAPI

Possible future additions: additional indicators (RSI, MACD), CSV export, and interactive Plotly charts.

---

## License

For educational use. Add a license of your choice (e.g. MIT) before publishing.
