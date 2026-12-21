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

# 2. All 349 Deduplicated Non-Bank/Non-Financial Custom Stocks
CUSTOM_NON_BANK_STOCKS = [
    "AARTIIND.NS", "ABB.NS", "ACE.NS", "AEGISLOG.NS", "AEGISVOPAK.NS", "AEROFLEX.NS",
    "AETHER.NS", "AFCONS.NS", "AFFLE.NS", "AKUMS.NS", "ALKALI-BE.NS", "ANTHEM.NS",
    "APEX.NS", "APLAPOLLO.NS", "APOLLOTYRE.NS", "ARE&M.NS", "ARIS.NS", "ASIANPAINT.NS",
    "ASTEC.NS", "ASTERDM.NS", "ASTRAL.NS", "ATGL.NS", "ATHERENERG.NS", "ATLANTAELE.NS",
    "ATUL.NS", "ATULAUTO.NS", "AUROPHARMA.NS", "AVANTIFEED.NS", "AZAD.NS", "BALKRISIND.NS",
    "BANCOINDIA.NS", "BATAINDIA.NS", "BBOX.NS", "BCLIND.NS", "BECTORFOOD.NS", "BELRISE.NS",
    "BERGEPAINT.NS", "BHEL.NS", "BIOCON.NS", "BLACKBUCK.NS", "BLEL.NS", "BLUESTONE.NS",
    "BONFIG.NS", "BOROLTD.NS", "BORORENEW.NS", "BPCL.NS", "BRIGADE.NS", "BRITANNIA.NS",
    "BSOFT.NS", "BUTTERFLY.NS", "CAPILLARY.NS", "CARBORUNIV.NS", "CARYSIL.NS", "CASTROLIND.NS",
    "CCL.NS", "CEWATER.NS", "CGPOWER.NS", "CHEMPLASTS.NS", "CIPLA.NS", "CLEAN.NS",
    "CLEANMAX.NS", "CLSEL.NS", "CMLL.NS", "CMSINFO.NS", "COFORGE.NS", "COHANCE.NS",
    "CONCOR.NS", "CROMPTON.NS", "CUMMINSIND.NS", "CYIENT.NS", "DABUR.NS", "DALBHARAT.NS",
    "DDEVPLSTIK.NS", "DEEPA.NS", "DEEPAKNTR.NS", "DELHIVERY.NS", "DENTA.NS", "DHOOTTRANS.NS",
    "DIGITIDE.NS", "DIXON.NS", "DMART.NS", "DOLLAR.NS", "DOMS.NS", "DPWIRES.NS",
    "ECLERX.NS", "EFCIL.NS", "EIDPARRY.NS", "EIEL.NS", "ELEVATE.NS", "EMAMILTD.NS",
    "EMIL.NS", "EMMVEE.NS", "ENCUBE.NS", "ENDURANCE.NS", "ENGINERSIN.NS", "EPACKPEB.NS",
    "EPAK.NS", "EPIGRAL.NS", "EPL.NS", "ESCORTS.NS", "ESDS.NS", "ETERNAL.NS",
    "EVEREADY.NS", "EXIDEIND.NS", "FACT.NS", "FERMENTA.NS", "FILATEX.NS", "FINCABLES.NS",
    "FINPIPE.NS", "FIRSTCRY.NS", "FLEXFO.NS", "FORTIS.NS", "FOSECOIND.NS", "FSL.NS",
    "GAIL.NS", "GALLANTT.NS", "GANDHAR.NS", "GANESHHOU.NS", "GLENMARK.NS", "GNA.NS",
    "GOACARBON.NS", "GOODLUCK.NS", "GOYALALUM-BE.NS", "GPIL.NS", "GRANULES.NS", "GRAPHITE.NS",
    "GREAVESCOT.NS", "GREENPANEL.NS", "GREENPLY.NS", "GSFC.NS", "GUJTHEM.NS", "GULPOLY.NS",
    "HAVELLS.NS", "HCLTECH.NS", "HEGAIM.NS", "HEGAM.NS", "HERANBA.NS", "HEROMOTOCO.NS",
    "HEXT.NS", "HIKAL.NS", "HINDALCO.NS", "HINDCOPPER.NS", "HINDZINC.NS", "HONASA.NS",
    "HSCL.NS", "HUHTAMAKI.NS", "IGL.NS", "IMFA.NS", "INDGN.NS", "INDIGOPNTS.NS",
    "INDOAMIN.NS", "INDOBORAX.NS", "INDOMIM.NS", "INNOVACAP.NS", "INOXGREEN.NS", "INTEGRIS.NS",
    "INTELLECT.NS", "IPCALAB.NS", "ISGEC.NS", "ITI.NS", "IVALUE.NS", "JAIBALAJI.NS",
    "JBMA.NS", "JINDALSAW.NS", "JINDALSTEL.NS", "JKCEMENT.NS", "JLHL.NS", "JNPR.NS",
    "JPPOWER.NS", "JSWSTEEL.NS", "JWL.NS", "JYOTHYLAB.NS", "JYOTICNC.NS", "KANDHAR.NS",
    "KANOHAR.NS", "KIRLOSENG.NS", "KMCSHIL.NS", "KOPRAN.NS", "KPIGREEN.NS", "KPITTECH.NS",
    "KPRMILL.NS", "KRBL.NS", "KSCL.NS", "KUSUMGAR.NS", "LAURUSLABS.NS", "LEMONTREE.NS",
    "LENSKART.NS", "LGEINDIA.NS", "LIBERTSHOE.NS", "LLOYDSENGG.NS", "LTFOODS.NS", "LUPIN.NS",
    "LXCHEM.NS", "MAITHANALL.NS", "MAMATA.NS", "MANINDS.NS", "MANKIND.NS", "MANUGRAPH.NS",
    "MARICO.NS", "MARINE.NS", "MAYURUNIQ.NS", "MEESHO.NS", "METROPOLIS.NS", "MGL.NS",
    "MIDHANI.NS", "MILKYMIST.NS", "MINDACORP.NS", "MMFL.NS", "MOLBIO.NS", "MOLDTECH.NS",
    "MOSCHIP.NS", "MOTHERSON.NS", "MVELECTRO.NS", "NATCOPHARM.NS", "NATIONALUM.NS", "NAUKRI.NS",
    "NAVINFLUOR.NS", "NEOGEN.NS", "NESTLEIND.NS", "NETLINK.NS", "NETWEB.NS", "NEWGEN.NS",
    "NOVAAGRI.NS", "NUVOCO.NS", "NYKAA.NS", "OBEROIRLTY.NS", "OIL.NS", "OLECTRA.NS",
    "ORIENTCABL.NS", "PAKKA.NS", "PARACABLES.NS", "PARADEEP.NS", "PERMAGN.NS", "PERSISTENT.NS",
    "PETRONET.NS", "PFOCUS.NS", "PGEL.NS", "PIDILITIND.NS", "PIIND.NS", "PITTIENG.NS",
    "PLATIND.NS", "POLYMED.NS", "POLYPLEX.NS", "PPLPHARMA.NS", "PRADPME.NS", "PRAKASH.NS",
    "PRASOLCHEM.NS", "PRECWIRE.NS", "PRICOLLTD.NS", "PRITI.NS", "PROTEAN.NS", "QUADFUTURE.NS",
    "RAJESHEXPO-BZ.NS", "RALLIS.NS", "RAMCOCEM.NS", "RAYMONDLSL.NS", "RCF.NS", "REDINGTON.NS",
    "REFEX.NS", "RELIANCE.NS", "RENTOMOJO.NS", "RHIM.NS", "RITES.NS", "RKFORGE.NS",
    "ROLEXRINGS.NS", "RPGLIFE.NS", "RRKABEL.NS", "RTNINDIA.NS", "RUBICON.NS", "S&SPOWER.NS",
    "SAILIFE.NS", "SAKSOFT.NS", "SAPPHIRE.NS", "SARDAEN.NS", "SBC.NS", "SBCL.NS",
    "SCHAEFFLER.NS", "SCHNEIDER.NS", "SCI.NS", "SENORES.NS", "SERVOTECH.NS", "SHIPROCKET.NS",
    "SHYAMMETL.NS", "SNOWMAN.NS", "SONACOMS.NS", "SONATSOFTW.NS", "SPARC.NS", "SPLPETRO.NS",
    "SSRETAIL.NS", "SSWL.NS", "STALLION.NS", "STARCEMENT.NS", "STEELXIND.NS", "STOVEKRAFT.NS",
    "STYL.NS", "SUBEXLTD.NS", "SUDEEPPHRM.NS", "SUMICHEM.NS", "SUNPHARMA.NS", "SUPREMEIND.NS",
    "SUTLEJTEX.NS", "SUZLON.NS", "SWANCORP.NS", "SWIGGY.NS", "SYMBIOTEC.NS", "SYNGENE.NS",
    "SYRMA.NS", "TARIL.NS", "TATACHEM.NS", "TATACOMM.NS", "TATACONSUM.NS", "TATAELXSI.NS",
    "TATATECH.NS", "TATVA.NS", "TCIEXP.NS", "TCS.NS", "TDPOWERSYS.NS", "TECHM.NS",
    "TECHNOCRAF.NS", "TEGA.NS", "TEJASNET.NS", "TEXMOPIPES.NS", "TIINDIA.NS", "TORNTPHARM.NS",
    "TREL.NS", "TRENT.NS", "TRIDENT.NS", "TRITURBINE.NS", "TTML.NS", "TVSMOTOR.NS",
    "UFLEX.NS", "UNIPARTS.NS", "USHAMART.NS", "VAIBHAVGBL.NS", "VBL.NS", "VIMTALABS.NS",
    "VINYLINDIA-BE.NS", "VIPIND.NS", "VMM.NS", "VOEPL.NS", "VOLTAS.NS", "VPRPL.NS",
    "WAAREEENER.NS", "WELCORP.NS", "WHIRLPOOL.NS", "WIPRO.NS", "YUKEN.NS", "ZENSARTECH.NS",
    "ZENTEC.NS"
]

def get_combined_non_bank_tickers():
    """Fetches live Nifty 500 non-bank/non-financial stocks and merges your custom stocks without duplicates."""
    urls = [
        "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv",
        "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"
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
    nifty_non_bank = []
    for url in urls:
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200 and "Symbol" in resp.text:
                df = pd.read_csv(io.StringIO(resp.text))
                if "Industry" in df.columns:
                    df = df[~df["Industry"].astype(str).str.contains("Financial Services", case=False, na=False)]

                for _, row in df.iterrows():
                    sym = str(row["Symbol"]).strip()
                    comp = str(row.get("Company Name", "")).upper()
                    if not sym or sym == "DUMMYHDLVR":
                        continue
                    if any(word in comp for word in excluded_keywords):
                        continue
                    nifty_non_bank.append(f"{sym}.NS")

                if len(nifty_non_bank) > 50:
                    break
        except Exception as e:
            print(f"NSE CSV fetch failed for {url}:", e)

    combined = sorted(set(nifty_non_bank + CUSTOM_NON_BANK_STOCKS))
    print(f"Total unique non-bank/non-financial stocks to scan: {len(combined)}")
    return combined

def send_telegram(message):
    url = "https://" + "api.telegram.org/bot" + BOT_TOKEN + "/sendMessage"
    resp = requests.post(url, json={"chat_id": CHAT_ID, "text": message, "parse_mode": "Markdown"})
    print("Telegram status:", resp.status_code)

def detect_smc(df):
    """Detects 15m Fair Value Gap (FVG) and Order Block (OB) setups."""
    if len(df) < 15:
        return None, None

    c1_high, c1_low = float(df["High"].iloc[-4]), float(df["Low"].iloc[-4])
    c3_high, c3_low = float(df["High"].iloc[-2]), float(df["Low"].iloc[-2])
    curr_close = float(df["Close"].iloc[-1])

    fvg_signal = None
    if c3_low > c1_high and curr_close >= c3_low:
        fvg_signal = f"Bullish FVG (Rs.{c1_high:.2f}-Rs.{c3_low:.2f})"
    elif c3_high < c1_low and curr_close <= c3_high:
        fvg_signal = f"Bearish FVG (Rs.{c3_high:.2f}-Rs.{c1_low:.2f})"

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
                ob_signal = f"Bullish OB (Rs.{l:.2f}-Rs.{h:.2f})"
        elif c > o and next_c < next_o and body > (1.5 * ob_range):
            if curr_high >= l and curr_close <= h and curr_close < curr_open:
                ob_signal = f"Bearish OB (Rs.{l:.2f}-Rs.{h:.2f})"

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

    # Raised to 2.0x to highlight strongest institutional volume movers
    if rvol < 2.0:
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
        bull_triggers.append(f"ORB (Rs.{orb_high:.2f})")
    if curr_price > cam_r3:
        bull_triggers.append(f"Cam R3 (Rs.{cam_r3:.2f})")
    if fvg_sig and "Bullish" in fvg_sig:
        bull_triggers.append(fvg_sig)
    if ob_sig and "Bullish" in ob_sig:
        bull_triggers.append(ob_sig)

    bear_triggers = []
    if curr_price < orb_low:
        bear_triggers.append(f"ORB (Rs.{orb_low:.2f})")
    if curr_price < cam_s3:
        bear_triggers.append(f"Cam S3 (Rs.{cam_s3:.2f})")
    if fvg_sig and "Bearish" in fvg_sig:
        bear_triggers.append(fvg_sig)
    if ob_sig and "Bearish" in ob_sig:
        bear_triggers.append(ob_sig)

    if curr_price > vwap and bull_triggers:
        alerts.append((rvol,
            f"\U0001F680 *BUY: {ticker.replace('.NS', '')}* | Rs.{curr_price:.2f} (RVOL: *{rvol:.1f}x*)\n"
            f"VWAP: Rs.{vwap:.2f} | {' + '.join(bull_triggers)}"
        ))
    elif curr_price < vwap and bear_triggers:
        alerts.append((rvol,
            f"\U0001F53B *SELL: {ticker.replace('.NS', '')}* | Rs.{curr_price:.2f} (RVOL: *{rvol:.1f}x*)\n"
            f"VWAP: Rs.{vwap:.2f} | {' + '.join(bear_triggers)}"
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
                    target_alerts.append(f"\U0001F4C9 *TARGET HIT - {info['name']}*: Rs.{curr_price:.2f} (Below Rs.{info['below']})")

    # 2. Scan Combined Non-Bank Nifty 500 + All Custom Stocks in 2 Fast Batches
    tickers = get_combined_non_bank_tickers()
    batch_size = 350
    for i in range(0, len(tickers), batch_size):
        batch = tickers[i:i + batch_size]
        raw_data = yf.download(batch, period="5d", interval="15m", group_by="ticker", progress=False, threads=True)
        if raw_data.empty:
            continue
        available_tickers = raw_data.columns.get_level_values(0)
        for ticker in batch:
            if ticker in available_tickers:
                analyze_ticker(ticker, raw_data[ticker], intraday_alerts, top_rvol_tracker)

    intraday_alerts.sort(key=lambda x: x[0], reverse=True)
    top_intraday = [msg for _, msg in intraday_alerts[:12]]
    all_messages = target_alerts + top_intraday

    if all_messages:
        header = f"\u26A1 *Non-Bank Nifty 500 + Custom SMC ({now_ist.strftime('%I:%M %p')}) ({len(tickers)} scanned)*\n\n"
        send_telegram((header + "\n\n".join(all_messages))[:4000])
    else:
        top_rvol_tracker.sort(key=lambda x: x[0], reverse=True)
        leaders = ", ".join([f"{sym} ({rv:.1f}x)" for rv, sym, _ in top_rvol_tracker[:3]]) or "No market data"
        send_telegram(f"\u2139\uFE0F *Scan ({now_ist.strftime('%I:%M %p')}) ({len(tickers)} stocks)*: No full setup yet. Top RVOL: {leaders}")

if __name__ == "__main__":
    run_screener()
