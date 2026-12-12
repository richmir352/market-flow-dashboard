import json
import math
import re
from datetime import datetime, timezone
from statistics import median
import yfinance as yf
from yfinance import EquityQuery

REGIONS = [
    ("UK", "gb"),
    ("USA", "us"),
    ("Europe", "europe"),
    ("Canada", "ca"),
]

EUROPE_COUNTRIES = {
    "Switzerland", "France", "Germany", "Netherlands", "Sweden",
    "Denmark", "Ireland", "Spain", "Italy", "Belgium", "Norway",
    "Finland", "Austria", "Luxembourg", "Portugal"
}

EUROPE_EXCHANGE_SUFFIXES = (
    ".SW", ".PA", ".DE", ".AS", ".ST", ".CO", ".IR", ".MC",
    ".MI", ".BR", ".OL", ".HE", ".VI"
)

CORE_DEFENSIVE_SECTORS = {
    "Consumer Defensive",
    "Healthcare",
    "Utilities",
}

FINANCIAL_SECTORS = {
    "Financial Services",
    "Real Estate",
}

CURATED_FALLBACKS = [
    # USA
    ("AAPL", "USA"), ("MSFT", "USA"), ("GOOGL", "USA"), ("AMZN", "USA"),
    ("NVDA", "USA"), ("META", "USA"), ("TSLA", "USA"), ("JNJ", "USA"),
    ("PG", "USA"), ("KO", "USA"), ("PEP", "USA"), ("CL", "USA"),
    ("ABT", "USA"), ("AMGN", "USA"), ("UNH", "USA"), ("TMO", "USA"),
    ("HALO", "USA"), ("V", "USA"), ("MA", "USA"), ("VZ", "USA"),
    ("APP", "USA"), ("SNDK", "USA"), ("SPCX", "USA"), ("ANT", "USA"),
    # UK
    ("AZN.L", "UK"), ("ULVR.L", "UK"), ("BATS.L", "UK"), ("GSK.L", "UK"),
    ("DGE.L", "UK"), ("NG.L", "UK"), ("REL.L", "UK"), ("VOD.L", "UK"),
    ("HLN.L", "UK"), ("RKT.L", "UK"), ("TSCO.L", "UK"), ("SSE.L", "UK"),
    # Europe
    ("NESN.SW", "Europe"), ("ROG.SW", "Europe"), ("NOVN.SW", "Europe"),
    ("NOVO-B.CO", "Europe"), ("OR.PA", "Europe"), ("MC.PA", "Europe"),
    ("ASML.AS", "Europe"), ("SAP.DE", "Europe"), ("SIE.DE", "Europe"),
    ("SAN.PA", "Europe"), ("IBE.MC", "Europe"), ("DTE.DE", "Europe"),
    # Canada
    ("RY.TO", "Canada"), ("TD.TO", "Canada"), ("CNR.TO", "Canada"),
    ("CSU.TO", "Canada"), ("DOL.TO", "Canada"), ("FTS.TO", "Canada"),
    ("BCE.TO", "Canada"), ("ATD.TO", "Canada"),
]

def clamp(val, lo=0.0, hi=100.0):
    return max(lo, min(hi, val))

def linear_score(val, low, high, max_pts):
    if val is None or math.isnan(val):
        return 0.0
    if high == low:
        return max_pts if val >= high else 0.0
    ratio = (val - low) / (high - low)
    return clamp(ratio, 0.0, 1.0) * max_pts

def inverse_linear_score(val, good_low, bad_high, max_pts):
    if val is None or math.isnan(val):
        return 0.0
    if bad_high == good_low:
        return max_pts if val <= good_low else 0.0
    ratio = (bad_high - val) / (bad_high - good_low)
    return clamp(ratio, 0.0, 1.0) * max_pts

def safe_float(val):
    try:
        if val is None:
            return None
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return None

def get_row(df, candidates):
    if df is None or df.empty:
        return None
    idx_map = {str(idx).strip().lower(): idx for idx in df.index}
    for name in candidates:
        key = name.strip().lower()
        if key in idx_map:
            return df.loc[idx_map[key]]
    return None

def is_valid_regional_ticker(symbol, region_label):
    sym = symbol.upper().strip()
    if region_label == "UK":
        if re.match(r"^0[A-Z0-9]{3}\\.L$", sym):
            return False
        return sym.endswith(".L")
    if region_label == "USA":
        if "." in sym:
            return False
        if len(sym) == 5 and sym[-1] in ("F", "Y"):
            return False
        return True
    if region_label == "Canada":
        if sym.endswith(".NE"):
            return False
        return sym.endswith(".TO")
    if region_label == "Europe":
        return sym.endswith(EUROPE_EXCHANGE_SUFFIXES)
    return True

def matches_home_country(country, symbol, region_label):
    if not country:
        return False
    c = country.strip()
    sym = symbol.upper().strip()
    if region_label == "UK":
        return c == "United Kingdom" and sym.endswith(".L")
    if region_label == "USA":
        return c == "United States" and "." not in sym
    if region_label == "Canada":
        return c == "Canada" and sym.endswith(".TO")
    if region_label == "Europe":
        if c not in EUROPE_COUNTRIES:
            return False
        if sym.endswith(".DE") and c != "Germany":
            return False
        if sym.endswith(".SW") and c != "Switzerland":
            return False
        if sym.endswith(".PA") and c != "France":
            return False
        if sym.endswith(".AS") and c != "Netherlands":
            return False
        if sym.endswith(".ST") and c != "Sweden":
            return False
        return True
    return False

def discover_candidates():
    seen = {}

    for sym, reg in CURATED_FALLBACKS:
        seen[sym] = {
            "symbol": sym,
            "region": reg,
            "shortName": sym,
            "sector": "Other",
            "marketCap": None,
        }

    def run_screen(region_code, region_label, sort_field, size=35):
        if region_code == "europe":
            q = EquityQuery("and", [
                EquityQuery("is-in", ["region", "ch", "fr", "de", "nl", "se", "dk", "es", "it"]),
                EquityQuery("gt", ["intradaymarketcap", 8000000000]),
            ])
        else:
            q = EquityQuery("and", [
                EquityQuery("eq", ["region", region_code]),
                EquityQuery("gt", ["intradaymarketcap", 8000000000]),
            ])
        try:
            res = yf.screen(q, sortField=sort_field, sortAsc=False, size=size)
            quotes = res.get("quotes", []) if isinstance(res, dict) else []
            for item in quotes:
                sym = item.get("symbol")
                if not sym or not is_valid_regional_ticker(sym, region_label):
                    continue
                if sym not in seen:
                    seen[sym] = {
                        "symbol": sym,
                        "region": region_label,
                        "shortName": item.get("shortName") or item.get("longName") or sym,
                        "sector": item.get("sector") or "Other",
                        "marketCap": safe_float(item.get("marketCap")),
                    }
        except Exception as exc:
            print(f"[WARN] Screen failed for {region_label} ({sort_field}): {exc}")

    for region_label, region_code in REGIONS:
        run_screen(region_code, region_label, "intradaymarketcap", size=35)
        run_screen(region_code, region_label, "returnonequity.lasttwelvemonths", size=30)

    return list(seen.values())

def analyze_stock(item):
    sym = item["symbol"]
    region = item["region"]
    try:
        t = yf.Ticker(sym)
        info = t.info or {}
    except Exception as exc:
        print(f"[WARN] Failed info for {sym}: {exc}")
        return None

    country = info.get("country")
    if not matches_home_country(country, sym, region):
        return None

    name = info.get("longName") or info.get("shortName") or item["shortName"]
    sector = info.get("sector") or item["sector"] or "Other"
    industry = info.get("industry") or ""
    mcap = safe_float(info.get("marketCap")) or item["marketCap"]
    if not mcap or mcap < 5e9:
        return None

    try:
        inc = t.income_stmt
        bal = t.balance_sheet
        cf = t.cashflow
    except Exception:
        inc, bal, cf = None, None, None

    # 1. 4-Yr Avg ROCE
    ebit_row = get_row(inc, ["EBIT", "Operating Income", "Total Operating Income As Reported"])
    assets_row = get_row(bal, ["Total Assets"])
    curr_liab_row = get_row(bal, ["Current Liabilities", "Total Current Liabilities"])

    roce_vals = []
    if ebit_row is not None and assets_row is not None and curr_liab_row is not None:
        cols = [c for c in inc.columns if c in bal.columns][:4]
        for col in cols:
            ebit = safe_float(ebit_row.get(col))
            ta = safe_float(assets_row.get(col))
            cl = safe_float(curr_liab_row.get(col))
            if ebit is not None and ta is not None and cl is not None and (ta - cl) > 0:
                roce_vals.append((ebit / (ta - cl)) * 100.0)

    avg_roce = round(sum(roce_vals) / len(roce_vals), 1) if roce_vals else None
    latest_roce = round(roce_vals[0], 1) if roce_vals else None

    # 2. FCF Margin & Cash-Positive Years
    rev_row = get_row(inc, ["Total Revenue", "Operating Revenue"])
    fcf_row = get_row(cf, ["Free Cash Flow"])
    ocf_row = get_row(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
    capex_row = get_row(cf, ["Capital Expenditure", "Capital Expenditures"])

    fcf_margins = []
    pos_fcf_years = 0
    total_fcf_years = 0
    latest_fcf = None

    if cf is not None and not cf.empty:
        cf_cols = list(cf.columns)[:4]
        for idx, col in enumerate(cf_cols):
            fcf_val = safe_float(fcf_row.get(col)) if fcf_row is not None else None
            if fcf_val is None and ocf_row is not None and capex_row is not None:
                ocf = safe_float(ocf_row.get(col))
                capex = safe_float(capex_row.get(col))
                if ocf is not None and capex is not None:
                    fcf_val = ocf - abs(capex)
            if fcf_val is not None:
                if idx == 0:
                    latest_fcf = fcf_val
                total_fcf_years += 1
                if fcf_val > 0:
                    pos_fcf_years += 1
                if rev_row is not None and col in rev_row.index:
                    rev = safe_float(rev_row.get(col))
                    if rev and rev > 0:
                        fcf_margins.append((fcf_val / rev) * 100.0)

    if latest_fcf is None:
        latest_fcf = safe_float(info.get("freeCashflow"))

    avg_fcf_margin = round(sum(fcf_margins) / len(fcf_margins), 1) if fcf_margins else None
    if avg_fcf_margin is None and latest_fcf is not None:
        tot_rev = safe_float(info.get("totalRevenue"))
        if tot_rev and tot_rev > 0:
            avg_fcf_margin = round((latest_fcf / tot_rev) * 100.0, 1)

    # 3. Gross Margin & Trend
    gm_pct = None
    gm_trend = "Stable"
    gp_row = get_row(inc, ["Gross Profit"])
    if gp_row is not None and rev_row is not None:
        gm_hist = []
        for col in list(inc.columns)[:3]:
            gp = safe_float(gp_row.get(col))
            rev = safe_float(rev_row.get(col))
            if gp is not None and rev and rev > 0:
                gm_hist.append((gp / rev) * 100.0)
        if gm_hist:
            gm_pct = round(gm_hist[0], 1)
            if len(gm_hist) >= 2:
                diff = gm_hist[0] - gm_hist[-1]
                if diff >= 1.5:
                    gm_trend = "Improving"
                elif diff <= -1.5:
                    gm_trend = "Falling"

    if gm_pct is None:
        info_gm = safe_float(info.get("grossMargins"))
        if info_gm is not None:
            gm_pct = round(info_gm * 100.0, 1)

    # 4. Growth (with Forward EPS protection against one-off GAAP charges)
    rev_growth = safe_float(info.get("revenueGrowth"))
    rev_growth_pct = round(rev_growth * 100.0, 1) if rev_growth is not None else None

    raw_eps_growth = safe_float(info.get("earningsGrowth"))
    trailing_eps = safe_float(info.get("trailingEps"))
    forward_eps = safe_float(info.get("forwardEps"))
    fwd_eps_growth = None
    if trailing_eps is not None and forward_eps is not None and abs(trailing_eps) > 0.05:
        fwd_eps_growth = (forward_eps - trailing_eps) / abs(trailing_eps)

    chosen_eps_growth = raw_eps_growth
    if (raw_eps_growth is None or raw_eps_growth < -0.15) and fwd_eps_growth is not None and fwd_eps_growth > -0.15:
        chosen_eps_growth = fwd_eps_growth
    elif raw_eps_growth is not None and fwd_eps_growth is not None:
        chosen_eps_growth = max(raw_eps_growth, fwd_eps_growth) if raw_eps_growth < 0 else raw_eps_growth

    eps_growth_pct = round(chosen_eps_growth * 100.0, 1) if chosen_eps_growth is not None else None

    # 5. Balance Sheet (Net Debt / EBITDA & Interest Coverage)
    nd_ebitda = None
    total_debt = safe_float(info.get("totalDebt"))
    total_cash = safe_float(info.get("totalCash"))
    ebitda = safe_float(info.get("ebitda"))
    if total_debt is not None and total_cash is not None and ebitda and ebitda > 0:
        nd_ebitda = round((total_debt - total_cash) / ebitda, 2)

    int_cov = None
    int_row = get_row(inc, ["Interest Expense", "Interest Expense Non Operating"])
    if ebit_row is not None and int_row is not None:
        c0 = inc.columns[0]
        ebit0 = safe_float(ebit_row.get(c0))
        int0 = safe_float(int_row.get(c0))
        if ebit0 is not None and int0 is not None and abs(int0) > 0:
            int_cov = round(ebit0 / abs(int0), 1)

    # 6. Valuation & Consensus
    fwd_pe = safe_float(info.get("forwardPE"))
    trail_pe = safe_float(info.get("trailingPE"))
    if fwd_pe is not None and (fwd_pe <= 0 or fwd_pe > 250):
        fwd_pe = None
    if trail_pe is not None and (trail_pe <= 0 or trail_pe > 250):
        trail_pe = None

    ev_ebit = None
    ev = safe_float(info.get("enterpriseValue"))
    if ev and ebit_row is not None:
        ebit0 = safe_float(ebit_row.get(inc.columns[0]))
        if ebit0 and ebit0 > 0:
            ratio = ev / ebit0
            if 0 < ratio <= 250:
                ev_ebit = round(ratio, 1)

    fcf_yield = None
    if latest_fcf is not None and mcap > 0:
        fcf_yield = round((latest_fcf / mcap) * 100.0, 2)

    div_yield = round(info["dividendYield"], 2) if info.get("dividendYield") is not None else None

    rec_key = (info.get("recommendationKey") or "").replace("_", " ").title()
    if rec_key in ("None", ""):
        rec_key = "N/A"
    target_mean = safe_float(info.get("targetMeanPrice"))
    curr_price = safe_float(info.get("currentPrice")) or safe_float(info.get("regularMarketPrice"))
    upside_pct = None
    if target_mean and curr_price and curr_price > 0:
        upside_pct = round(((target_mean - curr_price) / curr_price) * 100.0, 1)
    analyst_count = info.get("numberOfAnalystOpinions")

    # Split Defensive Large-Cap vs Digital & Media Giant
    is_telecom = sector == "Communication Services" and "telecom" in industry.lower()
    is_digital_giant = sector == "Communication Services" and not is_telecom
    profitable_check = avg_roce is None or avg_roce > 0
    is_defensive = (sector in CORE_DEFENSIVE_SECTORS or is_telecom) and profitable_check

    return {
        "ticker": sym,
        "name": name,
        "region": region,
        "country": country,
        "sector": sector,
        "industry": industry,
        "is_defensive": is_defensive,
        "is_digital_giant": is_digital_giant,
        "is_financial": sector in FINANCIAL_SECTORS,
        "market_cap_b": round(mcap / 1e9, 1),
        "avg_roce": avg_roce,
        "latest_roce": latest_roce,
        "avg_fcf_margin": avg_fcf_margin,
        "pos_fcf_years": pos_fcf_years,
        "total_fcf_years": total_fcf_years,
        "gm_pct": gm_pct,
        "gm_trend": gm_trend,
        "eps_growth_pct": eps_growth_pct,
        "rev_growth_pct": rev_growth_pct,
        "nd_ebitda": nd_ebitda,
        "int_cov": int_cov,
        "fwd_pe": round(fwd_pe, 1) if fwd_pe is not None else None,
        "trail_pe": round(trail_pe, 1) if trail_pe is not None else None,
        "ev_ebit": ev_ebit,
        "fcf_yield": fcf_yield,
        "div_yield": div_yield,
        "analyst_rating": rec_key,
        "upside_pct": upside_pct,
        "analyst_count": analyst_count,
    }

def normalize_company_key(name):
    clean = name.lower()
    clean = re.sub(r"\\b(plc|inc|corp|corporation|co\\.?|ltd|limited|ag|se|sa|nv|ab|asa|holding|holdings|group|ord|shs|chf[\\d\\.]+)\\b", "", clean)
    clean = re.sub(r"\\b(ser\\.?\\s*[ab]|class\\s*[ab]|ps|i|r|n)\\s*$", "", clean)
    clean = re.sub(r"[^a-z0-9]+", " ", clean).strip()
    parts = clean.split()
    if len(parts) >= 2:
        return f"{parts[0]} {parts[1]}"
    return clean

def score_universe(raw_stocks):
    deduped = {}
    for r in raw_stocks:
        key = normalize_company_key(r["name"]) or r["ticker"].lower()
        if key not in deduped or (r["market_cap_b"] or 0) > (deduped[key]["market_cap_b"] or 0):
            deduped[key] = r
    stocks = list(deduped.values())

    sector_pe_map = {}
    sector_gm_map = {}
    for s in stocks:
        sec = s["sector"]
        if s["fwd_pe"] is not None:
            sector_pe_map.setdefault(sec, []).append(s["fwd_pe"])
        if s["gm_pct"] is not None:
            sector_gm_map.setdefault(sec, []).append(s["gm_pct"])

    all_pes = [s["fwd_pe"] for s in stocks if s["fwd_pe"] is not None]
    global_pe_med = round(median(all_pes), 1) if all_pes else 18.0
    sec_pe_med = {sec: round(median(vals), 1) for sec, vals in sector_pe_map.items() if vals}
    sec_gm_med = {sec: round(median(vals), 1) for sec, vals in sector_gm_map.items() if vals}

    scored = []
    for s in stocks:
        sec = s["sector"]
        pe_med = sec_pe_med.get(sec, global_pe_med)
        gm_med = sec_gm_med.get(sec, 45.0)
        s["sector_median_pe"] = pe_med
        s["sector_median_gm"] = gm_med

        # Quality Pillars (70 pts)
        q_roce = linear_score(s["avg_roce"], 6.0, 22.0, 20.0) if not s["is_financial"] else 10.0

        fcf_m_pts = linear_score(s["avg_fcf_margin"], 4.0, 20.0, 15.0) if not s["is_financial"] else 8.0
        ty = s["total_fcf_years"]
        py = s["pos_fcf_years"]
        if ty >= 3:
            fcf_c_pts = (py / ty) * 5.0
        elif ty == 2:
            fcf_c_pts = 4.0 if py == 2 else (2.0 if py == 1 else 0.0)
        elif ty == 1:
            fcf_c_pts = 3.5 if py == 1 else 0.0
        else:
            fcf_c_pts = 2.5
        q_fcf = fcf_m_pts + fcf_c_pts

        if s["gm_pct"] is not None and not s["is_financial"]:
            gm_rel = linear_score(s["gm_pct"] - gm_med, -15.0, 15.0, 8.0)
        else:
            gm_rel = 4.0
        gm_tr_pts = 2.0 if s["gm_trend"] == "Improving" else (1.0 if s["gm_trend"] == "Stable" else 0.0)
        q_gm = gm_rel + gm_tr_pts

        eps_pts = linear_score(s["eps_growth_pct"], 0.0, 10.0, 5.0)
        rev_pts = linear_score(s["rev_growth_pct"], 0.0, 8.0, 5.0)
        q_growth = eps_pts + rev_pts

        if s["is_financial"]:
            q_bs = 5.0
        else:
            nd_pts = inverse_linear_score(s["nd_ebitda"], 1.2, 4.0, 5.0) if s["nd_ebitda"] is not None else 2.5
            ic_pts = linear_score(s["int_cov"], 2.0, 12.0, 5.0) if s["int_cov"] is not None else 2.5
            q_bs = nd_pts + ic_pts

        quality_score = round(clamp(q_roce + q_fcf + q_gm + q_growth + q_bs, 0.0, 70.0))

        # Valuation Pillars (30 pts)
        if s["fwd_pe"] is not None and pe_med > 0:
            v_pe = inverse_linear_score(s["fwd_pe"] / pe_med, 0.70, 1.35, 10.0)
        else:
            v_pe = 4.0

        if s["ev_ebit"] is not None and not s["is_financial"]:
            ev_pts = inverse_linear_score(s["ev_ebit"], 9.0, 26.0, 7.0)
        else:
            ev_pts = 3.5
        comp_pts = 3.0 if (s["fwd_pe"] is not None and s["trail_pe"] is not None and s["fwd_pe"] < s["trail_pe"]) else 1.0
        v_ev = ev_pts + comp_pts

        v_fy = linear_score(s["fcf_yield"], 1.8, 6.0, 10.0) if not s["is_financial"] else 5.0

        valuation_score = round(clamp(v_pe + v_ev + v_fy, 0.0, 30.0))
        total_score = quality_score + valuation_score

        if total_score >= 85:
            band = "Exceptional"
        elif total_score >= 70:
            band = "Strong"
        elif total_score >= 55:
            band = "Good"
        elif total_score >= 40:
            band = "Average"
        else:
            band = "Weak"

        # Red Flags & Listing History
        flags = []
        if not s["is_financial"]:
            if ty >= 3 and py <= 2:
                flags.append("Inconsistent FCF")
            elif 0 < ty < 3:
                flags.append("Short Listing History")
        if not s["is_financial"] and ((s["nd_ebitda"] is not None and s["nd_ebitda"] > 3.5) or (s["int_cov"] is not None and s["int_cov"] < 3.0)):
            flags.append("High Leverage / Low Coverage")
        if (s["eps_growth_pct"] is not None and s["eps_growth_pct"] < -10.0) and (s["rev_growth_pct"] is not None and s["rev_growth_pct"] < 0.0):
            flags.append("Earnings Deterioration")
        if s["fwd_pe"] is not None and pe_med > 0 and (s["fwd_pe"] / pe_med) > 1.35:
            flags.append("Expensive")
        if s["fwd_pe"] is not None and s["ev_ebit"] is not None and s["fwd_pe"] < 12.0 and s["ev_ebit"] > 25.0:
            flags.append("P/E vs EV/EBIT Gap")
        if s["is_financial"]:
            flags.append("Sector-Specific Balance Sheet")

        s["quality_score"] = quality_score
        s["valuation_score"] = valuation_score
        s["total_score"] = total_score
        s["band"] = band
        s["flags"] = flags
        s["pillars"] = {
            "q_roce": round(q_roce, 1),
            "q_fcf": round(q_fcf, 1),
            "q_gm": round(q_gm, 1),
            "q_growth": round(q_growth, 1),
            "q_bs": round(q_bs, 1),
            "v_pe": round(v_pe, 1),
            "v_ev": round(v_ev, 1),
            "v_fy": round(v_fy, 1),
        }
        scored.append(s)

    scored.sort(key=lambda x: (x["total_score"], x["quality_score"]), reverse=True)
    return scored

def main():
    print("Discovering large-cap candidates across UK, USA, Europe, Canada...")
    candidates = discover_candidates()
    print(f"Discovered {len(candidates)} candidate tickers. Fetching fundamentals...")

    raw_results = []
    for item in candidates:
        res = analyze_stock(item)
        if res:
            raw_results.append(res)

    scored = score_universe(raw_results)
    if not scored:
        print("[WARN] No valid stocks scored; skipping overwrite of screener_data.json.")
        return

    payload = {
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "count": len(scored),
        "stocks": scored,
    }
    with open("screener_data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"Saved {len(scored)} scored companies to screener_data.json.")

if __name__ == "__main__":
    main()
