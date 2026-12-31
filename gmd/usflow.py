"""US money flow by sector, style and theme (themes: his request, 31 Dec 2026). One traded ETF stands for each.

Flow score 0-100 = 40% strength vs the S&P 500 (1 month + half of 3 months, ranked inside its own table)
+ 30% Chaikin money flow over 20 days + 30% rotation quadrant.
The money label needs price AND volume to agree, so a strong price on weak volume is not called an inflow."""

from __future__ import annotations

import pandas as pd

from . import config as C
from . import ta

QV = {"Leading": 1, "Improving": 0.65, "Weakening": 0.35, "Lagging": 0}


def label(score: float, cmf: float | None, rs1m: float | None, quadrant: str | None) -> str:
    if cmf is None:
        return "Neutral"
    if cmf >= C.FLOW_CMF:                       # buying volume
        if score >= C.FLOW_IN and (rs1m or 0) > 0:
            return "Money in"
        return "Early buying" if quadrant in ("Leading", "Improving") else "Neutral"
    if score >= C.FLOW_IN:                      # strong price, volume does not confirm
        return "Price only"
    return "Money out" if score < C.FLOW_OUT and cmf <= -C.FLOW_CMF else "Neutral"


def rows(names: dict[str, str], data: dict[str, pd.DataFrame], spy_c: pd.Series, back: int = 0) -> list[dict]:
    """One row per ETF, best flow score first. back = work it out as it stood that many sessions ago."""
    if back:
        spy_c = spy_c.iloc[:-back]
    spy_r = {d: ta.ret(spy_c, d) for d in (7, 30, 91)}
    out = []
    for etf, name in names.items():
        df = data.get(etf)
        if df is None:
            continue
        df = df[df.index <= spy_c.index[-1]]
        if len(df) < 80:
            continue
        r = {d: ta.ret(df.Close, d) for d in (7, 30, 91)}
        cm = ta.cmf(df, 20)
        obv = ta.obv_slope(df, 20)
        out.append({"etf": etf, "name": name, "w1": r[7], "m1": r[30], "m3": r[91],
                    "rs1m": None if r[30] is None else round(r[30] - (spy_r[30] or 0), 2),
                    "rs3m": None if r[91] is None else round(r[91] - (spy_r[91] or 0), 2),
                    "cmf": None if cm is None else round(cm, 3), "obv": obv, "rrg": ta.rrg(df.Close, spy_c)})
    if not out:
        return []
    rk = pd.Series({s["etf"]: (s["rs1m"] or 0) + 0.5 * (s["rs3m"] or 0) for s in out}).rank(pct=True)
    for s in out:
        q = QV.get((s["rrg"] or {}).get("quadrant"), 0.5)
        cmq = 0.5 if s["cmf"] is None else max(0, min(1, 0.5 + s["cmf"] * 3))
        s["flow_score"] = round(100 * (0.4 * float(rk[s["etf"]]) + 0.3 * cmq + 0.3 * q))
        s["flow"] = label(s["flow_score"], s["cmf"], s["rs1m"], (s["rrg"] or {}).get("quadrant"))
        for k in ("w1", "m1", "m3", "obv"):
            s[k] = None if s[k] is None else round(s[k], 2)
    return sorted(out, key=lambda s: -s["flow_score"])


def with_change(names, data, spy_c) -> list[dict]:
    now, old = rows(names, data, spy_c), {s["etf"]: s["flow_score"] for s in rows(names, data, spy_c, 5)}
    for s in now:
        s["chg5"] = s["flow_score"] - old[s["etf"]] if s["etf"] in old else None
    return now


def themes(data: dict[str, pd.DataFrame], spy_c: pd.Series) -> list[dict]:
    """Theme rows with their family and the strongest and weakest scanned stocks of the theme (1-month move)."""
    out = with_change({k: v[0] for k, v in C.US_THEMES.items()}, data, spy_c)
    for s in out:
        _, s["family"], members = C.US_THEMES[s["etf"]]
        mv = []
        for m in members:
            df = data.get(m)
            r = None if df is None or len(df) < 60 else ta.ret(df.Close, 30)
            if r is not None:
                mv.append({"s": m, "m1": round(r, 1)})
        mv.sort(key=lambda x: -x["m1"])
        s["stocks"], s["weak"], s["up"], s["n"] = mv[:3], mv[::-1][:3], sum(x["m1"] > 0 for x in mv), len(mv)
    return out
