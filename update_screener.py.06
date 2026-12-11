import json
import math
import re
from datetime import datetime, timezone
import yfinance as yf
from yfinance import EquityQuery

OUTPUT_FILE = "screener_data.json"

REGIONS = [
    {"label": "UK", "code": "gb", "suffixes": (".L",)},
    {"label": "USA", "code": "us", "suffixes": None},
    {"label": "Europe", "code": "de", "suffixes": (".DE", ".PA", ".AS", ".MC", ".MI", ".SW", ".ST", ".CO", ".HE", ".BR", ".VI", ".OL")},
    {"label": "Canada", "code": "ca", "suffixes": (".TO",)},
]

DEFENSIVE_SECTORS = {"Consumer Defensive", "Healthcare", "Utilities"}

# Only allow primary home exchanges per region (blocks .XC Cboe UK, .IL IOB foreign listings, .NE CDRs, etc.)
ALLOWED_UK_SUFFIXES = (".L",)
ALLOWED_CA_SUFFIXES = (".TO",)
ALLOWED_EU_SUFFIXES = (".DE", ".PA", ".AS", ".MC", ".MI", ".SW", ".ST", ".CO", ".HE", ".BR", ".VI", ".OL")

def is_valid_primary_ticker(sym, short_name, region_label):
    if not sym:
        return False
    u_sym = sym.upper()
    u_name = (short_name or "").upper()
    if "CDR" in u_name or u_sym.endswith(".NE") or u_sym.endswith(".XC") or u_sym.endswith(".IL"):
        return False
    if region_label == "UK":
        return u_sym.endswith(ALLOWED_UK_SUFFIXES)
    if region_label == "Canada":
        return u_sym.endswith(ALLOWED_CA_SUFFIXES)
    if region_label == "Europe":
        # Exclude secondary foreign listings on German exchanges (e.g., "COLGATE-PALMOLIVE CO. R")
        if u_sym.endswith(".DE") and (u_name.endswith(" R") or u_name.endswith(". R") or "CO. R" in u_name):
            return False
        return u_sym.endswith(ALLOWED_EU_SUFFIXES)
    if region_label == "USA":
        # Exclude dot-suffixed tickers and 5-letter OTC foreign tickers ending in F or Y
        if "." in u_sym:
            return False
        if len(u_sym) == 5 and u_sym[-1] in ("F", "Y"):
            return False
        return True
    return True

def run_screen(query, region_label, seen, candidates, limit=20, sort_field="returnonequity.lasttwelvemonths"):
    try:
        res = yf.screen(query, sortField=sort_field, sortAsc=False, size=limit)
        quotes = res.get("quotes", []) if isinstance(res, dict) else []
        for q in quotes:
            sym = q.get("symbol")
            short_name = q.get("shortName") or ""
            if is_valid_primary_ticker(sym, short_name, region_label) and sym not in seen:
                seen.add(sym)
                candidates.append({"ticker": sym, "region": region_label})
    except Exception as e:
        print(f"Screen error for {region_label}: {e}")

def discover_candidates():
    """Discovers largest defensive mega-caps plus highest-ROE quality compounders across primary home exchanges."""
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
        run_screen(defensive_query, reg["label"], seen, candidates, limit=20, sort_field="intradaymarketcap")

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
        run_screen(broad_query, reg["label"], seen, candidates, limit=20, sort_field="returnonequity.lasttwelvemonths")

    return candidates

def safe_num(val):
    if val is None:
        return None
    try:
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except Exception:
        return None

def get_row(df, keys):
    if df is None or df.empty:
        return None
    for k in keys:
        if k in df.index:
            return df.loc[k]
    return None

def compute_multi_year_roce_and_fcf(t):
    """Computes up to 4-year average ROCE, latest FY ROCE, FCF margin, FCF consistency, and margin trend."""
    try:
        inc = t.income_stmt
        bs = t.balance_sheet
        cf = t.cashflow
    except Exception:
        return None, None, None, 0, 0, "Unknown", None

    ebit_row = get_row(inc, ["EBIT", "Operating Income"])
    ta_row = get_row(bs, ["Total Assets"])
    cl_row = get_row(bs, ["Current Liabilities", "Total Current Liabilities"])
    int_row = get_row(inc, ["Interest Expense", "Interest Expense Non Operating"])
    gp_row = get_row(inc, ["Gross Profit"])
    rev_row = get_row(inc, ["Total Revenue", "Operating Revenue"])
    fcf_row = get_row(cf, ["Free Cash Flow"])
    ocf_row = get_row(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
    capex_row = get_row(cf, ["Capital Expenditure", "Purchase Of PPE"])

    roce_vals = []
    if ebit_row is not None and ta_row is not None and cl_row is not None:
        common_cols = [c for c in ebit_row.index if c in ta_row.index and c in cl_row.index][:4]
        for col in common_cols:
            ebit = safe_num(ebit_row[col])
            ta = safe_num(ta_row[col])
            cl = safe_num(cl_row[col])
            if ebit is not None and ta is not None and cl is not None and (ta - cl) > 0:
                roce_vals.append((ebit / (ta - cl)) * 100.0)

    avg_roce = round(sum(roce_vals) / len(roce_vals), 1) if roce_vals else None
    latest_roce = round(roce_vals[0], 1) if roce_vals else None

    # Interest coverage from latest fiscal year
    int_cov = None
    if ebit_row is not None and int_row is not None and len(ebit_row.index) > 0:
        col0 = ebit_row.index[0]
        if col0 in int_row.index:
            ebit0 = safe_num(ebit_row[col0])
            int0 = safe_num(int_row[col0])
            if ebit0 is not None and int0 is not None and abs(int0) > 0:
                int_cov = round(ebit0 / abs(int0), 1)

    # Gross margin trend over available years
    margin_trend = "Stable"
    if gp_row is not None and rev_row is not None:
        gm_cols = [c for c in gp_row.index if c in rev_row.index][:3]
        gms = []
        for col in gm_cols:
            gp = safe_num(gp_row[col])
            rv = safe_num(rev_row[col])
            if gp is not None and rv is not None and rv > 0:
                gms.append((gp / rv) * 100.0)
        if len(gms) >= 2:
            diff = gms[0] - gms[-1]
            if diff >= 1.5:
                margin_trend = "Improving"
            elif diff <= -1.5:
                margin_trend = "Falling"

    # Multi-year FCF consistency & latest FCF margin
    fcf_pos_yrs = 0
    fcf_tot_yrs = 0
    latest_fcf = None

    if fcf_row is not None:
        cols = list(fcf_row.index)[:4]
        for idx, col in enumerate(cols):
            val = safe_num(fcf_row[col])
            if val is not None:
                fcf_tot_yrs += 1
                if val > 0:
                    fcf_pos_yrs += 1
                if idx == 0:
                    latest_fcf = val
    elif ocf_row is not None and capex_row is not None:
        cols = [c for c in ocf_row.index if c in capex_row.index][:4]
        for idx, col in enumerate(cols):
            ocf = safe_num(ocf_row[col])
            cap = safe_num(capex_row[col])
            if ocf is not None and cap is not None:
                val = ocf - abs(cap)
                fcf_tot_yrs += 1
                if val > 0:
                    fcf_pos_yrs += 1
                if idx == 0:
                    latest_fcf = val

    fcf_margin = None
    if latest_fcf is not None and rev_row is not None and len(rev_row.index) > 0:
        rev0 = safe_num(rev_row.iloc[0])
        if rev0 is not None and rev0 > 0:
            fcf_margin = round((latest_fcf / rev0) * 100.0, 1)

    return avg_roce, latest_roce, fcf_margin, fcf_pos_yrs, fcf_tot_yrs, margin_trend, int_cov

def analyze_stock(item):
    sym = item["ticker"]
    region = item["region"]
    try:
        t = yf.Ticker(sym)
        info = t.info or {}
        if not info.get("shortName"):
            return None

        # Keep USA strictly US-headquartered (blocks foreign ADRs like NVS)
        if region == "USA" and info.get("country") and info.get("country") != "United States":
            return None

        sector = info.get("sector") or "Other"
        is_financial_or_reit = sector in {"Financial Services", "Real Estate"}

        mcap = safe_num(info.get("marketCap"))
        if mcap is not None and mcap < 5_000_000_000:
            return None
        mcap_b = round(mcap / 1e9, 1) if mcap else None

        price = safe_num(info.get("currentPrice") or info.get("regularMarketPrice"))
        currency = info.get("currency") or "USD"

        avg_roce, latest_roce, fcf_margin, fcf_pos_yrs, fcf_tot_yrs, margin_trend, int_cov = compute_multi_year_roce_and_fcf(t)

        # Fallback ROCE / FCF margin from info if statements sparse
        if avg_roce is None and info.get("returnOnEquity") is not None:
            avg_roce = round(safe_num(info.get("returnOnEquity")) * 100.0, 1)

        fcf_info = safe_num(info.get("freeCashflow"))
        rev_info = safe_num(info.get("totalRevenue"))
        if fcf_margin is None and fcf_info is not None and rev_info and rev_info > 0:
            fcf_margin = round((fcf_info / rev_info) * 100.0, 1)

        # FCF Yield (guard against currency mismatch)
        fcf_yield = None
        if fcf_info is not None and mcap and mcap > 0:
            fin_curr = info.get("financialCurrency") or currency
            if fin_curr == currency:
                raw_fy = (fcf_info / mcap) * 100.0
                if -50 <= raw_fy <= 35:
                    fcf_yield = round(raw_fy, 2)

        forward_pe = safe_num(info.get("forwardPE"))
        trailing_pe = safe_num(info.get("trailingPE"))
        ev_to_ebitda = safe_num(info.get("enterpriseToEbitda"))
        ev = safe_num(info.get("enterpriseValue"))
        ebitda = safe_num(info.get("ebitda"))
        ev_ebit = None
        if ev is not None and ebitda is not None and ebitda > 0:
            # Approximate EV/EBIT using ~0.82 * EBITDA when direct EBIT isn't in info
            est_ebit = ebitda * 0.82
            raw_ev_ebit = ev / est_ebit
            if 1 <= raw_ev_ebit <= 120:
                ev_ebit = round(raw_ev_ebit, 1)

        gross_margin = round(safe_num(info.get("grossMargins")) * 100.0, 1) if info.get("grossMargins") is not None else None
        op_margin = round(safe_num(info.get("operatingMargins")) * 100.0, 1) if info.get("operatingMargins") is not None else None

        # Forward EPS growth protection against one-off trailing GAAP charges
        trailing_eps = safe_num(info.get("trailingEps"))
        forward_eps = safe_num(info.get("forwardEps"))
        fwd_eps_growth = None
        if trailing_eps is not None and forward_eps is not None and trailing_eps > 0:
            fwd_eps_growth = round(((forward_eps - trailing_eps) / abs(trailing_eps)) * 100.0, 1)

        raw_eg = round(safe_num(info.get("earningsGrowth")) * 100.0, 1) if info.get("earningsGrowth") is not None else None
        if fwd_eps_growth is not None and (raw_eg is None or raw_eg < -10):
            earn_growth = fwd_eps_growth
        else:
            earn_growth = raw_eg if raw_eg is not None else fwd_eps_growth

        rev_growth = round(safe_num(info.get("revenueGrowth")) * 100.0, 1) if info.get("revenueGrowth") is not None else None

        total_debt = safe_num(info.get("totalDebt"))
        total_cash = safe_num(info.get("totalCash")) or 0.0
        net_debt_ebitda = None
        if total_debt is not None and ebitda is not None and ebitda > 0:
            net_debt_ebitda = round((total_debt - total_cash) / ebitda, 2)

        debt_to_equity = round(safe_num(info.get("debtToEquity")), 1) if info.get("debtToEquity") is not None else None
        div_yield = round(safe_num(info.get("dividendYield")), 2) if info.get("dividendYield") is not None else None

        rec_key = (info.get("recommendationKey") or "none").replace("_", " ").title()
        analyst_count = int(info.get("numberOfAnalystOpinions") or 0)
        target_mean = safe_num(info.get("targetMeanPrice"))
        target_upside = round(((target_mean - price) / price) * 100.0, 1) if (target_mean and price and price > 0) else None

        # Red-flag gates (informational caution badges)
        flags = []
        if is_financial_or_reit:
            flags.append("Sector-Specific Balance Sheet")
        if fcf_tot_yrs >= 3 and fcf_pos_yrs < 3:
            flags.append("Inconsistent FCF")
        if not is_financial_or_reit:
            if (net_debt_ebitda is not None and net_debt_ebitda > 3.5) or (int_cov is not None and int_cov < 3.0):
                flags.append("High Leverage / Low Coverage")
        if (earn_growth is not None and earn_growth < -5) and (rev_growth is not None and rev_growth < 0):
            flags.append("Earnings Deterioration")
        if (forward_pe is not None and forward_pe > 32) or (fcf_yield is not None and fcf_yield < 2.0):
            flags.append("Rich Valuation")
        if (forward_pe is not None and forward_pe < 12.0) and (ev_ebit is not None and ev_ebit > 25.0):
            flags.append("P/E vs EV/EBIT Gap")

        is_defensive_large = (sector in DEFENSIVE_SECTORS) and (mcap_b is not None and mcap_b >= 10.0)

        return {
            "ticker": sym,
            "name": info.get("shortName") or sym,
            "region": region,
            "sector": sector,
            "currency": currency,
            "price": round(price, 2) if price else None,
            "market_cap_b": mcap_b,
            "avg_roce": avg_roce,
            "latest_roce": latest_roce,
            "fcf_margin": fcf_margin,
            "fcf_pos_yrs": fcf_pos_yrs,
            "fcf_tot_yrs": fcf_tot_yrs,
            "fcf_yield": fcf_yield,
            "forward_pe": round(forward_pe, 1) if forward_pe else None,
            "trailing_pe": round(trailing_pe, 1) if trailing_pe else None,
            "ev_ebit": ev_ebit,
            "gross_margin": gross_margin,
            "op_margin": op_margin,
            "margin_trend": margin_trend,
            "earn_growth": earn_growth,
            "rev_growth": rev_growth,
            "net_debt_ebitda": net_debt_ebitda,
            "int_cov": int_cov,
            "debt_to_equity": debt_to_equity,
            "div_yield": div_yield,
            "analyst_rating": rec_key if rec_key != "None" else "—",
            "analyst_count": analyst_count,
            "target_upside": target_upside,
            "is_defensive_large": is_defensive_large,
            "flags": flags,
        }
    except Exception as e:
        print(f"Error analyzing {sym}: {e}")
        return None

def score_band(total):
    if total >= 85:
        return "Exceptional"
    if total >= 70:
        return "Strong"
    if total >= 55:
        return "Good"
    if total >= 40:
        return "Average"
    return "Weak"

def normalize_company_key(name, ticker):
    clean = (name or "").lower()
    clean = re.sub(r"(plc|inc|corp|corporation|co\.?|ltd|limited|ag|se|sa|nv|ab|asa|holding|holdings|group|incorporated|the)", "", clean)
    clean = re.sub(r"(ord\s*\d+[\d/\.]*\s*p?|ord|ser\.?\s*[ab]|class\s*[ab]|ps|i|r|n)", "", clean)
    clean = re.sub(r"[^a-z0-9]+", " ", clean).strip()
    return clean if clean else ticker.lower()

def main():
    candidates = discover_candidates()
    print(f"Discovered {len(candidates)} candidate tickers across UK, USA, Europe, Canada...")

    raw_results = []
    for item in candidates:
        row = analyze_stock(item)
        if row:
            raw_results.append(row)

    # Deduplicate share classes & cross-listed companies BEFORE computing sector medians and scores
    deduped = {}
    for r in raw_results:
        key = normalize_company_key(r["name"], r["ticker"])
        if key not in deduped:
            deduped[key] = r
        else:
            existing = deduped[key]
            # Prefer flagship ROG.SW over RO.SW and GOOGL over GOOG, otherwise higher market cap
            if r["ticker"] in ("ROG.SW", "GOOGL") and existing["ticker"] not in ("ROG.SW", "GOOGL"):
                deduped[key] = r
            elif existing["ticker"] not in ("ROG.SW", "GOOGL") and (r["market_cap_b"] or 0) > (existing["market_cap_b"] or 0):
                deduped[key] = r

    results = list(deduped.values())

    # Compute sector medians for Forward P/E and Gross Margin
    sector_pes = {}
    sector_gms = {}
    for r in results:
        sec = r["sector"]
        if r["forward_pe"] and 3 <= r["forward_pe"] <= 80:
            sector_pes.setdefault(sec, []).append(r["forward_pe"])
        if r["gross_margin"] is not None and 0 < r["gross_margin"] <= 100:
            sector_gms.setdefault(sec, []).append(r["gross_margin"])

    sector_medians = {}
    for sec, vals in sector_pes.items():
        s = sorted(vals)
        sector_medians[sec] = round(s[len(s) // 2], 1)

    gm_medians = {}
    for sec, vals in sector_gms.items():
        s = sorted(vals)
        gm_medians[sec] = round(s[len(s) // 2], 1)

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

        # --- PART 1: QUALITY SCORE (0-70 pts, granular) ---
        roce_val = r["avg_roce"] if r["avg_roce"] is not None else r["latest_roce"]
        roce_low, roce_high = (5, 14) if r["sector"] == "Utilities" else (6, 22)
        q_roce = scale_pts(roce_val, roce_low, roce_high, 20)

        q_fcf = scale_pts(r["fcf_margin"], 2, 16, 15)
        if r["fcf_tot_yrs"] > 0:
            q_fcf += round((r["fcf_pos_yrs"] / r["fcf_tot_yrs"]) * 5)

        q_gm = 0
        if r["gross_margin"] is not None and sec_gm and sec_gm > 0:
            gm_ratio = r["gross_margin"] / sec_gm
            q_gm = scale_pts(gm_ratio, 0.70, 1.25, 8)
            if r["margin_trend"] == "Improving":
                q_gm += 2
            elif r["margin_trend"] == "Stable":
                q_gm += 1

        q_growth = scale_pts(r["earn_growth"], 0, 10, 5) + scale_pts(r["rev_growth"], 0, 8, 5)

        q_bs = 0
        if r["net_debt_ebitda"] is not None:
            q_bs += scale_pts(r["net_debt_ebitda"], 4.0, 1.2, 5, invert=True)
        elif r["debt_to_equity"] is not None:
            q_bs += scale_pts(r["debt_to_equity"], 160, 40, 5, invert=True)

        if r["int_cov"] is not None:
            q_bs += scale_pts(r["int_cov"], 2.0, 12.0, 5)
        elif r["debt_to_equity"] is not None and r["debt_to_equity"] < 80:
            q_bs += 3

        q_score = min(70, q_roce + q_fcf + q_gm + q_growth + q_bs)

        # --- PART 2: VALUATION SCORE (0-30 pts, pure objective) ---
        v_pe = 0
        if r["forward_pe"] and sec_pe and sec_pe > 0:
            pe_ratio_to_sec = r["forward_pe"] / sec_pe
            v_pe = scale_pts(pe_ratio_to_sec, 1.30, 0.70, 10, invert=True)

        v_ev = scale_pts(r["ev_ebit"], 22, 9, 7, invert=True)
        if r["forward_pe"] and r["trailing_pe"] and r["forward_pe"] < r["trailing_pe"]:
            v_ev += 3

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
        "count": len(results),
        "sector_median_pe": sector_medians,
        "stocks": results,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"Saved {len(results)} deduplicated scored stocks to {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
