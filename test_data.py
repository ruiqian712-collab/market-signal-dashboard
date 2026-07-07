"""
Temporary test script — checks whether yfinance can download data.
Run with:  python test_data.py

Safe to delete once the connection is confirmed. Does not touch app.py.
"""

import yfinance as yf

TICKER = "AAPL"
PERIOD = "6mo"

print(f"Trying to download {PERIOD} of data for {TICKER}...\n")

try:
    history = yf.Ticker(TICKER).history(period=PERIOD)

    if history.empty:
        print("❌ Connection worked but no data came back. Check the ticker symbol.")
    else:
        print("✅ Success! Data downloaded.\n")
        print(f"Rows returned : {len(history)}")
        print(f"Columns       : {list(history.columns)}\n")
        print("Last 3 rows (Close / High / Low / Volume):")
        print(history[["Close", "High", "Low", "Volume"]].tail(3))

except Exception as error:
    print("❌ Something went wrong while downloading data.")
    print(f"Error: {error}")
    print("\nCheck your internet connection and that yfinance is installed.")
