import os
import json
import time
from datetime import datetime, timezone
import urllib.request

API_KEY = os.environ.get("ALPHA_VANTAGE_KEY")
HISTORY_FILE = "history_cache.json"
OUTPUT_FILE = "market_data.json"
MAX_HISTORY_DAYS = 400

TICKERS = {
    "USA": {
        "indices": [
            {"name": "S&P 500 Proxy", "ticker": "SPY"},
            {"name": "Nasdaq 100 Proxy", "ticker": "QQQ"},
            {"name": "Russell 2000 Proxy", "ticker": "IWM"},
        ],
        "sectors": [
            {"name": "Consumer Staples", "ticker": "XLP"},
            {"name": "Healthcare", "ticker": "XLV"},
            {"name": "Utilities", "ticker": "XLU"},
            {"name": "Technology", "ticker": "XLK"},
            {"name": "Financials", "ticker": "XLF"},
            {"name": "Energy", "ticker": "XLE"},
            {"name": "Industrials", "ticker": "XLI"},
        ],
    },
    "Global": {
        "indices": [{"name": "All-Country World", "ticker": "ACWI"}],
        "sectors": [
            {"name": "Global Healthcare", "ticker": "IXJ"},
            {"name": "Global Tech", "ticker": "IXN"},
            {"name": "Global Financials", "ticker": "IXG"},
        ],
    },
    "UK": {"indices": [{"name": "MSCI UK Proxy", "ticker": "EWU"}], "sectors": []},
    "Canada": {"indices": [{"name": "MSCI Canada Proxy", "ticker": "EWC"}], "sectors": []},
    "Germany": {"indices": [{"name": "MSCI Germany Proxy", "ticker": "EWG"}], "sectors": []},
    "Europe": {"indices": [{"name": "FTSE Europe Proxy", "ticker": "VGK"}], "sectors": []},
}

PERIOD_DAYS = {"1D": 1, "1W": 5, "1M": 21, "3M": 63, "6M": 126}


def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def update_symbol_history(symbol, history):
    existing = history.get(symbol, {})
    mode = "compact" if len(existing) >= 260 else "full"

    host = "www.alphavantage.co"
    path = "/query?function=TIME_SERIES_DAILY&symbol="
    url = "https://" + host + path + symbol + "&outputsize=" + mode + "&apikey=" + API_KEY


    req = urllib.request.urlopen(url, timeout=30)
    data = json.loads(req.read().decode("utf-8"))

    if "Note" in data or "Information" in data:
        print(f"API notice for {symbol}: {data.get('Note') or data.get('Information')}")

    ts = data.get("Time Series (Daily)", {})

    for date_str, bar in ts.items():
        existing[date_str] = {
            "h": float(bar["2. high"]),
            "l": float(bar["3. low"]),
            "c": float(bar["4. close"]),
            "v": float(bar["5. volume"]),
        }

    sorted_dates = sorted(existing.keys(), reverse=True)[:MAX_HISTORY_DAYS]
    history[symbol] = {d: existing[d] for d in sorted_dates}
    return sorted_dates, history[symbol]


def compute_metrics(dates, bars):
    if len(dates) < 2:
        return None
    latest_date = dates[0]
    latest_close = bars[latest_date]["c"]
    current_year = latest_date[:4]

    ytd_idx = len(dates) - 1
    for i, d in enumerate(dates):
        if not d.startswith(current_year):
            ytd_idx = i
            break
    ytd_base = bars[dates[ytd_idx]]["c"]

    returns = {}
    flows = {}

    for label, offset in PERIOD_DAYS.items():
        idx = min(offset, len(dates) - 1)
        prev_close = bars[dates[idx]]["c"]
        returns[label] = round(((latest_close - prev_close) / prev_close) * 100, 2)

        net_flow = 0.0
        for i in range(idx):
            b = bars[dates[i]]
            mf_mult = ((b["c"] - b["l"]) - (b["h"] - b["c"])) / (b["h"] - b["l"]) if b["h"] != b["l"] else 0.0
            net_flow += (mf_mult * b["v"] * b["c"]) / 1_000_000.0
        flows[label] = round(net_flow, 1)

    returns["YTD"] = round(((latest_close - ytd_base) / ytd_base) * 100, 2)
    ytd_flow = 0.0
    for i in range(ytd_idx):
        b = bars[dates[i]]
        mf_mult = ((b["c"] - b["l"]) - (b["h"] - b["c"])) / (b["h"] - b["l"]) if b["h"] != b["l"] else 0.0
        ytd_flow += (mf_mult * b["v"] * b["c"]) / 1_000_000.0
    flows["YTD"] = round(ytd_flow, 1)

    return returns, flows


def main():
    if not API_KEY:
        raise RuntimeError("ALPHA_VANTAGE_KEY secret is missing or empty.")

    history = load_history()
    output = {
        "timestamp": int(datetime.now(timezone.utc).timestamp() * 1000),
        "last_updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "markets": {},
    }

    for market, groups in TICKERS.items():
        output["markets"][market] = {"indices": [], "sectors": []}
        for idx_item in groups["indices"]:
            dates, bars = update_symbol_history(idx_item["ticker"], history)
            res = compute_metrics(dates, bars)
            if res:
                output["markets"][market]["indices"].append(
                    {"name": idx_item["name"], "ticker": idx_item["ticker"], "returns": res[0]}
                )
            time.sleep(13)

        for sec_item in groups["sectors"]:
            dates, bars = update_symbol_history(sec_item["ticker"], history)
            res = compute_metrics(dates, bars)
            if res:
                output["markets"][market]["sectors"].append(
                    {
                        "name": sec_item["name"],
                        "ticker": sec_item["ticker"],
                        "returns": res[0],
                        "flows": res[1],
                    }
                )
            time.sleep(13)

    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)


if __name__ == "__main__":
    main()
