import os
import json
from datetime import datetime, timezone
import yfinance as yf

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
            {"name": "Materials", "ticker": "XLB"},
            {"name": "Real Estate", "ticker": "XLRE"},
            {"name": "Consumer Discretionary", "ticker": "XLY"},
            {"name": "Communication Services", "ticker": "XLC"},
        ],
    },
    "Global": {
        "indices": [{"name": "All-Country World", "ticker": "ACWI"}],
        "sectors": [
            {"name": "Consumer Staples", "ticker": "KXI"},
            {"name": "Healthcare", "ticker": "IXJ"},
            {"name": "Utilities", "ticker": "JXI"},
            {"name": "Technology", "ticker": "IXN"},
            {"name": "Financials", "ticker": "IXG"},
            {"name": "Energy", "ticker": "IXC"},
            {"name": "Industrials", "ticker": "EXI"},
            {"name": "Materials", "ticker": "MXI"},
            {"name": "Real Estate", "ticker": "REET"},
            {"name": "Consumer Discretionary", "ticker": "RXI"},
            {"name": "Communication Services", "ticker": "IXP"},
        ],
    },
    "UK": {
        "indices": [{"name": "FTSE 100 Proxy", "ticker": "ISF.L"}],
        "sectors": [
            {"name": "Consumer Staples", "ticker": ""},
            {"name": "Healthcare", "ticker": ""},
            {"name": "Utilities", "ticker": ""},
            {"name": "Technology", "ticker": ""},
            {"name": "Financials", "ticker": ""},
            {"name": "Energy", "ticker": ""},
            {"name": "Industrials", "ticker": ""},
            {"name": "Materials", "ticker": ""},
            {"name": "Real Estate", "ticker": ""},
            {"name": "Consumer Discretionary", "ticker": ""},
            {"name": "Communication Services", "ticker": ""},
        ],
    },
    "Canada": {
        "indices": [{"name": "TSX 60 Proxy", "ticker": "XIU.TO"}],
        "sectors": [
            {"name": "Consumer Staples", "ticker": "XST.TO"},
            {"name": "Healthcare", "ticker": ""},
            {"name": "Utilities", "ticker": "XUT.TO"},
            {"name": "Technology", "ticker": "XIT.TO"},
            {"name": "Financials", "ticker": "ZEB.TO"},
            {"name": "Energy", "ticker": "XEG.TO"},
            {"name": "Industrials", "ticker": "ZIN.TO"},
            {"name": "Materials", "ticker": "XMA.TO"},
            {"name": "Real Estate", "ticker": "XRE.TO"},
            {"name": "Consumer Discretionary", "ticker": ""},
            {"name": "Communication Services", "ticker": ""},
        ],
    },
    "Germany": {
        "indices": [{"name": "DAX Proxy", "ticker": "EXS1.DE"}],
        "sectors": [
            {"name": "Consumer Staples", "ticker": ""},
            {"name": "Healthcare", "ticker": ""},
            {"name": "Utilities", "ticker": ""},
            {"name": "Technology", "ticker": ""},
            {"name": "Financials", "ticker": ""},
            {"name": "Energy", "ticker": ""},
            {"name": "Industrials", "ticker": ""},
            {"name": "Materials", "ticker": ""},
            {"name": "Real Estate", "ticker": ""},
            {"name": "Consumer Discretionary", "ticker": ""},
            {"name": "Communication Services", "ticker": ""},
        ],
    },
    "Europe": {
        "indices": [{"name": "STOXX Europe 600 Proxy", "ticker": "EXSA.DE"}],
        "sectors": [
            {"name": "Consumer Staples", "ticker": "EXH3.DE"},
            {"name": "Healthcare", "ticker": "EXV4.DE"},
            {"name": "Utilities", "ticker": "EXH9.DE"},
            {"name": "Technology", "ticker": "EXV3.DE"},
            {"name": "Financials", "ticker": "EXV1.DE"},
            {"name": "Energy", "ticker": "EXH1.DE"},
            {"name": "Industrials", "ticker": "EXH4.DE"},
            {"name": "Materials", "ticker": "EXV6.DE"},
            {"name": "Real Estate", "ticker": "EXI5.DE"},
            {"name": "Consumer Discretionary", "ticker": "EXV5.DE"},
            {"name": "Communication Services", "ticker": "EXV2.DE"},
        ],
    },
}


PERIOD_DAYS = {"1D": 1, "1W": 5, "1M": 21, "3M": 63, "6M": 126}

def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def update_symbol_history(symbol, history):
    existing = history.get(symbol, {})
    period = "1mo" if len(existing) >= 260 else "2y"

    df = yf.Ticker(symbol).history(period=period, auto_adjust=True)
    for idx, row in df.iterrows():
        date_str = idx.strftime("%Y-%m-%d")
        if row["Close"] > 0:
            existing[date_str] = {
                "h": float(row["High"]),
                "l": float(row["Low"]),
                "c": float(row["Close"]),
                "v": float(row["Volume"]),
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

        for sec_item in groups["sectors"]:
            if not sec_item.get("ticker"):
                output["markets"][market]["sectors"].append(
                    {
                        "name": sec_item["name"],
                        "ticker": "N/A",
                        "unavailable": True,
                        "returns": {},
                        "flows": {},
                    }
                )
                continue
            try:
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
                else:
                    raise ValueError("Insufficient history")
            except Exception as e:
                print(f"Skipping {sec_item['ticker']}: {e}")
                output["markets"][market]["sectors"].append(
                    {
                        "name": sec_item["name"],
                        "ticker": sec_item["ticker"],
                        "unavailable": True,
                        "returns": {},
                        "flows": {},
                    }
                )

    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

if __name__ == "__main__":
    main()
