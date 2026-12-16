import os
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

# 2. All 68 Stocks from Your Zerodha Watchlist
INTRADAY_STOCKS = [
    "BBOX.NS", "MOLBIO.NS", "SYMBIOTEC.NS", "ELEVATE.NS", "SSRETAIL.NS",
    "HEXT.NS", "KANDHAR.NS", "ATLANTAELE.NS", "IPCALAB.NS", "JYOTICNC.NS",
    "CYIENT.NS", "FOSECOIND.NS", "TATACHEM.NS", "SWIGGY.NS", "BONFIG.NS",
    "GRAPHITE.NS", "TDPOWERSYS.NS", "SYRMA.NS", "AEROFLEX.NS",
    "CAPILLARY.NS", "MANINDS.NS", "LAURUSLABS.NS", "BOROLTD.NS", "MEESHO.NS",
    "DEEPAKNTR.NS", "ZENTEC.NS", "CARBORUNIV.NS", "AEGISLOG.NS", "HEGAIM.NS",
    "CGPOWER.NS", "SAILIFE.NS", "STARHEALTH.NS", "PARADEEP.NS", "RENTOMOJO.NS",
    "FACT.NS", "EVEREADY.NS", "INTELLECT.NS", "EIDPARRY.NS", "GREAVESCOT.NS",
    "KOPRAN.NS", "AFCONS.NS", "TRITURBINE.NS", "COHANCE.NS", "FIRSTCRY.NS",
    "FORTIS.NS", "HCLTECH.NS", "TECHM.NS", "REFEX.NS", "ECLERX.NS",
    "KPITTECH.NS", "REDINGTON.NS", "BECTORFOOD.NS", "ATHERENERG.NS", "RRKABEL.NS",
    "HSCL.NS", "FINCABLES.NS", "AVANTIFEED.NS", "ENGINERSIN.NS",
    "ENCUBE.NS", "SYNGENE.NS", "ANTHEM.NS", "POLYMED.NS", "INTEGRIS.NS",
    "DEEPA.NS", "RKFORGE.NS", "PFOCUS.NS", "CONCOR.NS", "ASTERDM.NS"
]

def send_telegram(message):
    url = "https://" + "api.telegram.org/bot" + BOT_TOKEN + "/sendMessage"
    resp = requests.post(url, json={"chat_id": CHAT_ID, "text": message, "parse_mode": "Markdown"})
    print("Telegram API status:", resp.status_code)

def detect_smc(df):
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

        if c < o and next_c > next_o and body > (1.4 * ob_range):
            if curr_low <= h and curr_close >= l and curr_close > curr_open:
                ob_signal = f"Bullish OB Bounce (₹{l:.2f}–₹{h:.2f})"
        elif c > o and next_c < next_o and body > (1.4 * ob_range):
            if curr_high >= l and curr_close <= h and curr_close < curr_open:
                ob_signal = f"Bearish OB Reject (₹{l:.2f}–₹{h:.2f})"

    return fvg_signal, ob_signal

def run_screener():
    ist = pytz.timezone("Asia/Kolkata")
    now_ist = datetime.datetime.now(ist)
    print(f"Running scan at {now_ist.strftime('%Y-%m-%d %H:%M:%S IST')}")

    alerts = []
    all_tickers = list(set(INTRADAY_STOCKS + list(TARGETS.keys())))
    raw_data = yf.download(all_tickers, period="12d", interval="15m", group_by="ticker", progress=False)

    # 1. Check Price Drop Targets
    for ticker, info in TARGETS.items():
        if ticker not in raw_data.columns.get_level_values(0):
            continue
        df = raw_data[ticker].dropna(subset=["Close"])
        if not df.empty:
            curr_price = float(df["Close"].iloc[-1])
            print(f"Target check {ticker}: ₹{curr_price:.2f} (Target < ₹{info['below']})")
            if curr_price < info["below"]:
                alerts.append(f"📉 *TARGET HIT - {info['name']}*: ₹{curr_price:.2f} (Below ₹{info['below']})")

    # 2. Check Intraday Setup
    for ticker in INTRADAY_STOCKS:
        if ticker not in raw_data.columns.get_level_values(0):
            continue
        df = raw_data[ticker].dropna(subset=["Open", "High", "Low", "Close", "Volume"]).copy()
        if len(df) < 50:
            continue

        df.index = df.index.tz_convert("Asia/Kolkata")
        df["Date"] = df.index.date
        df["Time"] = df.index.time

        dates = sorted(df["Date"].unique())
        if len(dates) < 3:
            continue

        today = dates[-1]
        yesterday = dates[-2]
        today_df = df[df["Date"] == today].copy()
        yest_df = df[df["Date"] == yesterday]

        if len(today_df) < 2 or yest_df.empty:
            continue

        curr_time = today_df["Time"].iloc[-1]

        # Intraday VWAP
        tp = (today_df["High"] + today_df["Low"] + today_df["Close"]) / 3
        cum_vol = today_df["Volume"].sum()
        if cum_vol == 0:
            continue
        vwap = float((tp * today_df["Volume"]).sum() / cum_vol)

        # Previous Day Camarilla Levels
        prev_h = float(yest_df["High"].max())
        prev_l = float(yest_df["Low"].min())
        prev_c = float(yest_df["Close"].iloc[-1])
        rng = prev_h - prev_l

        cam_r3 = prev_c + (rng * 1.1 / 4)
        cam_s3 = prev_c - (rng * 1.1 / 4)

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
            continue

        avg_tod_vol = sum(past_vols) / len(past_vols)
        rvol = float(cum_vol) / avg_tod_vol

        # Detect FVG & OB
        fvg_sig, ob_sig = detect_smc(df.tail(20))

        # Trigger at RVOL >= 1.3x + VWAP + (ORB/Camarilla OR FVG/OB)
        if rvol >= 1.3:
            bull_structure = (curr_price > orb_high and curr_price > cam_r3)
            bull_smc = (fvg_sig and "Bullish" in fvg_sig) or (ob_sig and "Bullish" in ob_sig)

            bear_structure = (curr_price < orb_low and curr_price < cam_s3)
            bear_smc = (fvg_sig and "Bearish" in fvg_sig) or (ob_sig and "Bearish" in ob_sig)

            if curr_price > vwap and (bull_structure or bull_smc):
                tags = []
                if bull_structure:
                    tags.append(f"ORB (₹{orb_high:.2f}) & Cam R3 (₹{cam_r3:.2f})")
                if fvg_sig and "Bullish" in fvg_sig:
                    tags.append(fvg_sig)
                if ob_sig and "Bullish" in ob_sig:
                    tags.append(ob_sig)
                alerts.append(
                    f"🚀 *BUY SETUP: {ticker.replace('.NS', '')}*\n"
                    f"Price: *₹{curr_price:.2f}* | RVOL: *{rvol:.1f}x* | VWAP: ₹{vwap:.2f}\n"
                    f"Triggers: {' + '.join(tags)}"
                )

            elif curr_price < vwap and (bear_structure or bear_smc):
                tags = []
                if bear_structure:
                    tags.append(f"ORB (₹{orb_low:.2f}) & Cam S3 (₹{cam_s3:.2f})")
                if fvg_sig and "Bearish" in fvg_sig:
                    tags.append(fvg_sig)
                if ob_sig and "Bearish" in ob_sig:
                    tags.append(ob_sig)
                alerts.append(
                    f"🔻 *SELL SETUP: {ticker.replace('.NS', '')}*\n"
                    f"Price: *₹{curr_price:.2f}* | RVOL: *{rvol:.1f}x* | VWAP: ₹{vwap:.2f}\n"
                    f"Triggers: {' + '.join(tags)}"
                )

    print(f"Total alerts found: {len(alerts)}")
    if alerts:
        header = f"⚡ *NSE Intraday Alert ({now_ist.strftime('%I:%M %p')})*\n\n"
        msg = header + "\n\n".join(alerts)
        send_telegram(msg[:4000])

if __name__ == "__main__":
    run_screener()
