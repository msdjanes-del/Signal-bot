import json, os
import ccxt
import pandas as pd
import requests

SYMBOLS = ["BTC/USDT", "ETH/USDT", "SOL/USDT"]
TIMEFRAME = "15m"
EXCHANGES = ["okx", "kraken", "kucoin"]
EMA_FAST, EMA_SLOW, RSI_LEN = 50, 200, 14
RSI_BUY_MAX, RSI_SELL_MIN = 45, 55
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
CHAT_ID = os.getenv("CHAT_ID", "")
STATE = "last_sent.json"


def tg(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    r = requests.post(url, data={"chat_id": CHAT_ID, "text": text}, timeout=15)
    print("Telegram:", r.status_code, r.text[:200])


def get_df(sym):
    for name in EXCHANGES:
        try:
            ex = getattr(ccxt, name)()
            o = ex.fetch_ohlcv(sym, TIMEFRAME, limit=300)
            return pd.DataFrame(o, columns=["ts", "open", "high", "low", "close", "vol"])
        except Exception as e:
            print(name, sym, e)
    return None


def rsi(s, n):
    d = s.diff()
    g = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    l = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + g / l.replace(0, 1e-12))


def analyze(df):
    df = df.copy()
    df["ef"] = df["close"].ewm(span=EMA_FAST, adjust=False).mean()
    df["es"] = df["close"].ewm(span=EMA_SLOW, adjust=False).mean()
    df["rsi"] = rsi(df["close"], RSI_LEN)
    c, p = df.iloc[-2], df.iloc[-3]
    body = abs(c.close - c.open)
    up = c.high - max(c.open, c.close)
    lo = min(c.open, c.close) - c.low
    bull = p.close < p.open and c.close > c.open and c.close >= p.open and c.open <= p.close
    bear = p.close > p.open and c.close < c.open and c.close <= p.open and c.open >= p.close
    ham = body > 0 and lo >= 2 * body and up <= body * 0.5
    star = body > 0 and up >= 2 * body and lo <= body * 0.5
    if (bull or ham) and c.ef > c.es and c.rsi <= RSI_BUY_MAX:
        return "BUY", "Bullish Engulfing" if bull else "Hammer", c
    if (bear or star) and c.ef < c.es and c.rsi >= RSI_SELL_MIN:
        return "SELL", "Bearish Engulfing" if bear else "Shooting Star", c
    return None


def main():
    if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch":
        tg("Bot ishlayapti")
    try:
        state = json.load(open(STATE))
    except Exception:
        state = {}
    for sym in SYMBOLS:
        df = get_df(sym)
        if df is None:
            continue
        res = analyze(df)
        ts = int(df.iloc[-2]["ts"])
        if res and state.get(sym) != ts:
            side, pat, c = res
            tg(f"{side} signal\n{sym} ({TIMEFRAME})\nShakl: {pat}\nNarx: {c.close:.4f}\nRSI: {c.rsi:.1f}")
            state[sym] = ts
    json.dump(state, open(STATE, "w"))




import os

import json

import ccxt

import pandas as pd

import requests

SYMBOLS = ["BTC/USDT", "ETH/USDT", "SOL/USDT"]

TIMEFRAME = "15m"

EXCHANGE = ccxt.okx({"enableRateLimit": True})

STATE = "last_sent.json"

BOT_TOKEN = os.getenv("BOT_TOKEN", "")

CHAT_ID = os.getenv("CHAT_ID", "")

def send_message(message):

    if not BOT_TOKEN or not CHAT_ID:

        raise ValueError("BOT_TOKEN yoki CHAT_ID topilmadi")

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    response = requests.post(

        url,

        data={"chat_id": CHAT_ID, "text": message},

        timeout=20

    )

    print("Telegram:", response.status_code, response.text[:200])

    response.raise_for_status()

def get_data(symbol, timeframe="15m", limit=250):

    candles = EXCHANGE.fetch_ohlcv(

        symbol, timeframe=timeframe, limit=limit

    )

    return pd.DataFrame(

        candles,

        columns=["time", "open", "high", "low", "close", "volume"]

    )

def calculate(df):

    df = df.copy()

    close = df["close"]

    # RSI

    delta = close.diff()

    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()

    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()

    df["rsi"] = 100 - 100 / (

        1 + gain / loss.replace(0, 1e-12)

    )

    # EMA 50 / 200

    df["ema50"] = close.ewm(span=50, adjust=False).mean()

    df["ema200"] = close.ewm(span=200, adjust=False).mean()

    # MACD

    ema12 = close.ewm(span=12, adjust=False).mean()

    ema26 = close.ewm(span=26, adjust=False).mean()

    df["macd"] = ema12 - ema26

    df["macd_signal"] = df["macd"].ewm(

        span=9, adjust=False

    ).mean()

    # Bollinger Bands

    middle = close.rolling(20).mean()

    std = close.rolling(20).std()

    df["bb_upper"] = middle + 2 * std

    df["bb_lower"] = middle - 2 * std

    # Volume

    df["volume_avg"] = df["volume"].rolling(20).mean()

    # ATR

    prev = close.shift(1)

    tr = pd.concat([

        df["high"] - df["low"],

        (df["high"] - prev).abs(),

        (df["low"] - prev).abs()

    ], axis=1).max(axis=1)

    df["atr"] = tr.rolling(14).mean()

    return df

def candle_pattern(df):

    c = df.iloc[-2]

    p = df.iloc[-3]

    body = abs(c.close - c.open)

    upper = c.high - max(c.open, c.close)

    lower = min(c.open, c.close) - c.low

    if p.close < p.open and c.close > c.open:

        if c.close >= p.open and c.open <= p.close:

            return "Bullish Engulfing"

    if p.close > p.open and c.close < c.open:

        if c.close <= p.open and c.open >= p.close:

            return "Bearish Engulfing"

    if body > 0 and lower >= 2 * body and upper <= body * 0.5:

        return "Hammer"

    if body > 0 and upper >= 2 * body and lower <= body * 0.5:

        return "Shooting Star"

    return "Aniq pattern yo'q"

def analyze(symbol):

    df = calculate(get_data(symbol, "15m", 250))

    hourly = get_data(symbol, "1h", 30)

    c = df.iloc[-2]

    h = hourly.iloc[-2]

    change_1h = (

        h.close / hourly.iloc[-3].close - 1

    ) * 100

    change_24h = (

        h.close / hourly.iloc[-26].close - 1

    ) * 100

    volume_status = (

        "Yuqori" if c.volume > c.volume_avg else "Past yoki odatiy"

    )

    ema_status = (

        "EMA50 > EMA200" if c.ema50 > c.ema200

        else "EMA50 < EMA200"

    )

    macd_status = (

        "MACD yuqorida" if c.macd > c.macd_signal

        else "MACD pastda"

    )

    return (

        f"📊 {symbol} | 15m\n"

        f"💰 Narx: {c.close:.4f} USDT\n\n"

        f"1. RSI: {c.rsi:.2f}\n"

        f"2. EMA: {ema_status}\n"

        f"3. MACD: {macd_status}\n"

        f"   Qiymat: {c.macd:.4f}\n"

        f"4. Bollinger yuqori: {c.bb_upper:.4f}\n"

        f"   Bollinger quyi: {c.bb_lower:.4f}\n"

        f"5. Volume: {volume_status}\n"

        f"6. ATR: {c.atr:.4f}\n"

        f"7. Sham: {candle_pattern(df)}\n"

        f"8. 1H o'zgarish: {change_1h:+.2f}%\n"

        f"9. 24H o'zgarish: {change_24h:+.2f}%\n\n"

        "Bu indikatorlar tahliliy ma'lumot, kafolatli prognoz emas."

    )

def main():

    if not BOT_TOKEN or not CHAT_ID:

        raise ValueError("Telegram secrets tekshirilishi kerak")

    state = {}

    try:

        with open(STATE, "r") as f:

            state = json.load(f)

    except (OSError, ValueError):

        pass

    if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch":

        send_message("✅ Yangi tahlil botimiz ishga tushdi!")

    for symbol in SYMBOLS:

        try:

            df = get_data(symbol, "15m", 250)

            timestamp = int(df.iloc[-2]["time"])

            if state.get(symbol) == timestamp:

                continue

            report = analyze(symbol)

            send_message(report)

            state[symbol] = timestamp

        except Exception as error:

            print(f"{symbol} xatosi: {error}")

    with open(STATE, "w") as f:

        json.dump(state, f)

if __name__ == "__main__":

    main()
