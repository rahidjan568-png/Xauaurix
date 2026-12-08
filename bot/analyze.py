
import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from statistics import mean

def fetch_json(url):
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=20) as response:
            return json.loads(response.read().decode())
    except Exception as error:
        print("Data fetch error:", error)
        return {}

def get_chart(symbol):
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        + urllib.parse.quote(symbol)
        + "?range=5d&interval=15m"
    )
    data = fetch_json(url)
    try:
        result = data["chart"]["result"][0]
        quote = result["indicators"]["quote"][0]
        candles = []
        for i, timestamp in enumerate(result["timestamp"]):
            close = quote["close"][i]
            high = quote["high"][i]
            low = quote["low"][i]
            if close is not None and high is not None and low is not None:
                candles.append({
                    "time": timestamp,
                    "close": float(close),
                    "high": float(high),
                    "low": float(low)
                })
        return candles
    except Exception:
        return []

def get_gold_data():
    # Try spot gold first, then gold futures as a fallback.
    for symbol in ["XAUUSD=X", "GC=F"]:
        candles = get_chart(symbol)
        if len(candles) >= 50:
            return symbol, candles
    return None, []

def ema(values, period):
    if len(values) < period:
        return None
    result = mean(values[:period])
    multiplier = 2 / (period + 1)
    for value in values[period:]:
        result = value * multiplier + result * (1 - multiplier)
    return result

def calculate_rsi(values, period=14):
    if len(values) <= period:
        return None
    changes = [
        values[i] - values[i - 1]
        for i in range(1, len(values))
    ]
    gains = [max(change, 0) for change in changes[-period:]]
    losses = [max(-change, 0) for change in changes[-period:]]
    avg_gain = mean(gains)
    avg_loss = mean(losses)
    if avg_loss == 0:
        return 100.0
    return 100 - (100 / (1 + avg_gain / avg_loss))

def get_news():
    topics = [
        "gold market XAUUSD",
        "Federal Reserve interest rates",
        "US CPI inflation employment NFP",
        "US dollar DXY Treasury yields",
        "Trump tariffs geopolitical tensions"
    ]
    headlines = []
    for topic in topics:
        url = (
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote(topic)
            + "&hl=en-US&gl=US&ceid=US:en"
        )
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(request, timeout=15) as response:
                root = ET.fromstring(response.read())
            for item in root.findall(".//item")[:5]:
                title = item.findtext("title")
                if title and title not in headlines:
                    headlines.append(title)
        except Exception as error:
            print("News fetch error:", error)
    return headlines[:20]

def analyse_news(headlines):
    positive = [
        "gold rises", "gold gains", "rate cut",
        "dollar falls", "dollar weakens", "lower yields"
    ]
    negative = [
        "gold falls", "gold drops", "rate hike",
        "dollar rises", "dollar strengthens", "higher yields"
    ]
    score = 0
    drivers = []
    for headline in headlines:
        title = headline.lower()
        if any(word in title for word in positive):
            score += 1
            drivers.append("Potential gold-positive news: " + headline)
        elif any(word in title for word in negative):
            score -= 1
            drivers.append("Potential gold-negative news: " + headline)

    if score >= 2:
        bias = "BULLISH"
    elif score <= -2:
        bias = "BEARISH"
    else:
        bias = "NEUTRAL"

    return bias, score, drivers[:8]

def analyse_market(candles, news_bias):
    closes = [c["close"] for c in candles]
    price = closes[-1]
    fast_ema = ema(closes, 20)
    slow_ema = ema(closes, 50)
    rsi = calculate_rsi(closes)

    recent = candles[-20:]
    support = min(c["low"] for c in recent)
    resistance = max(c["high"] for c in recent)

    ranges = [
        c["high"] - c["low"] for c in candles[-14:]
    ]
    atr = mean(ranges) if ranges else 0

    signal = "WAIT"
    entry = None
    stop_loss = None
    take_profit_1 = None
    take_profit_2 = None
    reason = "No confirmed setup. Wait for clearer conditions."

    if fast_ema is not None and slow_ema is not None and rsi is not None:
        bullish = (
            fast_ema > slow_ema
            and price > fast_ema
            and 50 < rsi < 70
            and news_bias == "BULLISH"
        )
        bearish = (
            fast_ema < slow_ema
            and price < fast_ema
            and 30 < rsi < 50
            and news_bias == "BEARISH"
        )

        if atr > 0 and bullish:
            signal = "BUY"
            entry = price
            stop_loss = price - (1.5 * atr)
            take_profit_1 = price + (1.5 * atr)
            take_profit_2 = price + (2.5 * atr)
            reason = "EMA trend, RSI and news sentiment agree bullish."
        elif atr > 0 and bearish:
            signal = "SELL"
            entry = price
            stop_loss = price + (1.5 * atr)
            take_profit_1 = price - (1.5 * atr)
            take_profit_2 = price - (2.5 * atr)
            reason = "EMA trend, RSI and news sentiment agree bearish."

    return {
        "signal": signal,
        "entry": entry,
        "stop_loss": stop_loss,
        "take_profit_1": take_profit_1,
        "take_profit_2": take_profit_2,
        "reason": reason,
        "price": price,
        "ema20": fast_ema,
        "ema50": slow_ema,
        "rsi": rsi,
        "support": support,
        "resistance": resistance,
        "atr": atr
    }

def get_market(symbol):
    data = fetch_json(
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        + urllib.parse.quote(symbol)
        + "?range=5d&interval=1d"
    )
    try:
        meta = data["chart"]["result"][0]["meta"]
        return {
            "price": meta.get("regularMarketPrice"),
            "previous": meta.get("chartPreviousClose")
        }
    except Exception:
        return {"price": None, "previous": None}

def main():
    symbol, candles = get_gold_data()
    headlines = get_news()
    news_bias, news_score, drivers = analyse_news(headlines)

    technical = analyse_market(candles, news_bias) if candles else {
        "signal": "WAIT",
        "reason": "Gold price candles could not be fetched."
    }

    if not candles:
        news_bias = "NEUTRAL"

    analysis = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "bias": news_bias,
        "headline": "XAURIX Gold Analysis: " + technical["signal"],
        "summary": (
            "Rule-based analysis only. News sentiment is not AI. "
            "Verify all prices with your MT5 broker before trading."
        ),
        "drivers": drivers,
        "levels": [
            {"name": "Support", "price": technical.get("support")},
            {"name": "Resistance", "price": technical.get("resistance")}
        ],
        "scenarios": [
            "Bullish: wait for price confirmation and check MT5.",
            "Bearish: wait for price confirmation and check MT5."
        ],
        "signal": technical,
        "news_bias": news_bias,
        "news_score": news_score,
        "market": {
            "gold": get_market("GC=F"),
            "dollar_index": get_market("DX-Y.NYB"),
            "us_10y_yield": get_market("^TNX"),
            "gold_chart_source": symbol
        },
        "news": headlines,
        "risk_note": (
            "Demo testing only. Signals are experimental, not financial advice. "
            "Yahoo data may be delayed and may differ from your broker."
        )
    }

    with open("analysis.json", "w", encoding="utf-8") as file:
        json.dump(analysis, file, indent=2, ensure_ascii=False)

    print("XAURIX analysis.json created.")
    print("Signal:", technical["signal"])
    print("News bias:", news_bias)

if __name__ == "__main__":
    main()
