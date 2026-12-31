"""Backtest of the US Top 5 (gmd/trend5.py) on ~10 years of daily candles. Read-only.
Buys the day's Top 5 at the next open, trailing stop from the evening before, 0.2% round-trip cost.
Compared with: random stocks from the same list with the same exits, all stocks held equally, SPY, RSP,
and today's live rules (gmd/setups.py, Swing and Positional, top 5 each).
Bias to remember: the stock list is TODAY'S index members, so every row (except SPY/RSP) looks better than it was."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gmd import config as C  # noqa: E402
from gmd import setups, sources, ta, trend5  # noqa: E402

COST = 0.2
SPLIT = pd.Timestamp("2022-01-01")
OUT = {}
np.set_printoptions(legacy="1.25")


def norm(df):
    df = ta.complete_daily(df, "us").copy()
    df.index = df.index.normalize()
    return df[~df.index.duplicated(keep="last")]


def walk_trail(o, h, l, c, a, i, k, max_n=252):
    """Signal at row i, buy at open i+1. Returns (exit row, exit price, first stop) or None."""
    n = len(c)
    if i + 1 >= n or not np.isfinite(o[i + 1]):
        return None
    stop0 = stop = c[i] - k * a[i]
    top = c[i]
    for j in range(i + 1, min(n, i + 1 + max_n)):
        if not np.isfinite(c[j]):
            return j - 1, c[j - 1], stop0
        if l[j] <= stop:
            return j, min(o[j], stop), stop0
        top = max(top, c[j])
        stop = max(stop, top - k * a[j])
    return j, c[j], stop0


def stats(t):
    if not len(t):
        return {"n": 0}
    w, x = t[t.net > 0].net, t[t.net <= 0].net
    return {"n": len(t), "win%": round(100 * len(w) / len(t), 1), "avg%": round(t.net.mean(), 2), "median%": round(t.net.median(), 2),
            "avgR": round(t.r.mean(), 2), "PF": round(w.sum() / -x.sum(), 2) if x.sum() < 0 else None,
            "days": round(t.days.mean()), "avg_win": round(w.mean(), 1), "avg_loss": round(x.mean(), 1), "best": round(t.net.max()),
            "vs_spy_avg%": round((t.net - t.spy).mean(), 2) if "spy" in t else None}


def curve(tr, close, slots):
    """Equal-weight portfolio of at most `slots` trades; first come first served, best score first."""
    ret = close.pct_change(fill_method=None)
    ex = np.zeros(len(close)); used = np.zeros(len(close), int)
    for r in tr.sort_values(["i", "rank"]).itertuples():
        a, b = r.i + 1, r.j
        if used[a:b + 1].max(initial=0) >= slots:
            continue
        used[a:b + 1] += 1
        col = close.columns.get_loc(r.sym)
        x = ret.iloc[a:b + 1, col].to_numpy().copy()
        cl = close.iloc[:, col].to_numpy()
        x[0] = (cl[a] if b > a else r.exit) / r.entry - 1
        if b > a:
            x[-1] = r.exit / cl[b - 1] - 1
        x[0] -= COST / 100
        ex[a:b + 1] += np.nan_to_num(x) / slots
    return pd.Series(ex, index=close.index), used


def basket(tr, close):
    """Every open trade held in equal weight each day (no slot limit, so no luck of the order). Net of costs."""
    ret = close.pct_change(fill_method=None).to_numpy(); cl = close.to_numpy()
    tot, cnt = np.zeros(len(close)), np.zeros(len(close))
    loc = {s: n for n, s in enumerate(close.columns)}
    for r in tr.itertuples():
        a, b, m = r.i + 1, r.j, loc[r.sym]
        x = np.nan_to_num(ret[a:b + 1, m].copy())
        x[0] = (cl[a, m] if b > a else r.exit) / r.entry - 1
        if b > a:
            x[-1] = r.exit / cl[b - 1, m] - 1
        x[0] -= COST / 100
        tot[a:b + 1] += x; cnt[a:b + 1] += 1
    return pd.Series(np.where(cnt > 0, tot / np.maximum(cnt, 1), 0), index=close.index), cnt


def perf(r):
    if len(r) < 30:
        return {}
    eq = (1 + r).cumprod()
    yrs = max(0.1, len(r) / 252)
    return {"CAGR%": round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 1), "maxDD%": round((eq / eq.cummax() - 1).min() * 100, 1),
            "sharpe": round(r.mean() / r.std() * 252 ** 0.5, 2) if r.std() > 0 else None}


def old_one(a):
    """Today's live rules on one stock: every signal with its fixed-target exit."""
    sym, df = a
    out = []
    for view in ("swing", "positional"):
        v = C.VIEWS[view]
        d = ta.add(df, v["pb_ema"])
        o, h, l, c = (d[k].to_numpy() for k in ("Open", "High", "Low", "Close"))
        cand = np.where((c > o) & (c > np.r_[np.inf, h[:-1]]) & (np.arange(len(c)) >= 260))[0]
        for i in cand:
            for x in setups.find(d.iloc[max(0, i - 299):i + 1], view, {"symbol": sym, "fit": 50}):
                if i + 1 >= len(c):
                    continue
                e, s, t = o[i + 1], x["stop"], x["target"]
                end = d.index[i + 1] + pd.Timedelta(days=v["max_days"])
                j, px = i + 1, None
                while j < len(c) and d.index[j] < end:
                    if l[j] <= s:
                        px = min(o[j], s); break
                    if h[j] >= t:
                        px = max(o[j], t); break
                    j += 1
                if px is None:
                    j = min(j, len(c)) - 1; px = c[j]
                if e <= s:
                    px, j = e, i + 1
                out.append({"date": d.index[i], "jd": d.index[j], "sym": sym, "view": view, "setup": x["setup"], "score": x["score"],
                            "entry": e, "exit": px, "net": (px / e - 1) * 100 - COST, "r": (px / e - 1) * 100 / max(.3, (e - s) / e * 100),
                            "days": (d.index[j] - d.index[i]).days})
    return out


def grid(L):
    """Round 2: score weights x strength lookback x stop distance. Choose on "to21", check on "from22"."""
    A, ix, cols, close, bull = L["A"], L["ix"], L["cols"], L["close"], L["bull"]
    atr, spc, start, meta, feats = L["atr"], L["spc"], L["start"], L["meta"], L["feats"]
    sec = np.array([meta[s].get("sector") or "?" for s in cols])
    paths = {}

    def trade(i, m, k):
        if (i, m, k) not in paths:
            paths[(i, m, k)] = walk_trail(A["Open"][:, m], A["High"][:, m], A["Low"][:, m], A["Close"][:, m], atr[:, m], i, k)
        return paths[(i, m, k)]

    def go(name, P, k, only=None, cap=None, rand=None, n=5):
        S, K, ok = P["score"].to_numpy(), P["kind"].to_numpy(), P["rs"].notna().to_numpy()
        rg = np.random.default_rng(rand) if rand is not None else None
        busy, rows = {}, []
        for i in range(start, len(ix) - 1):
            idx = np.where(~np.isnan(S[i]))[0]
            if only is not None:
                idx = idx[K[i][idx] == only]
            idx = idx[np.argsort(-S[i][idx])]
            if cap:
                c, kp = {}, []
                for m in idx:
                    c[sec[m]] = c.get(sec[m], 0) + 1
                    if c[sec[m]] <= cap:
                        kp.append(m)
                idx = np.array(kp, int)
            idx = idx[:n]
            if rg is not None:
                good = np.where(ok[i] & np.isfinite(atr[i]) & np.isfinite(A["Close"][i]))[0]
                idx = rg.choice(good, size=min(n, len(good)), replace=False)
            for rk, m in enumerate(idx):
                if busy.get(m, -1) >= i:
                    continue
                t = trade(i, m, k)
                if t is None:
                    continue
                j, x, s0 = t
                e = A["Open"][i + 1, m]
                busy[m] = j
                rows.append({"i": i, "j": j, "date": ix[i], "sym": cols[m], "rank": rk, "entry": e, "exit": x, "kind": "ET" if K[i][m] else "MO",
                             "net": (x / e - 1) * 100 - COST, "r": (x / e - 1) / max(.003, (e - s0) / e), "days": (ix[j] - ix[i]).days,
                             "spy": (spc[j] / spc[i] - 1) * 100})
        t = pd.DataFrame(rows)
        b, cnt = basket(t, close)
        b = b.iloc[start:]
        s = stats(t)
        ten = perf(curve(t, close, 10)[0].iloc[start:])
        o = {"n": s["n"], "win": s["win%"], "avg": s["avg%"], "med": s["median%"], "PF": s["PF"], "days": s["days"], "worst": round(t.net.min()),
             "avg21": round(t[t.date < SPLIT].net.mean(), 2), "avg22": round(t[t.date >= SPLIT].net.mean(), 2),
             "no_top10_avg": round(t.net.sort_values().iloc[:-10].mean(), 2),
             "basket": perf(b), "to21": perf(b[b.index < SPLIT]), "from22": perf(b[b.index >= SPLIT]), "open": round(cnt[start:].mean()), "ten_slots": ten}
        OUT[name] = o
        print(f"{name:44s}", json.dumps(o, default=float))
        return t

    secs = {s: m.get("sector") for s, m in meta.items()}
    WS = {"W0": C.T5_W, "W60": {"momentum": 60, "trend": 10, "setup": 10, "volume": 10, "macro": 10},
          "W100": {"momentum": 100, "trend": 0, "setup": 0, "volume": 0, "macro": 0}}
    panels = {(w, lr): trend5.panel(feats, secs, weights=WS[w], long_rs=lr) for w in WS for lr in (False, True)}
    for k in (4.0, 6.0, 8.0):
        for sd in (1, 2, 3, 4, 5):
            go(f"RANDOM k{k:.0f} #{sd}", panels[("W0", False)], k, rand=sd)
        for (w, lr), P in panels.items():
            go(f"{w} {'3/6+12m' if lr else '3/6m'} k{k:.0f}", P, k)
    for (w, lr) in (("W0", False), ("W60", False), ("W60", True)):
        P = panels[(w, lr)]
        nm = f"{w} {'3/6+12m' if lr else '3/6m'} k6"
        go(nm + " momentum only", P, 6.0, only=False)
        go(nm + " early only", P, 6.0, only=True)
        t = go(nm + " max 2 per sector", P, 6.0, cap=2)
        print(t.groupby("kind").net.agg(["count", "mean", "median"]).round(2).to_string())
        print(t.groupby(t.date.dt.year).net.agg(["count", "mean"]).round(2).T.to_string())
    for nm, s in (("SPY", pd.Series(spc, index=ix)), ("RSP", L["rsp"].Close.reindex(ix))):
        r = s.pct_change(fill_method=None).fillna(0).iloc[start:]
        print(nm, perf(r), perf(r[r.index < SPLIT]), perf(r[r.index >= SPLIT]))
    r = close.pct_change(fill_method=None).where(L["p"]["rs"].shift(1).notna()).mean(axis=1).fillna(0).iloc[start:]
    print("ALL STOCKS HELD", perf(r), perf(r[r.index < SPLIT]), perf(r[r.index >= SPLIT]))
    Path("out").mkdir(exist_ok=True)
    Path("out/us_top5_grid.json").write_text(json.dumps(OUT, indent=1, default=float))


def main():
    uni = sources.us_universe()
    meta = {u["symbol"]: u for u in uni}
    raw = {k: norm(v) for k, v in sources.yahoo_many(list(meta) + ["SPY", "RSP"], "1d", "10y", workers=10).items()}
    spy, rsp = raw.pop("SPY"), raw.pop("RSP")
    data = {s: d.reindex(spy.index.intersection(d.index)) for s, d in raw.items() if len(d) >= 300}
    print("stocks", len(data), "from", spy.index[0].date(), "to", spy.index[-1].date())
    feats = {s: trend5.features(d) for s, d in data.items()}
    p = trend5.panel(feats, {s: m.get("sector") for s, m in meta.items()})
    sc = p["score"]
    ix, cols = sc.index, list(sc.columns)
    A = {k: pd.DataFrame({s: data[s][k] for s in cols}).reindex(ix).to_numpy() for k in ("Open", "High", "Low", "Close")}
    atr = p["atr"].to_numpy(); S = sc.to_numpy(); K = p["kind"].to_numpy()
    close = p["close"]
    sc_ = spy.Close.reindex(ix); so = spy.Open.reindex(ix).to_numpy(); spc = sc_.to_numpy()
    bull = (spy.Close > spy.Close.rolling(200).mean()).reindex(ix).to_numpy()
    n_day = (~np.isnan(S)).sum(1)
    start = 260
    OUT["signals"] = {"days": len(ix) - start, "median ideas a day": float(np.median(n_day[start:])),
                      "days with 5+": round(100 * float((n_day[start:] >= 5).mean())), "days with 0": round(100 * float((n_day[start:] == 0).mean()))}

    if "--grid" in sys.argv:
        return grid(locals())

    def run(k=C.T5_TRAIL_ATR, only=None, mkt=False, top=5, rand=None, min_score=0):
        busy, rows = {}, []
        rg = np.random.default_rng(rand) if rand is not None else None
        for i in range(start, len(ix) - 1):
            if mkt and not bull[i]:
                continue
            s = S[i]
            idx = np.where(~np.isnan(s) & (s >= min_score))[0]
            if only is not None:
                idx = idx[K[i][idx] == only]
            idx = idx[np.argsort(-s[idx])][:top]
            if rg is not None:
                good = np.where(np.isfinite(atr[i]) & np.isfinite(A["Close"][i]) & p_ok[i])[0]
                idx = rg.choice(good, size=min(len(idx), len(good)), replace=False)
            for rk, m in enumerate(idx):
                if busy.get(m, -1) >= i:
                    continue
                r = walk_trail(A["Open"][:, m], A["High"][:, m], A["Low"][:, m], A["Close"][:, m], atr[:, m], i, k)
                if r is None:
                    continue
                j, x, s0 = r
                e = A["Open"][i + 1, m]
                busy[m] = j
                rows.append({"i": i, "j": j, "date": ix[i], "sym": cols[m], "rank": rk, "kind": "ET" if K[i][m] else "MO", "score": s[m],
                             "entry": e, "exit": x, "net": (x / e - 1) * 100 - COST, "r": (x / e - 1) / max(.003, (e - s0) / e),
                             "days": (ix[j] - ix[i]).days, "spy": (spc[j] / so[i + 1] - 1) * 100, "open": j >= len(ix) - 1})
        return pd.DataFrame(rows)

    p_ok = p["rs"].notna().to_numpy()

    def show(name, t):
        res = {"all": stats(t)}
        for nm, q in (("to 2021", t[t.date < SPLIT]), ("2022 on", t[t.date >= SPLIT])):
            res[nm] = stats(q)
        for sl in (5, 10):
            r, used = curve(t, close, sl)
            r = r.iloc[start:]
            res[f"{sl} slots"] = {**perf(r), "to21": perf(r[r.index < SPLIT]), "from22": perf(r[r.index >= SPLIT]), "filled%": round(100 * used[start:].mean() / sl)}
        OUT[name] = res
        print("\n##", name)
        for a, b in res.items():
            print("  ", a, b)
        return t

    base = show("LIVE RULES Top 5", run())
    b, cnt = basket(base, close)
    b = b.iloc[start:]
    print("basket of all open Top 5 trades", perf(b), perf(b[b.index < SPLIT]), perf(b[b.index >= SPLIT]), "open", round(cnt[start:].mean()))
    print("basket by year", ((1 + b).groupby(b.index.year).prod() * 100 - 100).round(1).to_dict())
    print("SPY by year", ((1 + sc_.pct_change().iloc[start:]).groupby(ix[start:].year).prod() * 100 - 100).round(1).to_dict())
    print("first stop distance %", (atr[base.i, [cols.index(x) for x in base.sym]] * C.T5_TRAIL_ATR / base.entry * 100).describe().round(1).to_dict())
    print("worst", base.sort_values("net").head(6)[["date", "sym", "net"]].to_string())
    show("TOP5 only when SPY > 200-day", run(mkt=True))
    show("Momentum only (top 5)", run(only=False))
    show("Early trend only (top 5)", run(only=True))
    show("All signals", run(top=999))
    show("TOP5 score >= 70", run(min_score=70))
    for sd in (1, 2, 3):
        show(f"RANDOM stocks, same exits #{sd}", run(rand=sd))
    print("\n## by kind and score, base")
    print(base.groupby("kind").net.describe().round(2))
    print(base.groupby(pd.cut(base.score, [0, 55, 60, 65, 70, 75, 80, 100])).net.agg(["count", "mean", "median"]).round(2))
    print(base.groupby("rank").net.agg(["count", "mean"]).round(2))
    print("by year"); print(base.groupby(base.date.dt.year).net.agg(["count", "mean", lambda x: round((x > 0).mean() * 100)]).round(2))
    print("market up/down at entry"); print(base.groupby(pd.Series(bull[base.i.to_numpy()], index=base.index)).net.agg(["count", "mean", "median"]).round(2))
    for nm, s in (("SPY", sc_), ("RSP equal weight", rsp.Close.reindex(ix))):
        r = s.pct_change(fill_method=None).fillna(0).iloc[start:]
        OUT[nm] = {**perf(r), "to21": perf(r[r.index < SPLIT]), "from22": perf(r[r.index >= SPLIT])}
    r = close.pct_change(fill_method=None).where(p["rs"].shift(1).notna()).mean(axis=1).fillna(0).iloc[start:]
    OUT["Same stock list, all held equally"] = {**perf(r), "to21": perf(r[r.index < SPLIT]), "from22": perf(r[r.index >= SPLIT])}
    for k in ("SPY", "RSP equal weight", "Same stock list, all held equally", "signals"):
        print(k, OUT[k])
    Path("out").mkdir(exist_ok=True)
    base.drop(columns=["i", "j"]).round(3).to_csv("out/top5_trades.csv", index=False)
    Path("out/us_top5_backtest.json").write_text(json.dumps(OUT, indent=1, default=str))

    if "--old" in sys.argv:
        with ProcessPoolExecutor() as ex:
            rows = [x for r in ex.map(old_one, data.items(), chunksize=4) for x in r]
        t = pd.DataFrame(rows)
        t = t[t.score >= C.MIN_SCORE]
        pos = {d: n for n, d in enumerate(ix)}
        t = t[t.date.isin(pos) & t.jd.isin(pos)]
        t["i"], t["j"] = t.date.map(pos), t.jd.map(pos)
        t["spy"] = (spc[t.j] / so[np.minimum(t.i + 1, len(ix) - 1)] - 1) * 100
        dv = _dv = pd.DataFrame({s: feats[s].dvol for s in cols})
        t = t[[dv.at[a, b] >= C.US_MIN_DOLLAR_VOL for a, b in zip(t.date, t.sym)]]
        for view in ("swing", "positional"):
            q = t[t["view"] == view].sort_values(["i", "score"], ascending=[True, False])
            q["rank"] = q.groupby("i").cumcount()
            q = q[q["rank"] < 5]
            keep, busy = [], {}
            for x in q.itertuples():
                ok = busy.get(x.sym, -1) < x.i
                if ok:
                    busy[x.sym] = x.j
                keep.append(ok)
            q = q[keep]
            show(f"TODAY'S LIVE RULES {view} top 5", q)
            print(q.groupby("setup").net.agg(["count", "mean", "median"]).round(2))
        Path("out/us_top5_backtest.json").write_text(json.dumps(OUT, indent=1, default=str))


if __name__ == "__main__":
    main()
