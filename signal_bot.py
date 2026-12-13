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


main()
