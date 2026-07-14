from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import httpx
import numpy as np
from datetime import datetime
import asyncio

app = FastAPI(title="Crypto Predictor API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

COINGECKO_IDS = {
    "XRP": "ripple",
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
}

async def fetch_price_history(coin_id: str, days: int = 30):
    url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart"
    params = {"vs_currency": "jpy", "days": days, "interval": "daily"}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(url, params=params)
        r.raise_for_status()
        data = r.json()
        prices = [p[1] for p in data["prices"]]
        volumes = [v[1] for v in data["total_volumes"]]
        return prices, volumes

async def fetch_current_price(coin_id: str):
    url = "https://api.coingecko.com/api/v3/simple/price"
    params = {
        "ids": coin_id,
        "vs_currencies": "jpy",
        "include_24hr_change": "true",
        "include_24hr_vol": "true",
        "include_market_cap": "true",
    }
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(url, params=params)
        r.raise_for_status()
        d = r.json()[coin_id]
        return {
            "price": d["jpy"],
            "change_24h": d.get("jpy_24h_change", 0),
            "volume_24h": d.get("jpy_24h_vol", 0),
            "market_cap": d.get("jpy_market_cap", 0),
        }

def calc_rsi(prices: list, period: int = 14) -> float:
    if len(prices) < period + 1:
        return 50.0
    deltas = np.diff(prices)
    gains = np.where(deltas > 0, deltas, 0)
    losses = np.where(deltas < 0, -deltas, 0)
    avg_gain = np.mean(gains[-period:])
    avg_loss = np.mean(losses[-period:])
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 1)

def calc_macd(prices: list):
    if len(prices) < 26:
        return 0.0, 0.0
    arr = np.array(prices)
    ema12 = arr[-12:].mean()
    ema26 = arr[-26:].mean()
    macd = ema12 - ema26
    signal = macd * 0.9
    return round(macd, 4), round(signal, 4)

def calc_ma(prices: list, period: int = 20) -> float:
    if len(prices) < period:
        return prices[-1] if prices else 0
    return round(np.mean(prices[-period:]), 2)

def calc_bollinger(prices: list, period: int = 20):
    if len(prices) < period:
        p = prices[-1] if prices else 0
        return p, p, p
    arr = np.array(prices[-period:])
    ma = arr.mean()
    std = arr.std()
    upper = round(ma + 2 * std, 2)
    lower = round(ma - 2 * std, 2)
    return round(ma, 2), upper, lower

def ai_predict(prices: list, volumes: list, rsi: float, macd: float):
    if len(prices) < 10:
        return {"up": 33, "flat": 34, "down": 33, "low": prices[-1]*0.97, "high": prices[-1]*1.03}

    current = prices[-1]
    arr = np.array(prices)

    momentum_score = 0
    if arr[-1] > arr[-3]: momentum_score += 1
    if arr[-3] > arr[-7]: momentum_score += 1
    if arr[-7] > arr[-14] if len(arr) >= 14 else True: momentum_score += 1

    rsi_score = 0
    if rsi < 30: rsi_score = 2
    elif rsi < 45: rsi_score = 1
    elif rsi > 70: rsi_score = -2
    elif rsi > 60: rsi_score = -1

    macd_score = 1 if macd > 0 else -1

    vol_score = 0
    if len(volumes) >= 5:
        avg_vol = np.mean(volumes[-5:])
        if volumes[-1] > avg_vol * 1.2: vol_score = 1
        elif volumes[-1] < avg_vol * 0.8: vol_score = -1

    total = momentum_score + rsi_score + macd_score + vol_score
    total = max(-5, min(5, total))

    base_up = 50 + total * 5
    base_up = max(15, min(80, base_up))
    base_down = max(10, min(70, 50 - total * 4))
    base_flat = max(10, 100 - base_up - base_down)

    volatility = float(np.std(arr[-7:]) / current) if current > 0 else 0.02
    low_pred = round(current * (1 - volatility * 1.5), 2)
    high_pred = round(current * (1 + volatility * 1.5 * (base_up / 50)), 2)

    return {
        "up": int(base_up),
        "flat": int(base_flat),
        "down": int(base_down),
        "low": low_pred,
        "high": high_pred,
        "volatility": round(volatility * 100, 2),
    }

@app.get("/predict/{ticker}")
async def predict(ticker: str):
    ticker = ticker.upper()
    if ticker not in COINGECKO_IDS:
        raise HTTPException(status_code=404, detail=f"{ticker} is not supported")

    coin_id = COINGECKO_IDS[ticker]

    try:
        current_data, (prices, volumes) = await asyncio.gather(
            fetch_current_price(coin_id),
            fetch_price_history(coin_id, days=30),
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Price data fetch failed: {str(e)}")

    rsi = calc_rsi(prices)
    macd, signal = calc_macd(prices)
    ma20 = calc_ma(prices, 20)
    ma50 = calc_ma(prices, 50)
    bb_mid, bb_upper, bb_lower = calc_bollinger(prices)
    prediction = ai_predict(prices, volumes, rsi, macd)

    current_price = current_data["price"]
    change_24h = current_data["change_24h"]

    rsi_label = "売られすぎ" if rsi < 30 else "買われすぎ" if rsi > 70 else "中立ゾーン"
    macd_label = "上昇シグナル" if macd > 0 else "下落シグナル"
    ma_label = "上回り中" if current_price > ma20 else "下回り中"

    tech_signal = "強い買い" if prediction["up"] >= 65 else "買い" if prediction["up"] >= 55 else "売り" if prediction["down"] >= 55 else "強い売り" if prediction["down"] >= 65 else "中立"
    trend_signal = "強気" if current_price > ma50 else "弱気"

    spark = prices[-14:] if len(prices) >= 14 else prices

    return {
        "ticker": ticker,
        "current_price": current_price,
        "change_24h": round(change_24h, 2),
        "volume_24h": current_data["volume_24h"],
        "market_cap": current_data["market_cap"],
        "technicals": {
            "rsi": rsi,
            "rsi_label": rsi_label,
            "macd": macd,
            "macd_signal": signal,
            "macd_label": macd_label,
            "ma20": ma20,
            "ma50": ma50,
            "ma_label": ma_label,
            "bb_upper": bb_upper,
            "bb_lower": bb_lower,
        },
        "prediction": prediction,
        "signals": {
            "technical": tech_signal,
            "trend": trend_signal,
        },
        "spark": [round(p, 2) for p in spark],
        "updated_at": datetime.utcnow().isoformat(),
    }

@app.get("/health")
async def health():
    return {"status": "ok"}
