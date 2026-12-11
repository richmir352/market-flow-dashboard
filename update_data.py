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
        ],
    },
        "Global": {
        "indices": [{"name": "All-Country World", "ticker": "ACWI"}],
        "sectors": [
            {"name": "Global Consumer Staples", "ticker": "KXI"},
            {"name": "Global Healthcare", "ticker": "IXJ"},
            {"name": "Global Utilities", "ticker": "JXI"},
            {"name": "Global Technology", "ticker": "IXN"},
            {"name": "Global Financials", "ticker": "IXG"},
            {"name": "Global Energy", "ticker": "IXC"},
            {"name": "Global Industrials", "ticker": "EXI"},
            {"name": "Global Materials", "ticker": "MXI"},
        ],
    },
    "UK": {
        "indices": [{"name": "FTSE 100 Proxy", "ticker": "ISF.L"}],
        "sectors": [],
    },
        "Canada": {
        "indices": [{"name": "TSX 60 Proxy", "ticker": "XIU.TO"}],
        "sectors": [
            {"name": "Canadian Banks", "ticker": "ZEB.TO"},
            {"name": "Canadian Energy", "ticker": "XEG.TO"},
            {"name": "Canadian Utilities", "ticker": "XUT.TO"},
            {"name": "Canadian Materials", "ticker": "XMA.TO"},
            {"name": "Canadian Tech", "ticker": "XIT.TO"},
            {"name": "Canadian REITs", "ticker": "XRE.TO"},
            {"name": "Canadian Staples", "ticker": "XST.TO"},
            {"name": "Canadian Industrials", "ticker": "ZIN.TO"},
            {"name": "Canadian Healthcare", "ticker": ""},
            {"name": "Canadian Consumer Discretionary", "ticker": ""},
            {"name": "Canadian Communication Services", "ticker": ""},
        ],
    },
    "Germany": {
        "indices": [{"name": "DAX Proxy", "ticker": "EXS1.DE"}],
        "sectors": [],
    },
    "Europe": {
        "indices": [{"name": "STOXX Europe 600", "ticker": "EXSA.DE"}],
        "sectors": [
            {"name": "Europe Banks", "ticker": "EXV1.DE"},
            {"name": "Europe Healthcare", "ticker": "EXV4.DE"},
            {"name": "Europe Technology", "ticker": "EXV3.DE"},
            {"name": "Europe Oil & Gas", "ticker": "EXH1.DE"},
            {"name": "Europe Utilities", "ticker": "EXH9.DE"},
            {"name": "Europe Financial Services", "ticker": "EXH2.DE"},
            {"name": "Europe Industrials", "ticker": "EXH4.DE"},
            {"name": "Europe Basic Resources", "ticker": "EXV6.DE"},
            {"name": "Europe Food & Beverage", "ticker": "EXH3.DE"},
            {"name": "Europe Telecoms", "ticker": "EXV2.DE"},
            {"name": "Europe Real Estate", "ticker": ""},
            {"name": "Europe Consumer Discretionary", "ticker": ""},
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

                continue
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


    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

if __name__ == "__main__":
    main()
