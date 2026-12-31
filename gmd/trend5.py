"""US equity Top 5: one long-only list (his request, 31 Dec 2026) with two kinds of idea.

  MO  Momentum      already a leader: uptrend (price > 50 EMA > 200 EMA, 200 EMA rising), relative
                    strength in the top 20%, within 10% of the 1-year high, and a new 20-day closing high.
  ET  Early trend   a trend that is just starting: in the last 6 months the stock spent time in a weak
                    phase, now it closes above the 50 and 200 EMA (20 EMA over 50 EMA, 50 EMA rising) with
                    its first 50-day high in 40 sessions, and 1-month strength in the top 30%.
A signal stays on the list for 5 sessions while the price is still near it.
Exit: no fixed target. The stop starts T5_TRAIL_ATR x ATR below the signal-day close and follows the
highest close up at the same distance; it never moves down.

`panel()` works on whole price histories, so the live page (last row) and tests/us_top5_backtest.py
(every row) use exactly the same rules. Every value on a row uses that day's close or earlier."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from . import ta

SETUP_NAME = {"MO": "Momentum", "ET": "Early trend"}


def features(df: pd.DataFrame) -> pd.DataFrame:
    """Per-stock values that need no other stock."""
    d = ta.add(df, 20)
    c = d.Close
    f = pd.DataFrame(index=d.index)
    f["close"], f["atr"], f["rsi"], f["adx"] = c, d.atr, d.rsi, d.adx
    f["e20"], f["e50"], f["e200"] = d.e20, d.e50, d.e200
    f["r12"] = c.shift(21) / c.shift(252) - 1        # 12-month move without the last month
    f["r21"], f["r63"], f["r126"] = c / c.shift(21) - 1, c / c.shift(63) - 1, c / c.shift(126) - 1
    hi252 = d.High.rolling(252, min_periods=200).max()
    f["from_high"] = c / hi252 - 1
    f["dvol"] = (c * d.Volume).rolling(20).mean()
    f["vr"] = d.Volume / d.v20.replace(0, np.nan)
    rng = (d.High - d.Low).replace(0, np.nan)
    f["clv"] = ((c - d.Low) / rng).fillna(0.5)
    mfv = ((2 * f.clv - 1) * d.Volume).rolling(20).sum()
    f["cmf"] = mfv / d.Volume.rolling(20).sum().replace(0, np.nan)
    f["ext"] = (c - d.e50) / d.atr
    s50, s200 = d.e50 / d.e50.shift(10) - 1, d.e200 / d.e200.shift(20) - 1
    hh20, hh50 = d.High.rolling(20).max().shift(1), d.High.rolling(50).max().shift(1)
    new20 = (c > hh20) & (c.shift(1) <= hh20.shift(1))
    new50 = c > hh50
    first50 = new50 & (new50.shift(1, fill_value=False).rolling(C.T5_ET_QUIET, min_periods=1).sum() == 0)
    weak = ((d.e50 < d.e200) | (c < d.e200)).astype(float).rolling(126, min_periods=100).mean()
    old = pd.Series(np.arange(len(d)) >= 219, index=d.index)
    f["mo"] = old & new20 & (c > d.e50) & (d.e50 > d.e200) & (s200 > 0) & (f.from_high >= -C.T5_NEAR_HIGH)
    f["et"] = old & first50 & (weak >= C.T5_ET_WEAK) & (c > d.e200) & (d.e20 > d.e50) & (s50 > 0)
    f["weak"], f["hh20"], f["hh50"] = weak, hh20, hh50
    f["trend_pts"] = ((c > d.e20).astype(int) + (d.e20 > d.e50) + (d.e50 > d.e200) + (s50 > 0.003) + (s200 > 0)) / 5
    return f


def _wide(feats: dict, col: str) -> pd.DataFrame:
    return pd.DataFrame({s: f[col] for s, f in feats.items()})


def panel(feats: dict[str, pd.DataFrame], sector: dict[str, str], min_dvol: float = None,
          weights: dict = None, long_rs: bool = None) -> dict[str, pd.DataFrame]:
    """Dates x stocks tables: `score` (NaN = no idea that day), `kind`, `age` and the parts."""
    W = weights or C.T5_W
    long_rs = C.T5_LONG_RS if long_rs is None else long_rs
    g = {k: _wide(feats, k) for k in ("close", "atr", "adx", "r21", "r63", "r126", "r12", "dvol", "vr", "clv", "cmf", "ext",
                                      "mo", "et", "hh20", "hh50", "trend_pts")}
    ok = (g["dvol"] >= (C.US_MIN_DOLLAR_VOL if min_dvol is None else min_dvol)) & g["r126"].notna() \
        & (g["atr"] >= C.T5_MIN_ATR_PCT / 100 * g["close"])
    rs = (0.2 * g["r21"] + 0.4 * g["r63"] + 0.4 * g["r126"]).where(ok).rank(axis=1, pct=True)
    if long_rs:      # half 3/6-month, half 12-month strength (stocks with a shorter history: 3/6-month only)
        r12 = g["r12"].where(ok).rank(axis=1, pct=True)
        rs = (0.5 * rs + 0.5 * r12.fillna(rs)).rank(axis=1, pct=True)
    rs1 = g["r21"].where(ok).rank(axis=1, pct=True)
    gain = (rs - rs.shift(21)).clip(0, 0.4) / 0.4
    sec = pd.Series({s: sector.get(s) or "?" for s in rs.columns})
    sec_ret = (0.5 * g["r21"] + 0.5 * g["r63"]).where(ok).T.groupby(sec).mean().T
    sec_rk = sec_ret.rank(axis=1, pct=True)
    secp = pd.DataFrame({s: sec_rk[sec[s]] for s in rs.columns}).fillna(0.5)

    et0 = (g["et"] == True) & ok & (rs1 >= C.T5_ET_RS1)  # noqa: E712
    mo0 = (g["mo"] == True) & ok & (rs >= C.T5_MO_RS) & ~et0  # noqa: E712
    sig = et0 | mo0
    hold = C.T5_FRESH - 1

    def since(x):      # value on the signal day, carried for the fresh window
        return x.where(sig).ffill(limit=hold)
    kind_n = since(et0.astype(float))
    level = since(g["hh50"].where(et0, g["hh20"]))
    sclose, satr = since(g["close"]), since(g["atr"])
    c = g["close"]
    live = kind_n.notna() & (c >= level - 0.5 * satr) & (c <= sclose + C.T5_CHASE_ATR * satr) & ok
    n = pd.Series(np.arange(len(c)), index=c.index)
    row = pd.DataFrame({s: n for s in c.columns})
    age = row - since(row.astype(float))

    is_et = kind_n == 1
    strength = (0.5 * rs1 + 0.5 * gain).where(is_et, rs)
    trend = 0.6 * g["trend_pts"] + 0.4 * (g["adx"].clip(0, 40) / 40)
    room = 1 - ((g["ext"] - 2) / 4).clip(0, 1)
    setup = 0.5 * since(g["clv"]) + 0.5 * room
    vol = 0.6 * (since(g["vr"]) - 1).clip(0, 1).fillna(0) + 0.4 * (0.5 + 3 * g["cmf"]).clip(0, 1).fillna(0.5)
    parts = {"momentum": W["momentum"] * strength, "trend": W["trend"] * trend, "setup": W["setup"] * setup,
             "volume": W["volume"] * vol, "macro": W["macro"] * secp}
    score = sum(parts.values()).where(live)
    return {"score": score, "kind": is_et, "age": age, "rs": rs, "rs1": rs1, "rs_gain": rs - rs.shift(21), "sector": secp,
            "vr": since(g["vr"]), "level": level, "close": c, "atr": g["atr"], "parts": parts}


_GROUP = {s: g for g, members in C.US_GROUPS.items() for s in members}


def group_of(sym: str, meta: dict) -> str:
    """Specific business group: our own list first, else the official sub-industry."""
    ind = str((meta.get(sym) or {}).get("industry") or "")
    return _GROUP.get(sym) or ("" if ind.lower() == "nan" else ind)


def ideas(data: dict[str, pd.DataFrame], meta: dict[str, dict]) -> list[dict]:
    """Today's ideas, best score first."""
    feats = {s: features(df) for s, df in data.items() if len(df) >= 220 and df.Close.iloc[-1] >= C.US_MIN_PRICE}
    if not feats:
        return []
    p = panel(feats, {s: m.get("sector") for s, m in meta.items()})
    t = p["score"].index[-1]
    grp = {s: group_of(s, meta) for s in feats}
    moves = {}
    for s, f in feats.items():
        if grp[s] and f.index[-1] == t and f.r21.iloc[-1] == f.r21.iloc[-1]:
            moves.setdefault(grp[s], []).append(float(f.r21.iloc[-1]) * 100)
    out = []
    for s, sc in p["score"].loc[t].dropna().items():
        f = feats[s]
        if f.index[-1] != t:          # a stock whose last candle is older than the market's
            continue
        x = f.iloc[-1]
        et = bool(p["kind"].at[t, s])
        age = int(p["age"].at[t, s])
        sig_ts = p["score"].index[len(p["score"]) - 1 - age]
        entry, a = float(x.close), float(x.atr)
        stop = entry - C.T5_TRAIL_ATR * a
        rs, rs1, vr = float(p["rs"].at[t, s]), float(p["rs1"].at[t, s]), p["vr"].at[t, s]
        if et:
            why = [f"first 50-day high in {C.T5_ET_QUIET}+ sessions, after {x.weak * 100:.0f}% of the last 6 months in a weak phase",
                   f"1-month strength: top {max(1, round(100 - rs1 * 100))}% of the scanned stocks"]
            if p["rs_gain"].at[t, s] > 0.05:
                why.append(f"strength rank up {p['rs_gain'].at[t, s] * 100:.0f} places in a month")
        else:
            why = [f"new 20-day high, {abs(x.from_high) * 100:.1f}% below the 1-year high",
                   f"3 to 6-month strength: top {max(1, round(100 - rs * 100))}% of the scanned stocks"]
        why.append(f"price change: 1 month {x.r21 * 100:+.0f}%, 3 months {x.r63 * 100:+.0f}%, 6 months {x.r126 * 100:+.0f}%")
        mv = moves.get(grp[s], [])
        if len(mv) >= C.US_GROUP_MIN:
            why.append(f"{grp[s]} group: average {sum(mv) / len(mv):+.0f}% in 1 month, {sum(m > 0 for m in mv)} of {len(mv)} stocks up")
        why.append(f"sector strength rank {p['sector'].at[t, s] * 100:.0f}/100")
        why.append("signal on the latest candle" if age == 0 else f"signal {age} session{'s' if age > 1 else ''} ago, price still near it")
        warns = []
        if x.rsi > 75:
            warns.append(f"RSI {x.rsi:.0f}: stretched")
        if x.ext > 5:
            warns.append("far above the 50 EMA (extended)")
        if vr == vr and vr < 1:
            warns.append("signal-day volume below average")
        risk = (entry - stop) / entry * 100
        if risk > 20:
            warns.append(f"wide stop ({risk:.1f}%): use a smaller size")
        out.append({"symbol": s, "name": meta.get(s, {}).get("name", s), "sector": meta.get(s, {}).get("sector") or "", "group": grp[s],
                    "side": "Long", "setup": "ET" if et else "MO", "setup_name": SETUP_NAME["ET" if et else "MO"],
                    "view": C.T5_VIEW, "tf": "1d", "candle": t.isoformat(), "signal": sig_ts.strftime("%Y-%m-%d"), "age": age,
                    "entry": round(entry, 4), "stop": round(stop, 4), "target": None, "risk_pct": round(risk, 2), "rr": None,
                    "trail_atr": C.T5_TRAIL_ATR, "max_days": C.T5_MAX_DAYS, "score": int(round(sc)),
                    "parts": {**{k: round(float(v.at[t, s]), 1) for k, v in p["parts"].items() if C.T5_W[k]},
                              "vol_ratio": None if vr != vr else round(float(vr), 2)},
                    "part_max": {k: w for k, w in C.T5_W.items() if w}, "reasons": why, "warns": warns,
                    "trend": "up", "rsi": round(float(x.rsi), 1), "tv": s, "yahoo": s, "dollar_vol": round(float(x.dvol) / 1e6),
                    "level": round(float(p["level"].at[t, s]), 4), "logged": True, "_s": float(sc)})
    out.sort(key=lambda i: -i.pop("_s"))
    return out
