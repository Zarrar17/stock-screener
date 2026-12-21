import os
import io
import datetime
import pytz
import requests
import yfinance as yf
import pandas as pd

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# 1. Price Drop Watchlist (Always checked alongside Non-Bank Nifty 500)
TARGETS = {
    "DEEPA.NS": {"name": "Deepa Jewellers", "below": 170.0},
    "INTEGRIS.NS": {"name": "Integris Medtech", "below": 475.0}
}

# Fallback non-bank stocks if NSE CSV server is temporarily unreachable
FALLBACK_NON_BANK_STOCKS = [
    "RELIANCE.NS", "TCS.NS", "INFY.NS", "BHARTIARTL.NS", "ITC.NS",
    "LT.NS", "HCLTECH.NS", "SUNPHARMA.NS", "MARUTI.NS", "M&M.NS",
    "TITAN.NS", "ADANIPORTS.NS", "NTPC.NS", "ONGC.NS", "POWERGRID.NS",
    "HAL.NS", "BEL.NS", "TRENT.NS", "ZENTEC.NS", "CGPOWER.NS"
]

def get_nifty500_non_bank_tickers():
    """Fetches official Nifty 500 from NSE and excludes all Banks & Financial Services stocks."""
    url = "https://nseindia.com"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "text/csv,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
    }
    excluded_keywords = [
        "BANK", "FINANCE", "FINSERV", "FINANCIAL", "INSURANCE",
        "HOUSING", "CREDIT", "CAPITAL", "SECURITIES", "ASSET MANAGEMENT",
        "MUTHOOT", "MANAPPURAM", "INVESTMENT", "HOLDINGS"
    ]
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 200:
            df = pd.read_csv(io.StringIO(resp.text))
            if "Industry" in df.columns:
                df = df[~df["Industry"].astype(str).str.contains("Financial Services", case=False, na=False)]

            tickers = []
            for _, row in df.iterrows():
                sym = str(row["Symbol"]).strip()
                comp = str(row.get("Company Name", "")).upper()
                if not sym or sym == "DUMMYHDLVR":
                    continue
                if any(word in comp for word in excluded_keywords):
                    continue
                tickers.append(f"{sym}.NS")

            print(f"Loaded {len(tickers)} non-bank/non-financial Nifty 500 stocks.")
            return tickers
    except Exception as e:
        print("NSE CSV fetch failed, using fallback non-bank list:", e)
    return FALLBACK_NON_BANK_STOCKS

def send_telegram(message):
    url = "https://" + "api.telegram.org/bot" + BOT_TOKEN + "/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": message, "parse_mode": "Markdown"})

def detect_smc(df):
    """Detects recent 15m Fair Value Gaps (FVG) and Order Block (OB) retests."""
    if len(df) < 15:
        return None, None

    # 1. Fair Value Gap (FVG)
    c1_high, c1_low = float(df["High"].iloc[-4]), float(df["Low"].iloc[-4])
    c3_high, c3_low = float(df["High"].iloc[-2]), float(df["Low"].iloc[-2])
    curr_close = float(df["Close"].iloc[-1])

    fvg_signal = None
    if c3_low > c1_high and curr_close >= c3_low:
        fvg_signal = f"Bullish FVG (₹{c1_high:.2f}–₹{c3_low:.2f})"
    elif c3_high < c1_low and curr_close <= c3_high:
        fvg_signal = f"Bearish FVG (₹{c3_high:.2f}–₹{c1_low:.2f})"

    # 2. Order Block (OB)
    ob_signal = None
    curr_low = float(df["Low"].iloc[-1])
    curr_high = float(df["High"].iloc[-1])
    curr_open = float(df["Open"].iloc[-1])

    for i in range(len(df) - 12, len(df) - 3):
        o, h, l, c = float(df["Open"].iloc[i]), float(df["High"].iloc[i]), float(df["Low"].iloc[i]), float(df["Close"].iloc[i])
        next_c = float(df["Close"].iloc[i + 1])
        next_o = float(df["Open"].iloc[i + 1])
        body = abs(next_c - next_o)
        ob_range = max(h - l, 0.01)

        if c < o and next_c > next_o and body > (1.5 * ob_range):
            if curr_low <= h and curr_close >= l and curr_close > curr_open:
                ob_signal = f"Bullish OB Bounce (₹{l:.2f}–₹{h:.2f})"
        elif c > o and next_c < next_o and body > (1.5 * ob_range):
            if curr_high >= l and curr_close <= h and curr_close < curr_open:
                ob_signal = f"Bearish OB Reject (₹{l:.2f}–₹{h:.2f})"

    return fvg_signal, ob_signal

def analyze_ticker(ticker, df, alerts):
    df = df.dropna(subset=["Open", "High", "Low", "Close", "Volume"]).copy()
    if len(df) < 50:
        return

    df.index = df.index.tz_convert("Asia/Kolkata")
    df["Date"] = df.index.date
    df["Time"] = df.index.time

    dates = sorted(df["Date"].unique())
    if len(dates) < 3:
        return

    today = dates[-1]
    yesterday = dates[-2]
    today_df = df[df["Date"] == today].copy()
    yest_df = df[df["Date"] == yesterday]

    if len(today_df) < 4 or yest_df.empty:
        return

    curr_time = today_df["Time"].iloc[-1]
    # Active intraday window: 9:30 AM to 2:30 PM IST
    if curr_time < datetime.time(9, 30) or curr_time > datetime.time(14, 30):
        return

    # Intraday VWAP
    tp = (today_df["High"] + today_df["Low"] + today_df["Close"]) / 3
    cum_vol = today_df["Volume"].sum()
    if cum_vol == 0:
        return
    vwap = float((tp * today_df["Volume"]).sum() / cum_vol)

    # Previous Day Camarilla Levels
    prev_h = float(yest_df["High"].max())
    prev_l = float(yest_df["Low"].min())
    prev_c = float(yest_df["Close"].iloc[-1])
    rng = prev_h - prev_l

    cam_r3 = prev_c + (rng * 1.1 / 4)
    cam_r4 = prev_c + (rng * 1.1 / 2)
    cam_s3 = prev_c - (rng * 1.1 / 4)
    cam_s4 = prev_c - (rng * 1.1 / 2)

    # First 15-min Opening Range
    orb_high = float(today_df["High"].iloc[0])
    orb_low = float(today_df["Low"].iloc[0])
    curr_price = float(today_df["Close"].iloc[-1])

    # Time-of-Day Relative Volume (RVOL)
    past_vols = []
    for d in dates[-11:-1]:
        past_day = df[(df["Date"] == d) & (df["Time"] <= curr_time)]
        if not past_day.empty:
            past_vols.append(float(past_day["Volume"].sum()))

    if not past_vols or sum(past_vols) == 0:
        return

    avg_tod_vol = sum(past_vols) / len(past_vols)
    rvol = float(cum_vol) / avg_tod_vol

    # Detect Fair Value Gap & Order Block on recent 15m candles
    fvg_sig, ob_sig = detect_smc(df.tail(20))

    # Signal Logic: RVOL >= 1.8x + VWAP + (ORB/Camarilla OR FVG/OB)
    if rvol >= 1.8:
        bull_structure = (curr_price > orb_high and curr_price > cam_r3)
        bull_smc = (fvg_sig and "Bullish" in fvg_sig) or (ob_sig and "Bullish" in ob_sig)

        bear_structure = (curr_price < orb_low and curr_price < cam_s3)
        bear_smc = (fvg_sig and "Bearish" in fvg_sig) or (ob_sig and "Bearish" in ob_sig)

        if curr_price > vwap and (bull_structure or bull_smc):
            tags = []
            if bull_structure:
                level = "R4" if curr_price > cam_r4 else "R3"
                tags.append(f"ORB (₹{orb_high:.2f}) & Cam {level} (₹{cam_r3:.2f})")
            if fvg_sig and "Bullish" in fvg_sig:
                tags.append(fvg_sig)
            if ob_sig and "Bullish" in ob_sig:
                tags.append(ob_sig)
            alerts.append((rvol,
                f"🚀 *BUY: {ticker.replace('.NS', '')}* | ₹{curr_price:.2f} (RVOL: *{rvol:.1f}x*)\n"
                f"VWAP: ₹{vwap:.2f} | {' + '.join(tags)}"
            ))

        elif curr_price < vwap and (bear_structure or bear_smc):
            tags = []
            if bear_structure:
                level = "S4" if curr_price < cam_s4 else "S3"
                tags.append(f"ORB (₹{orb_low:.2f}) & Cam {level} (₹{cam_s3:.2f})")
            if fvg_sig and "Bearish" in fvg_sig:
                tags.append(fvg_sig)
            if ob_sig and "Bearish" in ob_sig:
                tags.append(ob_sig)
            alerts.append((rvol,
                f"🔻 *SELL: {ticker.replace('.NS', '')}* | ₹{curr_price:.2f} (RVOL: *{rvol:.1f}x*)\n"
                f"VWAP: ₹{vwap:.2f} | {' + '.join(tags)}"
            ))

def run_screener():
    ist = pytz.timezone("Asia/Kolkata")
    now_ist = datetime.datetime.now(ist)
    print(f"Starting Non-Bank Nifty 500 Smart-Money scan at {now_ist.strftime('%Y-%m-%d %H:%M:%S IST')}")

    target_alerts = []
    intraday_alerts = []

    # 1. Check Price Drop Targets
    target_data = yf.download(list(TARGETS.keys()), period="5d", interval="15m", group_by="ticker", progress=False)
    for ticker, info in TARGETS.items():
        if ticker in target_data.columns.get_level_values(0):
            df = target_data[ticker].dropna(subset=["Close"])
            if not df.empty:
                curr_price = float(df["Close"].iloc[-1])
                if curr_price < info["below"]:
                    target_alerts.append(f"📉 *TARGET HIT - {info['name']}*: ₹{curr_price:.2f} (Below ₹{info['below']})")

    # 2. Scan Non-Bank Nifty 500 in 2 fast batches
    tickers = get_nifty500_non_bank_tickers()
    batch_size = 210
    for i in range(0, len(tickers), batch_size):
        batch = tickers[i:i + batch_size]
        raw_data = yf.download(batch, period="12d", interval="15m", group_by="ticker", progress=False, threads=True)
        if raw_data.empty:
            continue
        available_tickers = raw_data.columns.get_level_values(0)
        for ticker in batch:
            if ticker in available_tickers:
                analyze_ticker(ticker, raw_data[ticker], intraday_alerts)

    # Sort by highest RVOL first and keep top 10
    intraday_alerts.sort(key=lambda x: x[0], reverse=True)
    top_intraday = [msg for _, msg in intraday_alerts[:10]]

    all_messages = target_alerts + top_intraday
    print(f"Total alerts triggered: {len(all_messages)}")

    if all_messages:
        header = f"⚡ *Non-Bank Nifty 500 SMC Alert ({now_ist.strftime('%I:%M %p')})*\n\n"
        full_msg = header + "\n\n".join(all_messages)
        send_telegram(full_msg[:4000])

if __name__ == "__main__":
    run_screener()
