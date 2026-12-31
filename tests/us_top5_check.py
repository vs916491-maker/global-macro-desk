"""Rules check for the US Top 5: the Track record's trailing stop, run day by day like the live job,
must end every trade on the same day and price as the backtest. Run: python tests/us_top5_check.py"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from gmd import config as C  # noqa: E402
from gmd import record, ta, trend5  # noqa: E402
from us_top5_backtest import walk_trail  # noqa: E402

done = 0
for seed in range(25):
    r = np.random.default_rng(seed)
    n = 420
    c = 100 * np.exp(np.cumsum(r.normal(0.0008, 0.02, n)))
    o = np.r_[c[0], c[:-1]] * (1 + r.normal(0, 0.006, n))
    df = pd.DataFrame({"Open": o, "High": np.maximum(o, c) * 1.007, "Low": np.minimum(o, c) * 0.993, "Close": c, "Volume": 1e6},
                      index=pd.bdate_range("2025-01-01", periods=n) + pd.Timedelta(hours=14.5))
    a, i = ta.atr(df), 230
    j, px, s0 = walk_trail(o, df.High.to_numpy(), df.Low.to_numpy(), c, a.to_numpy(), i, C.T5_TRAIL_ATR)
    row = {"side": "Long", "status": "pending", "stop": s0, "target": None, "planned_entry": c[i], "max_days": C.T5_MAX_DAYS,
           "entry_after": (df.index[i] + pd.Timedelta(hours=6.75)).isoformat() + "Z", "info": {"trail_atr": C.T5_TRAIL_ATR}}
    prev = s0
    for d in range(i, n):
        u = record.walk(row, df.iloc[:d + 1])
        if u:
            row.update(u)
            assert row["info"]["stop_now"] >= prev - 1e-3, "stop moved down"
            prev = row["info"]["stop_now"]
        if row["status"] == "closed":
            break
    if row["status"] == "closed":
        done += 1
        assert row["exit_ts"][:10] == str(df.index[j])[:10] and abs(row["exit"] - px) < 1e-6, (seed, row, j, px)
    # no look-ahead: a day's features must not change when later candles arrive
    f1, f2 = trend5.features(df).iloc[300], trend5.features(df.iloc[:301]).iloc[-1]
    assert np.allclose(f1.astype(float), f2.astype(float), equal_nan=True), "look-ahead in features"
assert done > 10
print(f"OK: {done} closed trades match the backtest; stops never move down; no look-ahead")
