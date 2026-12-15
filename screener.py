import os
import requests
import yfinance as yf
import pandas as pd

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# Sample NSE watchlist (add as many .NS tickers as you want)
TICKERS = [
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS",
    "SBIN.NS", "BHARTIARTL.NS", "ITC.NS", "LT.NS", "AXISBANK.NS"
]

def send_telegram(message):
    url = "https://" + "api.telegram.org/bot" + BOT_TOKEN + "/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": message, "parse_mode": "Markdown"})

def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def run_screener():
    matches = []
    for ticker in TICKERS:
        df = yf.download(ticker, period="1mo", interval="1d", progress=False)
        if df.empty or len(df) < 15:
            continue
        
        close = df["Close"].squeeze()
        volume = df["Volume"].squeeze()
        
        current_price = float(close.iloc[-1])
        current_rsi = float(calculate_rsi(close).iloc[-1])
        avg_vol = float(volume.iloc[-10:-1].mean())
        curr_vol = float(volume.iloc[-1])
        vol_ratio = curr_vol / avg_vol if avg_vol > 0 else 0

        # YOUR SCREENING CONDITION
        if current_rsi > 60 and vol_ratio > 1.5:
            matches.append(f"• *{ticker.replace('.NS', '')}*: ₹{current_price:.2f} | RSI: {current_rsi:.1f} | Vol: {vol_ratio:.1f}x")

    if matches:
        alert_text = "🚨 *NSE Stock Screener Alert*\n\n" + "\n".join(matches)
        send_telegram(alert_text)
            else:
        send_telegram("✅ Test successful! Your NSE Stock Screener is connected.")

if __name__ == "__main__":
    run_screener()
