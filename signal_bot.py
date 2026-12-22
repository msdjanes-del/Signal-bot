import os

import json

import ccxt

import pandas as pd

import requests

SYMBOLS = ["BTC/USDT", "ETH/USDT", "SOL/USDT"]

TIMEFRAME = "15m"

STATE_FILE = "last_sent.json"

BOT_TOKEN = os.getenv("BOT_TOKEN", "")

CHAT_ID = os.getenv("CHAT_ID", "")

exchange = ccxt.binance({"enableRateLimit": True})

def send_telegram(message):

    if not BOT_TOKEN or not CHAT_ID:

        raise ValueError("BOT_TOKEN yoki CHAT_ID topilmadi")

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    response = requests.post(

        url,

        data={"chat_id": CHAT_ID, "text": message},

        timeout=20

    )

    response.raise_for_status()

    return response.json().get("ok", False)

def load_state():

    try:

        with open(STATE_FILE, "r") as file:

            return json.load(file)

    except (OSError, ValueError):

        return {}

def save_state(state):

    with open(STATE_FILE, "w") as file:

        json.dump(state, file)

def get_signal(symbol):

    candles = exchange.fetch_ohlcv(

        symbol, timeframe=TIMEFRAME, limit=220

    )

    df = pd.DataFrame(

        candles,

        columns=["time", "open", "high", "low", "close", "volume"]

    )

    # Oxirgi tugallanmagan shamni ishlatmaymiz

    df = df.iloc[:-1].copy()

    df["ema50"] = df["close"].ewm(

        span=50, adjust=False

    ).mean()

    df["ema200"] = df["close"].ewm(

        span=200, adjust=False

    ).mean()

    delta = df["close"].diff()

    gain = delta.clip(lower=0).ewm(

        alpha=1 / 14, adjust=False

    ).mean()

    loss = (-delta.clip(upper=0)).ewm(

        alpha=1 / 14, adjust=False

    ).mean()

    df["rsi"] = 100 - 100 / (

        1 + gain / loss.replace(0, 1e-12)

    )

    candle = df.iloc[-1]

    entry = float(candle["close"])

    if pd.isna(candle["rsi"]):

        return None

    side = None

    if candle["ema50"] > candle["ema200"] and candle["rsi"] > 50:

        side = "BUY"

    elif candle["ema50"] < candle["ema200"] and candle["rsi"] < 50:

        side = "SELL"

    if side is None:

        return None

    if side == "BUY":

        tp = entry * 1.02

        sl = entry * 0.99

        tp_percent = "+2%"

        sl_percent = "-1%"

    else:

        tp = entry * 0.98

        sl = entry * 1.01

        tp_percent = "-2%"

        sl_percent = "+1%"

    message = (

        f"{side} — {symbol}\n"

        f"Entry: {entry:.4f}\n"

        f"Take Profit: {tp:.4f} ({tp_percent})\n"

        f"Stop Loss: {sl:.4f} ({sl_percent})"

    )

    return int(candle["time"]), message

def main():

    state = load_state()

    for symbol in SYMBOLS:

        try:

            result = get_signal(symbol)

            if result is None:

                continue

            candle_time, message = result

            if state.get(symbol) == candle_time:

                continue

            if send_telegram(message):

                state[symbol] = candle_time

                save_state(state)

        except Exception as error:

            print(f"{symbol}: {error}")

if __name__ == "__main__":

    main()
