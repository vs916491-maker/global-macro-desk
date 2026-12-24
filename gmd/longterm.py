"""Long-term ideas on the US Equity tab (his request, 24 Dec 2026): large and mega caps only.

Balanced score (his choice): business quality and growth first, then valuation and long-term price
trend. Each part is a percentile rank among the eligible companies, so 100 = best of the group.
Company figures come from TradingView's screener (unofficial, free; already used for India 10Y).
The ranking is rule-based; the weekly AI note (gmd/ai.py) is text only and never changes it."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from . import config as C
from . import sources

# metric -> TradingView column names to try, first accepted one wins
FIELDS = {
    "mcap": ["market_cap_basic"],
    "close": ["close"],
    "roe": ["return_on_equity"],
    "roic": ["return_on_invested_capital", "return_on_invested_capital_fq"],
    "roa": ["return_on_assets"],
    "op_margin": ["operating_margin", "operating_margin_ttm"],
    "net_margin": ["net_margin", "net_margin_ttm"],
    "fcf_margin": ["free_cash_flow_margin_ttm"],
    "debt_eq": ["debt_to_equity", "debt_to_equity_fq"],
    "rev_g": ["total_revenue_yoy_growth_ttm"],
    "rev_g_fy": ["total_revenue_yoy_growth_fy"],
    "eps_g": ["earnings_per_share_diluted_yoy_growth_ttm"],
    "eps": ["earnings_per_share_diluted_ttm", "earnings_per_share_basic_ttm"],
    "pe": ["price_earnings_ttm"],
    "ev_ebitda": ["enterprise_value_ebitda_ttm"],
    "p_fcf": ["price_free_cash_flow_ttm"],
    "peg": ["price_earnings_growth_ttm"],
    "pb": ["price_book_fq", "price_book_ratio"],
    "perf_y": ["Perf.Y"],
    "perf_5y": ["Perf.5Y"],
    "hi52": ["price_52_week_high"],
    "sma200": ["SMA200"],
}

# part -> [(metric, higher is better)]. Banks and insurers: cash-flow, debt and EV measures mean little.
PARTS = {
    "quality": [("roe", True), ("roic", True), ("op_margin", True), ("fcf_margin", True), ("debt_eq", False)],
    "growth": [("rev_g", True), ("eps_g", True), ("rev_g_fy", True)],
    "value": [("pe", False), ("ev_ebitda", False), ("p_fcf", False), ("peg", False)],
    "trend": [("above200", True), ("perf_y", True), ("perf_5y", True), ("from_high", True)],
}
FIN_PARTS = {"quality": [("roe", True), ("roa", True), ("net_margin", True)], "value": [("pe", False), ("pb", False), ("peg", False)]}


def _scan(body: dict) -> dict:
    import requests
    r = requests.post("https://scanner.tradingview.com/america/scan", json=body, timeout=40,
                      headers={"User-Agent": sources.UA, "Origin": "https://www.tradingview.com",
                               "Referer": "https://www.tradingview.com/", "Content-Type": "application/json"})
    if r.status_code != 200:
        raise ConnectionError(f"HTTP {r.status_code} {r.text[:120]}")
    return r.json()


def fetch(min_mcap: float) -> list[dict]:
    """One row per US stock at or above min_mcap, keys = our metric names. Unknown columns are skipped."""
    def body(cols):
        return {"columns": cols, "filter": [{"left": "market_cap_basic", "operation": "egreater", "right": min_mcap}],
                "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"}, "range": [0, 800], "markets": ["america"]}

    pick = {k: v[0] for k, v in FIELDS.items()}
    try:
        data = _scan(body(["name", "description", *pick.values()]))
    except Exception as first:  # noqa: BLE001
        # probably a renamed column: find which names are accepted, one at a time
        pick = {}
        for key, names in FIELDS.items():
            for n in names:
                try:
                    _scan({**body([n]), "range": [0, 1]})
                    pick[key] = n
                    break
                except Exception:  # noqa: BLE001
                    continue
        if "mcap" not in pick:
            raise ConnectionError(f"TradingView screener: {first}") from first
        missing = [k for k in FIELDS if k not in pick]
        if missing:
            sources.problem(f"Long-term ideas: TradingView has no column for {', '.join(missing)}")
        data = _scan(body(["name", "description", *pick.values()]))
    cols = ["name", "description", *pick.keys()]
    return [dict(zip(cols, row.get("d", []))) for row in data.get("data", [])]


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else None


def rank(rows: list[dict], universe: list[dict]) -> list[dict]:
    """Score every eligible company (in the S&P 500 / Nasdaq 100, profitable), best first."""
    meta = {u["symbol"].replace("-", "."): u for u in universe}
    keep, seen = [], set()
    for r in rows:                                   # rows come largest first
        sym = str(r.get("name") or "")
        m = meta.get(sym)
        if not m:
            continue
        x = {k: _num(r.get(k)) for k in FIELDS}
        company = str(r.get("description") or m.get("name") or sym)
        same = company.split(" Class ")[0].strip().lower()   # GOOG / GOOGL: keep one share class
        if same in seen or (x["mcap"] or 0) < C.LT_MIN_MCAP:
            continue
        if (x["eps"] is not None and x["eps"] <= 0) or (x["eps"] is None and x["pe"] is None):
            continue                                  # loss-making or no earnings figure
        seen.add(same)
        hi, sma, last = x["hi52"], x["sma200"], x["close"]
        x["from_high"] = (last / hi - 1) * 100 if last and hi else None
        x["above200"] = (last / sma - 1) * 100 if last and sma else None
        for k in ("pe", "ev_ebitda", "p_fcf", "peg", "pb", "debt_eq"):
            if x[k] is not None and x[k] < 0:
                x[k] = None                           # negative multiples are not "cheap"
        x.update({"symbol": m["symbol"], "name": m.get("name") or company, "sector": m.get("sector") or ""})
        keep.append(x)
    if not keep:
        return []
    df = pd.DataFrame(keep)
    fin = df["sector"].eq("Financials")

    def pct_rank(col, high, mask):
        s = pd.to_numeric(df.loc[mask, col], errors="coerce")
        return s.rank(pct=True, ascending=high) * 100

    scores = {p: pd.Series(float("nan"), index=df.index) for p in PARTS}
    for part, metrics in PARTS.items():
        groups = [(~fin, metrics), (fin, FIN_PARTS.get(part, metrics))] if part in FIN_PARTS else [(df.index == df.index, metrics)]
        for mask, mm in groups:
            if not mask.any():
                continue
            cols = pd.concat([pct_rank(c, high, mask) for c, high in mm], axis=1)
            need = 2 if len(mm) >= 3 else 1
            scores[part].loc[cols.index] = cols.mean(axis=1).where(cols.count(axis=1) >= need)
    out = []
    for i, x in enumerate(keep):
        parts = {p: (None if pd.isna(scores[p].iloc[i]) else round(float(scores[p].iloc[i]))) for p in PARTS}
        if parts["quality"] is None or parts["growth"] is None or sum(v is not None for v in parts.values()) < 3:
            continue
        w = sum(C.LT_W[p] for p, v in parts.items() if v is not None)
        score = round(sum(C.LT_W[p] * v for p, v in parts.items() if v is not None) / w)
        out.append({**{k: x[k] for k in ("symbol", "name", "sector")}, "score": score, "parts": parts,
                    "mcap": x["mcap"], "price": x["close"], "why": reasons(x), "warns": warnings(x),
                    **{k: (None if x.get(k) is None else round(x[k], 2)) for k in
                       ("pe", "peg", "roe", "op_margin", "rev_g", "eps_g", "perf_y", "perf_5y", "from_high")}})
    out.sort(key=lambda r: (-r["score"], -(r["mcap"] or 0)))
    return out


def reasons(x: dict) -> list[str]:
    r = []
    if (x.get("rev_g") or 0) >= 10:
        r.append(f"revenue up {x['rev_g']:.0f}% in a year")
    if (x.get("eps_g") or 0) >= 15:
        r.append(f"earnings per share up {x['eps_g']:.0f}%")
    if x.get("sector") != "Financials" and (x.get("op_margin") or 0) >= 25:
        r.append(f"operating margin {x['op_margin']:.0f}%")
    if (x.get("roe") or 0) >= 20:
        r.append(f"return on equity {x['roe']:.0f}%")
    if x.get("pe") is not None and x["pe"] <= 22:
        r.append(f"P/E {x['pe']:.0f}")
    return r[:3]


def warnings(x: dict) -> list[str]:
    w = []
    if x.get("pe") is not None and x["pe"] >= C.LT_PE_HIGH:
        w.append(f"expensive: P/E {x['pe']:.0f}")
    if (x.get("eps_g") or 0) >= C.LT_EPS_JUMP:
        w.append(f"earnings up {x['eps_g']:.0f}% in a year: may not last")
    if x.get("above200") is not None and x["above200"] < 0:
        w.append("below its 200-day average")
    if x.get("from_high") is not None and x["from_high"] <= -25:
        w.append(f"{-x['from_high']:.0f}% below its 1-year high")
    if x.get("sector") != "Financials" and (x.get("debt_eq") or 0) >= 2:
        w.append("high debt")
    if x.get("rev_g") is not None and x["rev_g"] < 0:
        w.append("revenue falling")
    return w


def pick_top(ranked: list[dict]) -> list[dict]:
    top, per = [], {}
    for r in ranked:
        if per.get(r["sector"], 0) >= C.LT_MAX_PER_SECTOR:
            continue
        per[r["sector"]] = per.get(r["sector"], 0) + 1
        top.append(r)
        if len(top) >= C.LT_TOP_N:
            break
    return top


def analyse(universe: list[dict], previous: dict | None) -> dict | None:
    """The `longterm` block of gm_us. On failure the previous block is kept (marked stale)."""
    try:
        ranked = rank(fetch(C.LT_MIN_MCAP), universe)
        if len(ranked) < C.LT_TOP_N:
            raise ValueError(f"only {len(ranked)} companies had enough data")
    except Exception as e:  # noqa: BLE001
        sources.problem(f"Long-term ideas: {str(e)[:160]}")
        return {**previous, "stale": True} if previous else None
    by = {r["symbol"]: r for r in ranked}
    themes = [{"name": name, "stocks": sorted((by[s] for s in syms if s in by), key=lambda r: -r["score"])[:C.LT_THEME_N]}
              for name, syms in C.LT_THEMES.items()]
    return {"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "count": len(ranked),
            "top": pick_top(ranked), "themes": [t for t in themes if t["stocks"]]}
