nimport os
import datetime
import requests
import yfinance as yf
import pandas as pd

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# 1. Price Drop Watchlist (Checked all day)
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
    requests.post(url, json={"chat_id": CHAT_ID, "text": message, "parse_mode": "Markdown"})

def run_screener():
    alerts = []

    # Batch download 12 days of 15-minute intraday data
    all_tickers = list(set(INTRADAY_STOCKS + list(TARGETS.keys())))
    raw_data = yf.download(all_tickers, period="12d", interval="15m", group_by="ticker", progress=False)

    # 1. Check Price Drop Targets (Runs anytime)
    for ticker, info in TARGETS.items():
        if ticker not in raw_data.columns.get_level_values(0):
            continue
        df = raw_data[ticker].dropna(subset=["Close"])
        if not df.empty:
            curr_price = float(df["Close"].iloc[-1])
            if curr_price < info["below"]:
                alerts.append(f"📉 *TARGET HIT - {info['name']}*: ₹{curr_price:.2f} (Below ₹{info['below']})")

    # 2. Check Intraday Setup (Active 9:30 AM to 2:30 PM IST)
    for ticker in INTRADAY_STOCKS:
        if ticker not in raw_data.columns.get_level_values(0):
            continue
        df = raw_data[ticker].dropna(subset=["Close", "Volume"]).copy()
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
        # Skip first 15 mins (9:15-9:30) and late entries after 2:30 PM IST
        if curr_time < datetime.time(9, 30) or curr_time > datetime.time(14, 30):
            continue

        # Calculate Intraday VWAP
        tp = (today_df["High"] + today_df["Low"] + today_df["Close"]) / 3
        cum_vol = today_df["Volume"].sum()
        if cum_vol == 0:
            continue
        vwap = float((tp * today_df["Volume"]).sum() / cum_vol)

        # Previous Day High, Low, Close for Camarilla Levels
        prev_h = float(yest_df["High"].max())
        prev_l = float(yest_df["Low"].min())
        prev_c = float(yest_df["Close"].iloc[-1])
        rng = prev_h - prev_l

        cam_r3 = prev_c + (rng * 1.1 / 4)
        cam_r4 = prev_c + (rng * 1.1 / 2)
        cam_s3 = prev_c - (rng * 1.1 / 4)
        cam_s4 = prev_c - (rng * 1.1 / 2)

        # First 15-min Opening Range (9:15 - 9:30 AM candle)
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

        # Final High-Probability Signal: RVOL >= 1.6x + VWAP + 15m ORB + Camarilla
        if rvol >= 1.6:
            if curr_price > orb_high and curr_price > cam_r3 and curr_price > vwap:
                level = "R4" if curr_price > cam_r4 else "R3"
                alerts.append(
                    f"🚀 *BUY SETUP: {ticker.replace('.NS', '')}*\n"
                    f"Price: *₹{curr_price:.2f}* | RVOL: *{rvol:.1f}x*\n"
                    f"Above VWAP (₹{vwap:.2f}), 15m ORB (₹{orb_high:.2f}) & Cam {level} (₹{cam_r3:.2f})"
                )
            elif curr_price < orb_low and curr_price < cam_s3 and curr_price < vwap:
                level = "S4" if curr_price < cam_s4 else "S3"
                alerts.append(
                    f"🔻 *SELL SETUP: {ticker.replace('.NS', '')}*\n"
                    f"Price: *₹{curr_price:.2f}* | RVOL: *{rvol:.1f}x*\n"
                    f"Below VWAP (₹{vwap:.2f}), 15m ORB (₹{orb_low:.2f}) & Cam {level} (₹{cam_s3:.2f})"
                )

    if alerts:
        header = "⚡ *NSE Intraday High-Probability Alert*\n\n"
        msg = header + "\n\n".join(alerts)
        send_telegram(msg[:4000])

if __name__ == "__main__":
    run_screener()

