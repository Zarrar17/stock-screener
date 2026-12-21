import os
import io
import datetime
import pytz
import requests
import yfinance as yf
import pandas as pd

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# 1. Price Drop Watchlist (Always checked)
TARGETS = {
    "DEEPA.NS": {"name": "Deepa Jewellers", "below": 170.0},
    "INTEGRIS.NS": {"name": "Integris Medtech", "below": 475.0}
}

# Fallback non-bank stocks if NSE server temporarily times out
FALLBACK_NON_BANK_STOCKS = [
    "RELIANCE.NS", "TCS.NS", "INFY.NS", "BHARTIARTL.NS", "ITC.NS",
    "LT.NS", "HCLTECH.NS", "SUNPHARMA.NS", "MARUTI.NS", "M&M.NS",
    "TITAN.NS", "ADANIPORTS.NS", "NTPC.NS", "ONGC.NS", "POWERGRID.NS",
    "HAL.NS", "BEL.NS", "TRENT.NS", "ZENTEC.NS", "CGPOWER.NS"
]

def get_nifty500_non_bank_tickers():
    """Fetches Nifty 500 from NSE and excludes all Banks & Financial Services stocks."""
    url = "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "text/csv,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
    }
    excluded_keywords = [
        "BANK", "FINANCE", "FINSERV", "FINANCIAL", "INSURANCE",
        "HOUSING", "CREDIT", "CAPITAL", "SECURITIES", "ASSET MANAGEMENT", "MUTHOOT", "MANAPPURAM"
    ]
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 200:
            df = pd.read_csv(io.StringIO(resp.text))
            # Filter out Financial Services industry
            df = df[~df["Industry"].astype(str).str.contains("Financial Services", case=False, na=False)]
            
            tickers = []
            for _, row in df.iterrows():
                sym = str(row["Symbol"]).strip()
                comp = str(row["Company Name"]).upper()
                if not sym or sym == "DUMMYHDLVR":
                    continue
                if any(word in comp for word in excluded_keywords):
                    continue
                tickers.append(f"{sym}.NS")
            
            print(f"Loaded {len(tickers)} non-bank Nifty 500 stocks.")
            return tickers
    except Exception as e:
        print("NSE CSV fetch failed, using fallback non-bank list:", e)
    return FALLBACK_NON_BANK_STOCKS

def send_telegram(message):
    url = "https://" + "api.telegram.org/bot" + BOT_TOKEN + "/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": message, "parse_mode": "Markdown"})

def check_1m_surge(ticker, df_1m, surge_1m_alerts):
    """Checks last 10 completed 1-minute candles for >=1.0% price move + >=3.0x volume."""
    df_1m = df_1m.dropna(subset=["Open", "Close", "Volume"]).copy()
    if len(df_1m) < 30:
        return

    df_1m.index = df_1m.index.tz_convert("Asia/Kolkata")
    recent_window = df_1m.iloc[-11:-1]
    baseline_vol = float(df_1m["Volume"].iloc[-41:-11].mean())
    if baseline_vol <= 0:
        return

    best_move = 0.0
    best_msg = None
    best_vol_ratio = 0.0

    for idx, row in recent_window.iterrows():
        o = float(row["Open"])
        c = float(row["Close"])
        v = float(row["Volume"])
        if o <= 0:
            continue

        pct_move = ((c - o) / o) * 100
        vol_ratio = v / baseline_vol

        if abs(pct_move) >= 1.0 and vol_ratio >= 3.0:
            if abs(pct_move) > abs(best_move):
                best_move = pct_move
                best_vol_ratio = vol_ratio
                candle_time = idx.strftime("%I:%M %p")
                direction = "⚡ 1m SURGE" if pct_move > 0 else "🔻 1m DUMP"
                best_msg = (
                    f"{direction}: *{ticker.replace('.NS', '')}* | ₹{c:.2f}\n"
                    f"1m Move: *{pct_move:+.2f}%* at {candle_time} | Vol: *{vol_ratio:.1f}x*"
                )

    if best_msg:
        surge_1m_alerts.append((best_vol_ratio, best_msg))

def check_15m_surge(ticker, df_15m, surge_15m_alerts):
    """Checks latest 15m candle for sudden volume & price surge OR high Time-of-Day RVOL surge."""
    df = df_15m.dropna(subset=["Open", "High", "Low", "Close", "Volume"]).copy()
    if len(df) < 30:
        return

    df.index = df.index.tz_convert("Asia/Kolkata")
    df["Date"] = df.index.date
    df["Time"] = df.index.time

    dates = sorted(df["Date"].unique())
    if len(dates) < 3:
        return

    today = dates[-1]
    today_df = df[df["Date"] == today].copy()
    if len(today_df) < 2:
        return

    curr_time = today_df["Time"].iloc[-1]
    if curr_time < datetime.time(9, 25) or curr_time > datetime.time(15, 15):
        return

    curr_open = float(today_df["Open"].iloc[-1])
    curr_price = float(today_df["Close"].iloc[-1])
    curr_candle_vol = float(today_df["Volume"].iloc[-1])
    day_open = float(today_df["Open"].iloc[0])

    # 1. Single 15m Candle Surge (>= 1.2% move in 15m + >= 3.0x recent candle volume)
    recent_vols = df["Volume"].iloc[-11:-1]
    avg_candle_vol = float(recent_vols.mean()) if len(recent_vols) > 0 else 0
    candle_vol_ratio = (curr_candle_vol / avg_candle_vol) if avg_candle_vol > 0 else 0
    candle_pct = ((curr_price - curr_open) / curr_open) * 100 if curr_open > 0 else 0

    # 2. Cumulative Day Volume & Price Surge (Time-of-Day RVOL >= 2.0x + >= 2.0% day move)
    cum_vol = float(today_df["Volume"].sum())
    past_vols = []
    for d in dates[-11:-1]:
        past_day = df[(df["Date"] == d) & (df["Time"] <= curr_time)]
        if not past_day.empty:
            past_vols.append(float(past_day["Volume"].sum()))

    avg_tod_vol = (sum(past_vols) / len(past_vols)) if past_vols else 0
    tod_rvol = (cum_vol / avg_tod_vol) if avg_tod_vol > 0 else 0
    day_pct = ((curr_price - day_open) / day_open) * 100 if day_open > 0 else 0

    if candle_vol_ratio >= 3.0 and abs(candle_pct) >= 1.2:
        direction = "🚀 15m SURGE" if candle_pct > 0 else "📉 15m DUMP"
        surge_15m_alerts.append((candle_vol_ratio,
            f"{direction}: *{ticker.replace('.NS', '')}* | ₹{curr_price:.2f}\n"
            f"15m Move: *{candle_pct:+.2f}%* (Day: {day_pct:+.2f}%) | 15m Vol: *{candle_vol_ratio:.1f}x*"
        ))
    elif tod_rvol >= 2.0 and abs(day_pct) >= 2.0:
        direction = "🔥 DAY VOLUME SURGE" if day_pct > 0 else "❄️ DAY VOLUME DUMP"
        surge_15m_alerts.append((tod_rvol,
            f"{direction}: *{ticker.replace('.NS', '')}* | ₹{curr_price:.2f}\n"
            f"Day Move: *{day_pct:+.2f}%* | Cumulative RVOL: *{tod_rvol:.1f}x*"
        ))

def run_screener():
    ist = pytz.timezone("Asia/Kolkata")
    now_ist = datetime.datetime.now(ist)
    print(f"Starting Non-Bank Nifty 500 Volume & Price Surge scan at {now_ist.strftime('%Y-%m-%d %H:%M:%S IST')}")

    target_alerts = []
    surge_1m_alerts = []
    surge_15m_alerts = []

    # 1. Check Price Drop Targets
    target_data = yf.download(list(TARGETS.keys()), period="5d", interval="15m", group_by="ticker", progress=False)
    for ticker, info in TARGETS.items():
        if ticker in target_data.columns.get_level_values(0):
            df = target_data[ticker].dropna(subset=["Close"])
            if not df.empty:
                curr_price = float(df["Close"].iloc[-1])
                if curr_price < info["below"]:
                    target_alerts.append(f"📉 *TARGET HIT - {info['name']}*: ₹{curr_price:.2f} (Below ₹{info['below']})")

    # 2. Scan Non-Bank Nifty 500 in batches of 100
    tickers = get_nifty500_non_bank_tickers()
    batch_size = 100
    for i in range(0, len(tickers), batch_size):
        batch = tickers[i:i + batch_size]

        # A. 1-Minute Volume + Price Surge (>=1% in 1m + >=3x vol)
        raw_1m = yf.download(batch, period="1d", interval="1m", group_by="ticker", progress=False, threads=True)
        if not raw_1m.empty:
            avail_1m = raw_1m.columns.get_level_values(0)
            for ticker in batch:
                if ticker in avail_1m:
                    check_1m_surge(ticker, raw_1m[ticker], surge_1m_alerts)

        # B. 15-Minute & Intraday Volume + Price Surge
        raw_15m = yf.download(batch, period="12d", interval="15m", group_by="ticker", progress=False, threads=True)
        if not raw_15m.empty:
            avail_15m = raw_15m.columns.get_level_values(0)
            for ticker in batch:
                if ticker in avail_15m:
                    check_15m_surge(ticker, raw_15m[ticker], surge_15m_alerts)

    # Sort by highest volume spike and keep top 7 each
    surge_1m_alerts.sort(key=lambda x: x[0], reverse=True)
    surge_15m_alerts.sort(key=lambda x: x[0], reverse=True)

    top_1m = [msg for _, msg in surge_1m_alerts[:7]]
    top_15m = [msg for _, msg in surge_15m_alerts[:7]]

    all_messages = target_alerts + top_1m + top_15m
    print(f"Total surge alerts: {len(all_messages)} (1m: {len(top_1m)}, 15m/Day: {len(top_15m)})")

    if all_messages:
        header = f"⚡ *Non-Bank Nifty 500 Surge Alert ({now_ist.strftime('%I:%M %p')})*\n\n"
        full_msg = header + "\n\n".join(all_messages)
        send_telegram(full_msg[:4000])

if __name__ == "__main__":
    run_screener()

