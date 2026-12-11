import json
from datetime import datetime, timezone
import statistics
import yfinance as yf
from yfinance import EquityQuery

OUTPUT_FILE = "screener_data.json"

REGIONS = [
    {"label": "UK", "code": "gb"},
    {"label": "USA", "code": "us"},
    {"label": "Europe", "code": "de"},
    {"label": "Europe", "code": "fr"},
    {"label": "Europe", "code": "nl"},
    {"label": "Europe", "code": "ch"},
    {"label": "Europe", "code": "se"},
    {"label": "Canada", "code": "ca"},
]

DEFENSIVE_SECTORS = {"Consumer Defensive", "Consumer Staples", "Healthcare", "Utilities"}


def run_screen(query, region_label, seen, candidates, limit=30):
    try:
        res = yf.screen(query, sortField="returnonequity.lasttwelvemonths", sortAsc=False, size=limit)
        quotes = res.get("quotes", []) if isinstance(res, dict) else []
        for q in quotes:
            sym = q.get("symbol")
            if sym and sym not in seen:
                seen.add(sym)
                candidates.append({"ticker": sym, "region": region_label})
    except Exception as e:
        print(f"Screen error for {region_label}: {e}")


def discover_candidates():
    """Discovers large-cap defensive leaders plus top all-sector quality compounders across regions."""
    seen = set()
    candidates = []

    for reg in REGIONS:
        # Pass 1: Large-cap defensive sectors (> $10B market cap)
        defensive_query = EquityQuery(
            "and",
            [
                EquityQuery("eq", ["region", reg["code"]]),
                EquityQuery("gt", ["intradaymarketcap", 10_000_000_000]),
                EquityQuery(
                    "or",
                    [
                        EquityQuery("eq", ["sector", "Consumer Defensive"]),
                        EquityQuery("eq", ["sector", "Healthcare"]),
                        EquityQuery("eq", ["sector", "Utilities"]),
                    ],
                ),
                EquityQuery("gt", ["returnonequity.lasttwelvemonths", 10]),
                EquityQuery("btwn", ["peratio.lasttwelvemonths", 4, 38]),
            ],
        )
        run_screen(defensive_query, reg["label"], seen, candidates, limit=20)

        # Pass 2: Broad quality & value across all sectors (> $2B market cap)
        broad_query = EquityQuery(
            "and",
            [
                EquityQuery("eq", ["region", reg["code"]]),
                EquityQuery("gt", ["intradaymarketcap", 2_000_000_000]),
                EquityQuery("gt", ["returnonequity.lasttwelvemonths", 14]),
                EquityQuery("gt", ["grossprofitmargin.lasttwelvemonths", 25]),
                EquityQuery("btwn", ["peratio.lasttwelvemonths", 4, 35]),
            ],
        )
        run_screen(broad_query, reg["label"], seen, candidates, limit=25)

    return candidates


def safe_get(df, row_names):
    if df is None or df.empty:
        return None
    for name in row_names:
        if name in df.index:
            val = df.loc[name].dropna()
            if not val.empty:
                return float(val.iloc[0])
    return None


def compute_roce(t):
    try:
        inc = t.income_stmt
        bs = t.balance_sheet
        ebit = safe_get(inc, ["EBIT", "Operating Income", "Total Operating Income As Reported"])
        total_assets = safe_get(bs, ["Total Assets"])
        curr_liab = safe_get(bs, ["Current Liabilities", "Total Current Liabilities"])
        if ebit is not None and total_assets is not None and curr_liab is not None:
            cap_employed = total_assets - curr_liab
            if cap_employed > 0:
                return round((ebit / cap_employed) * 100, 1)
    except Exception:
        pass
    return None


def compute_fcf_margin(t, info):
    try:
        fcf = info.get("freeCashflow")
        rev = info.get("totalRevenue")
        if fcf is None:
            cf = t.cashflow
            fcf = safe_get(cf, ["Free Cash Flow"])
        if rev is None:
            inc = t.income_stmt
            rev = safe_get(inc, ["Total Revenue", "Operating Revenue"])
        if fcf is not None and rev is not None and rev > 0:
            return round((fcf / rev) * 100, 1)
    except Exception:
        pass
    return None


def compute_ytd_change(t):
    try:
        hist = t.history(period="ytd", auto_adjust=True)
        if hist is not None and len(hist) >= 2:
            start_close = float(hist["Close"].iloc[0])
            end_close = float(hist["Close"].iloc[-1])
            if start_close > 0:
                return round(((end_close - start_close) / start_close) * 100, 2)
    except Exception:
        pass
    return None


def analyze_stock(item):
    ticker = item["ticker"]
    t = yf.Ticker(ticker)
    info = t.info or {}

    name = info.get("shortName") or info.get("longName") or ticker
    sector = info.get("sector") or "Other"
    price = info.get("currentPrice") or info.get("regularMarketPrice")
    mkt_cap = info.get("marketCap") or 0
    mkt_cap_b = round(mkt_cap / 1_000_000_000, 2) if mkt_cap else None

    is_large_cap = mkt_cap >= 10_000_000_000
    is_defensive = sector in DEFENSIVE_SECTORS

    roce = compute_roce(t)
    fcf_margin = compute_fcf_margin(t, info)
    gross_margin = round(info["grossMargins"] * 100, 1) if info.get("grossMargins") is not None else None
    op_margin = round(info["operatingMargins"] * 100, 1) if info.get("operatingMargins") is not None else None
    roe = round(info["returnOnEquity"] * 100, 1) if info.get("returnOnEquity") is not None else None

    forward_pe = round(info["forwardPE"], 1) if info.get("forwardPE") else None
    rev_growth = round(info["revenueGrowth"] * 100, 1) if info.get("revenueGrowth") is not None else None
    earn_growth = round(info["earningsGrowth"] * 100, 1) if info.get("earningsGrowth") is not None else None
    debt_to_equity = round(info["debtToEquity"], 1) if info.get("debtToEquity") is not None else None
    div_yield = round(info["dividendYield"] * 100, 2) if info.get("dividendYield") is not None else None
    ytd_change = compute_ytd_change(t)

    rec_key = (info.get("recommendationKey") or "none").replace("_", " ").title()
    analyst_count = info.get("numberOfAnalystOpinions") or 0
    target_price = info.get("targetMeanPrice")
    upside = None
    if price and target_price and price > 0:
        upside = round(((target_price - price) / price) * 100, 1)

    return {
        "ticker": ticker,
        "name": name,
        "region": item["region"],
        "sector": sector,
        "is_defensive_large": bool(is_large_cap and is_defensive),
        "market_cap_b": mkt_cap_b,
        "price": round(price, 2) if price else None,
        "roce": roce,
        "fcf_margin": fcf_margin,
        "gross_margin": gross_margin,
        "op_margin": op_margin,
        "roe": roe,
        "forward_pe": forward_pe,
        "rev_growth": rev_growth,
        "earn_growth": earn_growth,
        "debt_to_equity": debt_to_equity,
        "div_yield": div_yield,
        "ytd_change": ytd_change,
        "analyst_rating": rec_key,
        "analyst_count": analyst_count,
        "target_upside": upside,
    }


def main():
    candidates = discover_candidates()
    results = []
    for item in candidates:
        try:
            data = analyze_stock(item)
            if data["price"] is not None:
                results.append(data)
        except Exception as e:
            print(f"Skipping {item['ticker']}: {e}")

    sector_pes = {}
    for r in results:
        if r["forward_pe"] and 0 < r["forward_pe"] < 150:
            sector_pes.setdefault(r["sector"], []).append(r["forward_pe"])

    sector_medians = {
        sec: round(statistics.median(vals), 1) for sec, vals in sector_pes.items() if vals
    }

    for r in results:
        sec_med = sector_medians.get(r["sector"])
        r["sector_median_pe"] = sec_med
        score = 0

        # ROCE (Utilities get credit at 11%+, others at 15%+)
        roce_target = 11 if r["sector"] == "Utilities" else 15
        if r["roce"] is not None and r["roce"] >= roce_target:
            score += 25
        elif r["roce"] is not None and r["roce"] >= 10:
            score += 12

        # FCF Margin (>= 8% full points)
        if r["fcf_margin"] is not None and r["fcf_margin"] >= 8:
            score += 20
        elif r["fcf_margin"] is not None and r["fcf_margin"] >= 4:
            score += 10

        # Gross Margin (>= 35% full points)
        if r["gross_margin"] is not None and r["gross_margin"] >= 35:
            score += 15
        elif r["gross_margin"] is not None and r["gross_margin"] >= 20:
            score += 8

        # Forward P/E vs Sector Median
        if r["forward_pe"] and sec_med and r["forward_pe"] <= sec_med:
            score += 20
        elif r["forward_pe"] and sec_med and r["forward_pe"] <= sec_med * 1.15:
            score += 10

        # Forecast / Growth
        if (r["earn_growth"] is not None and r["earn_growth"] > 5) or (
            r["rev_growth"] is not None and r["rev_growth"] > 5
        ):
            score += 10

        # Balance Sheet Safety (Debt / Equity < 100%)
        if r["debt_to_equity"] is not None and r["debt_to_equity"] < 100:
            score += 10

        r["score"] = score

    results.sort(key=lambda x: (x["score"], x["is_defensive_large"]), reverse=True)

    output = {
        "last_updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "scanned_count": len(results),
        "sector_medians": sector_medians,
        "stocks": results,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)


if __name__ == "__main__":
    main()
