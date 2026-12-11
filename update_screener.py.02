import json
import re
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
SPECIAL_SECTORS = {"Financial Services", "Real Estate"}

def is_secondary_or_otc(sym, short_name, region_code):
    if not sym:
        return True
    s = sym.upper()
    name_up = (short_name or "").upper()
    # Exclude Canadian CDRs
    if s.endswith(".NE") or "CDR" in name_up:
        return True
    # Exclude 5-letter US OTC tickers ending in F or Y (e.g., NVSEF, RHHBF)
    if region_code == "us" and "." not in s and len(s) == 5 and s[-1] in {"F", "Y"}:
        return True
    # Exclude secondary voting class RO.SW in favour of flagship ROG.SW
    if s == "RO.SW":
        return True
    # Exclude secondary Alphabet class GOOG in favour of GOOGL
    if s == "GOOG":
        return True
    # Exclude obvious foreign secondary listings on Frankfurt/Xetra (.DE)
    if region_code == "de" and (name_up.endswith(" CO. R") or name_up.endswith(" CORP. R") or name_up.endswith(" INC. R")):
        return True
    return False

def run_screen(query, region_label, region_code, seen, candidates, limit=18, sort_field="returnonequity.lasttwelvemonths"):
    try:
        res = yf.screen(query, sortField=sort_field, sortAsc=False, size=limit)
        quotes = res.get("quotes", []) if isinstance(res, dict) else []
        for q in quotes:
            sym = q.get("symbol")
            short_name = q.get("shortName") or ""
            if sym and sym not in seen and not is_secondary_or_otc(sym, short_name, region_code):
                seen.add(sym)
                candidates.append({"ticker": sym, "region": region_label, "region_code": region_code})
    except Exception as e:
        print(f"Screen error for {region_label} ({region_code}): {e}")

def discover_candidates():
    """Discovers largest defensive mega-caps plus highest-ROE quality compounders across regions."""
    seen = set()
    candidates = []

    for reg in REGIONS:
        # Pass 1: Largest defensive mega-caps (> $10B, sorted by Market Cap)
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
                EquityQuery("gt", ["returnonequity.lasttwelvemonths", 8]),
                EquityQuery("btwn", ["peratio.lasttwelvemonths", 4, 45]),
            ],
        )
        run_screen(defensive_query, reg["label"], reg["code"], seen, candidates, limit=18, sort_field="intradaymarketcap")

        # Pass 2: Highest-ROE quality compounders across all sectors (> $10B)
        broad_query = EquityQuery(
            "and",
            [
                EquityQuery("eq", ["region", reg["code"]]),
                EquityQuery("gt", ["intradaymarketcap", 10_000_000_000]),
                EquityQuery("gt", ["returnonequity.lasttwelvemonths", 14]),
                EquityQuery("btwn", ["peratio.lasttwelvemonths", 4, 40]),
            ],
        )
        run_screen(broad_query, reg["label"], reg["code"], seen, candidates, limit=18, sort_field="returnonequity.lasttwelvemonths")

    return candidates

def get_series(df, row_names):
    if df is None or df.empty:
        return []
    for name in row_names:
        if name in df.index:
            vals = df.loc[name].dropna().tolist()
            if vals:
                return [float(v) for v in vals]
    return []

def compute_multiyear_roce(inc, bs):
    try:
        ebit_s = get_series(inc, ["EBIT", "Operating Income", "Total Operating Income As Reported"])
        assets_s = get_series(bs, ["Total Assets"])
        liab_s = get_series(bs, ["Current Liabilities", "Total Current Liabilities"])
        n = min(len(ebit_s), len(assets_s), len(liab_s), 4)
        roces = []
        for i in range(n):
            cap_emp = assets_s[i] - liab_s[i]
            if cap_emp > 0:
                roces.append((ebit_s[i] / cap_emp) * 100)
        if roces:
            return round(sum(roces) / len(roces), 1), round(roces[0], 1), len(roces)
    except Exception:
        pass
    return None, None, 0

def compute_fcf_stats(cf, inc, info, mkt_cap):
    try:
        fcf_s = get_series(cf, ["Free Cash Flow"])
        rev_s = get_series(inc, ["Total Revenue", "Operating Revenue"])

        latest_fcf = fcf_s[0] if fcf_s else info.get("freeCashflow")
        latest_rev = rev_s[0] if rev_s else info.get("totalRevenue")

        fcf_margin = round((latest_fcf / latest_rev) * 100, 1) if (latest_fcf is not None and latest_rev and latest_rev > 0) else None
        fcf_yield = round((latest_fcf / mkt_cap) * 100, 2) if (latest_fcf is not None and mkt_cap and mkt_cap > 0) else None

        years_checked = min(len(fcf_s), 4)
        pos_years = sum(1 for x in fcf_s[:years_checked] if x > 0)
        return fcf_margin, fcf_yield, pos_years, years_checked
    except Exception:
        return None, None, 0, 0

def compute_margin_trend(inc):
    try:
        gp_s = get_series(inc, ["Gross Profit"])
        rev_s = get_series(inc, ["Total Revenue", "Operating Revenue"])
        n = min(len(gp_s), len(rev_s), 3)
        margins = [(gp_s[i] / rev_s[i]) * 100 for i in range(n) if rev_s[i] > 0]
        if len(margins) >= 2:
            diff = margins[0] - margins[-1]
            if diff >= 1.5:
                return "Improving"
            elif diff <= -1.5:
                return "Falling"
            return "Stable"
    except Exception:
        pass
    return "—"

def compute_balance_sheet_metrics(inc, bs, info):
    try:
        ebit_s = get_series(inc, ["EBIT", "Operating Income"])
        int_s = get_series(inc, ["Interest Expense", "Interest Expense Non Operating"])
        ebitda = info.get("ebitda")
        total_debt = info.get("totalDebt")
        total_cash = info.get("totalCash") or 0

        net_debt_ebitda = None
        if total_debt is not None and ebitda and ebitda > 0:
            net_debt_ebitda = round((total_debt - total_cash) / ebitda, 2)

        int_cov = None
        if ebit_s and int_s and abs(int_s[0]) > 0:
            int_cov = round(ebit_s[0] / abs(int_s[0]), 1)

        ev = info.get("enterpriseValue")
        ev_ebit = round(ev / ebit_s[0], 1) if (ev and ebit_s and ebit_s[0] > 0) else None

        return net_debt_ebitda, int_cov, ev_ebit
    except Exception:
        return None, None, None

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
    mkt_cap_b = round(mkt_cap / 1_000_000_000, 1) if mkt_cap else None

    inc = t.income_stmt
    bs = t.balance_sheet
    cf = t.cashflow

    avg_roce, latest_roce, roce_yrs = compute_multiyear_roce(inc, bs)
    fcf_margin, fcf_yield, fcf_pos_yrs, fcf_tot_yrs = compute_fcf_stats(cf, inc, info, mkt_cap)
    margin_trend = compute_margin_trend(inc)
    net_debt_ebitda, int_cov, ev_ebit = compute_balance_sheet_metrics(inc, bs, info)

    gross_margin = round(info["grossMargins"] * 100, 1) if info.get("grossMargins") is not None else None
    roe = round(info["returnOnEquity"] * 100, 1) if info.get("returnOnEquity") is not None else None
    trailing_pe = round(info["trailingPE"], 1) if info.get("trailingPE") else None
    forward_pe = round(info["forwardPE"], 1) if info.get("forwardPE") else None
    peg = round(info["pegRatio"], 2) if info.get("pegRatio") else None

    rev_growth = round(info["revenueGrowth"] * 100, 1) if info.get("revenueGrowth") is not None else None
    earn_growth = round(info["earningsGrowth"] * 100, 1) if info.get("earningsGrowth") is not None else None
    debt_to_equity = round(info["debtToEquity"], 1) if info.get("debtToEquity") is not None else None
    div_yield = round(info["dividendYield"], 2) if info.get("dividendYield") is not None else None
    ytd_change = compute_ytd_change(t)

    rec_key = (info.get("recommendationKey") or "none").replace("_", " ").title()
    analyst_count = info.get("numberOfAnalystOpinions") or 0
    target_price = info.get("targetMeanPrice")
    upside = round(((target_price - price) / price) * 100, 1) if (price and target_price and price > 0) else None

    # Pre-scoring red-flag audit
    flags = []
    is_special = sector in SPECIAL_SECTORS
    if is_special:
        flags.append("Sector-Specific Balance Sheet")
    else:
        if fcf_tot_yrs >= 3 and fcf_pos_yrs <= 1:
            flags.append("Inconsistent FCF")
        if (net_debt_ebitda is not None and net_debt_ebitda > 3.8) or (int_cov is not None and int_cov < 2.5):
            flags.append("High Leverage / Low Coverage")
    if earn_growth is not None and earn_growth < -10:
        flags.append("Earnings Deterioration")
    if (forward_pe is not None and forward_pe > 35) or (fcf_yield is not None and fcf_yield < 2.0 and not is_special):
        flags.append("Rich Valuation")

    return {
        "ticker": ticker,
        "name": name,
        "region": item["region"],
        "sector": sector,
        "is_defensive_large": bool(mkt_cap >= 10_000_000_000 and sector in DEFENSIVE_SECTORS),
        "is_special_sector": is_special,
        "market_cap_b": mkt_cap_b,
        "price": round(price, 2) if price else None,
        "avg_roce": avg_roce,
        "latest_roce": latest_roce,
        "roe": roe,
        "fcf_margin": fcf_margin,
        "fcf_yield": fcf_yield,
        "fcf_pos_yrs": fcf_pos_yrs,
        "fcf_tot_yrs": fcf_tot_yrs,
        "gross_margin": gross_margin,
        "margin_trend": margin_trend,
        "trailing_pe": trailing_pe,
        "forward_pe": forward_pe,
        "peg": peg,
        "ev_ebit": ev_ebit,
        "rev_growth": rev_growth,
        "earn_growth": earn_growth,
        "net_debt_ebitda": net_debt_ebitda,
        "int_cov": int_cov,
        "debt_to_equity": debt_to_equity,
        "div_yield": div_yield,
        "ytd_change": ytd_change,
        "analyst_rating": rec_key,
        "analyst_count": analyst_count,
        "target_upside": upside,
        "flags": flags,
    }

def score_band(total):
    if total >= 85:
        return "Excellent Candidate"
    if total >= 75:
        return "Strong Candidate"
    if total >= 65:
        return "Worth Investigating"
    if total >= 50:
        return "Significant Weaknesses"
    return "Generally Avoid"

def canonical_name(name, ticker):
    clean = name.lower()
    clean = re.sub(r"\b(plc|inc|corp|corporation|co\.?|ltd|limited|ag|se|sa|nv|ab|asa|holding|holdings|group|the)\b", "", clean)
    clean = re.sub(r"\b(ser\.?\s*[ab]|class\s*[ab]|ps|i|r|n)\s*$", "", clean)
    clean = re.sub(r"[^a-z0-9]+", " ", clean).strip()
    return clean if clean else ticker.lower()

def listing_priority(r):
    # Prefer home exchange over .DE foreign cross-listings, and larger market cap
    is_foreign_de = 1 if (r["ticker"].endswith(".DE") and r["name"].upper().endswith(" R")) else 0
    return (-is_foreign_de, r["market_cap_b"] or 0)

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

    # Deduplicate share classes & cross-listed companies before computing medians & scores
    deduped = {}
    for r in results:
        key = canonical_name(r["name"], r["ticker"])
        if key not in deduped or listing_priority(r) > listing_priority(deduped[key]):
            deduped[key] = r
    results = list(deduped.values())

    sector_pes = {}
    sector_gms = {}
    for r in results:
        if r["forward_pe"] and 0 < r["forward_pe"] < 150:
            sector_pes.setdefault(r["sector"], []).append(r["forward_pe"])
        if r["gross_margin"] is not None and r["gross_margin"] > 0:
            sector_gms.setdefault(r["sector"], []).append(r["gross_margin"])

    sector_medians = {sec: round(statistics.median(vals), 1) for sec, vals in sector_pes.items() if vals}
    gm_medians = {sec: round(statistics.median(vals), 1) for sec, vals in sector_gms.items() if vals}

    def scale_pts(val, low, high, max_pts, invert=False):
        if val is None:
            return 0
        if invert:
            if val <= high:
                return max_pts
            if val >= low:
                return 0
            return round(((low - val) / (low - high)) * max_pts)
        if val >= high:
            return max_pts
        if val <= low:
            return 0
        return round(((val - low) / (high - low)) * max_pts)

    for r in results:
        sec_pe = sector_medians.get(r["sector"])
        sec_gm = gm_medians.get(r["sector"])
        r["sector_median_pe"] = sec_pe
        r["sector_median_gm"] = sec_gm

        # --- PART 1: QUALITY SCORE (0-70 pts, calibrated for blue-chip defensives) ---
        # 1. Multi-Year ROCE (20 pts: scales smoothly from 6% to 22%, or 5% to 14% for Utilities)
        roce_val = r["avg_roce"] if r["avg_roce"] is not None else r["latest_roce"]
        roce_low, roce_high = (5, 14) if r["sector"] == "Utilities" else (6, 22)
        q_roce = scale_pts(roce_val, roce_low, roce_high, 20)

        # 2. Free Cash Flow Generation & Consistency (20 pts: 15 pts margin + 5 pts consistency)
        q_fcf = scale_pts(r["fcf_margin"], 2, 16, 15)
        if r["fcf_tot_yrs"] > 0:
            q_fcf += round((r["fcf_pos_yrs"] / r["fcf_tot_yrs"]) * 5)

        # 3. Sector-Relative Gross Margin & Trend (10 pts)
        q_gm = 0
        if r["gross_margin"] is not None and sec_gm and sec_gm > 0:
            gm_ratio = r["gross_margin"] / sec_gm
            q_gm = scale_pts(gm_ratio, 0.70, 1.25, 8)
            if r["margin_trend"] == "Improving":
                q_gm += 2
            elif r["margin_trend"] == "Stable":
                q_gm += 1

        # 4. Balanced Growth (10 pts: calibrated to 0-10% EPS & 0-8% Revenue for steady compounders)
        q_growth = scale_pts(r["earn_growth"], 0, 10, 5) + scale_pts(r["rev_growth"], 0, 8, 5)

        # 5. Balance Sheet Safety (10 pts: calibrated to 4.0x -> 1.2x Net Debt/EBITDA + Interest Coverage)
        q_bs = 0
        if r["net_debt_ebitda"] is not None:
            q_bs += scale_pts(r["net_debt_ebitda"], 4.0, 1.2, 5, invert=True)
        elif r["debt_to_equity"] is not None:
            q_bs += scale_pts(r["debt_to_equity"], 160, 40, 5, invert=True)

        if r["int_cov"] is not None:
            q_bs += scale_pts(r["int_cov"], 2.0, 10.0, 5)
        elif r["debt_to_equity"] is not None and r["debt_to_equity"] < 90:
            q_bs += 3

        q_score = min(70, q_roce + q_fcf + q_gm + q_growth + q_bs)

        # --- PART 2: VALUATION SCORE (0-30 pts, calibrated) ---
        # 6. Forward P/E vs Sector Median (10 pts)
        v_pe = 0
        if r["forward_pe"] and sec_pe and sec_pe > 0:
            pe_ratio_to_sec = r["forward_pe"] / sec_pe
            v_pe = scale_pts(pe_ratio_to_sec, 1.30, 0.70, 10, invert=True)

        # 7. EV/EBIT & Forward vs Trailing P/E (10 pts)
        v_ev = scale_pts(r["ev_ebit"], 23, 10, 7, invert=True)
        if r["forward_pe"] and r["trailing_pe"] and r["forward_pe"] < r["trailing_pe"]:
            v_ev += 3

        # 8. Free Cash Flow Yield (10 pts: calibrated to 1.8% -> 6.0% for blue-chip defensives)
        v_fy = scale_pts(r["fcf_yield"], 1.8, 6.0, 10)

        v_score = min(30, v_pe + v_ev + v_fy)

        total_score = q_score + v_score
        r["quality_score"] = q_score
        r["value_score"] = v_score
        r["score"] = total_score
        r["band"] = score_band(total_score)

    results.sort(key=lambda x: (x["score"], x["value_score"], x["is_defensive_large"]), reverse=True)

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
