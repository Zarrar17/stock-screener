import os
import io
import datetime
import pytz
import requests
import yfinance as yf
import pandas as pd

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# 1. Price Drop Watchlist
TARGETS = {
    "DEEPA.NS": {"name": "Deepa Jewellers", "below": 170.0},
    "INTEGRIS.NS": {"name": "Integris Medtech", "below": 475.0}
}

FALLBACK_NON_BANK_STOCKS = [
    "RELIANCE.NS", "TCS.NS", "INFY.NS", "BHARTIARTL.NS", "ITC.NS",
    "LT.NS", "HCLTECH.NS", "SUNPHARMA.NS", "MARUTI.NS", "M&M.NS",
    "TITAN.NS", "ADANIPORTS.NS", "NTPC.NS", "ONGC.NS", "POWERGRID.NS",
    "HAL.NS", "BEL.NS", "TRENT.NS", "ZENTEC.NS", "CGPOWER.NS"
]

def get_nifty500_non_bank_tickers():
    urls = [
        "https://nseindia.com",
        "https://niftyindices.com"
    ]
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "text/csv,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
    }
    excluded_keywords = [
        "BANK", "FINANCE", "FINSERV", "FINANCIAL", "INSURANCE",
        "HOUSING", "CREDIT", "CAPITAL", "SECURITIES", "ASSET MANAGEMENT",
        "MUTHOOT", "MANAPPURAM", "INVESTMENT", "HOLDINGS"
    ]
    for url in urls:
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200 and "Symbol" in resp.text:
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

                if len(tickers) > 50:
                    return tickers
        except Exception:
            pass
    return FALLBACK_NON_BANK_STOCKS

def send_telegram(message):
    url = "https://" + "api.telegram.org/bot" + BOT_TOKEN + "/sendMessage"
    resp = requests.post(url, json={"chat_id": CHAT_ID, "text": message, "parse_mode": "Markdown"})
    print("Telegram status:", resp.status_code, resp.text)

def detect_smc(df):
    if len(df) < 15:
        return None, None

    c1_high, c1_low = float(df["High"].iloc[-4]), float(df["Low"].iloc[-4])
    c3_high, c3_low = float(df["High"].iloc[-2]), float(df["Low"].iloc[-2])
    curr_close = float(df["Close"].iloc[-1])

    fvg_signal = None
    if c3_low > c1_high and curr_close >= c3_low:
        fvg_signal = f"Bullish FVG (₹{c1_high:.2f}–₹{c3_low:.2f})"
    elif c3_high < c1_low and curr_close <= c3_high:
        fvg_signal = f"Bearish FVG (₹{c3_high:.2f}–₹{c1_low:.2f})"

    ob_signal = None
    curr_low = float(df["Low"].iloc[-1])
    curr_high = float(df["High"].iloc[-1])
    curr_open = float(df["Open"].iloc[-1])

    for i in range(len(df) - 10, len(df) - 3):
        o, h, l, c = float(df["Open"].iloc[i]), float(df["High"].iloc[i]), float(df["Low"].iloc[i]), float(df["Close"].iloc[i])
        next_c = float(df["Close"].iloc[i + 1])
        next_o = float(df["Open"].iloc[i + 1])
        body = abs(next_c - next_o)
        ob_range = max(h - l, 0.01)

        if c < o and next_c > next_o and body > (1.5 * ob_range):
            if curr_low <= h and curr_close >= l and curr_close > curr_open:
                ob_signal = f"Bullish OB (₹{l:.2f}–₹{h:.2f})"
        elif c > o and next_c < next_o and body > (1.5 * ob_range):
            if curr_high >= l and curr_close <= h and curr_close < curr_open:
                ob_signal = f"Bearish OB (₹{l:.2f}–₹{h:.2f})"

    return fvg_signal, ob_signal

def analyze_ticker(ticker, df, alerts, top_rvol_tracker):
    df = df.dropna(subset=["Open", "High", "Low", "Close", "Volume"])
    if len(df) < 35:
        return

    idx_ist = df.index.tz_convert("Asia/Kolkata")
    dates = idx_ist.date
    times = idx_ist.time

    unique_dates = sorted(set(dates))
    if len(unique_dates) < 3:
        return

    today = unique_dates[-1]
    yesterday = unique_dates[-2]

    today_df = df[dates == today]
    yest_df = df[dates == yesterday]

    if len(today_df) < 2 or yest_df.empty:
        return

    curr_time = times[dates == today][-1]

    # Intraday VWAP
    tp = (today_df["High"] + today_df["Low"] + today_df["Close"]) / 3
    cum_vol = float(today_df["Volume"].sum())
    if cum_vol == 0:
        return
    vwap = float((tp * today_df["Volume"]).sum() / cum_vol)

    # Time-of-Day RVOL
    past_vols = []
    for d in unique_dates[-5:-1]:
        d_mask = (dates == d) & (times <= curr_time)
        v_sum = float(df.loc[d_mask, "Volume"].sum())
        if v_sum > 0:
            past_vols.append(v_sum)

    if not past_vols:
        return

    rvol = cum_vol / (sum(past_vols) / len(past_vols))
    curr_price = float(today_df["Close"].iloc[-1])
    top_rvol_tracker.append((rvol, ticker.replace(".NS", ""), curr_price))

    if rvol < 1.4:
        return

    # Camarilla & 15m ORB
    prev_h = float(yest_df["High"].max())
    prev_l = float(yest_df["Low"].min())
    prev_c = float(yest_df["Close"].iloc[-1])
    rng = prev_h - prev_l

    cam_r3 = prev_c + (rng * 1.1 / 4)
    cam_s3 = prev_c - (rng * 1.1 / 4)

    orb_high = float(today_df["High"].iloc[0])
    orb_low = float(today_df["Low"].iloc[0])

    fvg_sig, ob_sig = detect_smc(df.tail(16))

    bull_triggers = []
    if curr_price > orb_high:
        bull_triggers.append(f"ORB (₹{orb_high:.2f})")
    if curr_price > cam_r3:
        bull_triggers.append(f"Cam R3 (₹{cam_r3:.2f})")
    if fvg_sig and "Bullish" in fvg_sig:
        bull_triggers.append(fvg_sig)
    if ob_sig and "Bullish" in ob_sig:
        bull_triggers.append(ob_sig)

    bear_triggers = []
    if curr_price < orb_low:
        bear_triggers.append(f"ORB (₹{orb_low:.2f})")
    if curr_price < cam_s3:
        bear_triggers.append(f"Cam S3 (₹{cam_s3:.2f})")
    if fvg_sig and "Bearish" in fvg_sig:
        bear_triggers.append(fvg_sig)
    if ob_sig and "Bearish" in ob_sig:
        bear_triggers.append(ob_sig)

    if curr_price > vwap and bull_triggers:
        alerts.append((rvol,
            f"🚀 *BUY: {ticker.replace('.NS', '')}* | ₹{curr_price:.2f} (RVOL: *{rvol:.1f}x*)\n"
            f"VWAP: ₹{vwap:.2f} | {' + '.join(bull_triggers)}"
        ))
    elif curr_price < vwap and bear_triggers:
        alerts.append((rvol,
            f"🔻 *SELL: {ticker.replace('.NS', '')}* | ₹{curr_price:.2f} (RVOL: *{rvol:.1f}x*)\n"
            f"VWAP: ₹{vwap:.2f} | {' + '.join(bear_triggers)}"
        ))

def run_screener():
    ist = pytz.timezone("Asia/Kolkata")
    now_ist = datetime.datetime.now(ist)

    target_alerts = []
    intraday_alerts = []
    top_rvol_tracker = []

    # 1. Check Price Drop Targets
    target_data = yf.download(list(TARGETS.keys()), period="2d", interval="15m", group_by="ticker", progress=False)
    for ticker, info in TARGETS.items():
        if ticker in target_data.columns.get_level_values(0):
            df = target_data[ticker].dropna(subset=["Close"])
            if not df.empty:
                curr_price = float(df["Close"].iloc[-1])
                if curr_price < info["below"]:
                    target_alerts.append(f"📉 *TARGET HIT - {info['name']}*: ₹{curr_price:.2f} (Below ₹{info['below']})")

    # 2. Scan Non-Bank Nifty 500
    tickers = get_nifty500_non_bank_tickers()
    raw_data = yf.download(tickers, period="5d", interval="15m", group_by="ticker", progress=False, threads=True)
    if not raw_data.empty:
        available_tickers = raw_data.columns.get_level_values(0)
        for ticker in tickers:
            if ticker in available_tickers:
                analyze_ticker(ticker, raw_data[ticker], intraday_alerts, top_rvol_tracker)

    intraday_alerts.sort(key=lambda x: x[0], reverse=True)
    top_intraday = [msg for _, msg in intraday_alerts[:10]]
    all_messages = target_alerts + top_intraday

    if all_messages:
        header = f"⚡ *Non-Bank Nifty 500 SMC ({now_ist.strftime('%I:%M %p')})*\n\n"
        send_telegram((header + "\n\n".join(all_messages))[:4000])
    else:
        # Diagnostic heartbeat showing top 3 volume leaders so you know it ran
        top_rvol_tracker.sort(key=lambda x: x[0], reverse=True)
        leaders = ", ".join([f"{sym} ({rv:.1f}x)" for rv, sym, _ in top_rvol_tracker[:3]]) or "No market data"
        send_telegram(f"ℹ️ *Scan ({now_ist.strftime('%I:%M %p')})*: Scanned {len(tickers)} stocks. No full setup yet. Top RVOL: {leaders}")

if __name__ == "__main__":
    run_screener()
