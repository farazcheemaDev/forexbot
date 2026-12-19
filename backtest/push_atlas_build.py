"""Push atlas, step 1: 1-second grids for every 2026 trading day, 04:00-16:20 New York, from Exness ticks via MT5 (s218).

Per day one file strategy_analysis/data/push_atlas/<day>.npz (git-ignored):
  USTECm: mid, spread, ticks, bid changes, ask changes, mid up-ticks, mid down-ticks (per second k = state AS OF the end of second k;
          counts are events in (k-1, k])
  US500m, US30m, DE30m, STOXX50m, NVDAm, DXYm: mid (as of), ticks
Second 0 = 04:00:00 New York. Missing symbols are stored as all-NaN. Usage: python -m backtest.push_atlas_build [--from YYYY-MM-DD]
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "strategy_analysis" / "data" / "push_atlas"
N = 12 * 3600 + 1200
OTHERS = ("US500m", "US30m", "DE30m", "STOXX50m", "NVDAm", "DXYm")


def pull(mt5, sym, a):
    tk = mt5.copy_ticks_range(sym, a.tz_convert("UTC").to_pydatetime(), (a + pd.Timedelta(seconds=N)).tz_convert("UTC").to_pydatetime(),
                              mt5.COPY_TICKS_ALL)
    if tk is None or len(tk) < 500:
        return None
    tk = tk[(tk["bid"] > 0) & (tk["ask"] > 0)]
    t = (tk["time_msc"].astype(np.int64) - a.tz_convert("UTC").value // 10**6) / 1000.0
    return t, tk["bid"].astype(float), tk["ask"].astype(float)


def asof(t, x, sec):
    i = np.searchsorted(t, sec, "right") - 1
    out = np.where(i >= 0, x[np.clip(i, 0, None)], np.nan)
    return out


def counts(t, mask, sec):
    tt = t[mask]
    return np.diff(np.r_[0, np.searchsorted(tt, sec, "right")]).astype(np.float32)


def main():
    import MetaTrader5 as mt5
    assert mt5.initialize()
    OUT.mkdir(parents=True, exist_ok=True)
    start = sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else "2026-01-02"
    sec = np.arange(1, N + 1, dtype=float)
    for day in pd.bdate_range(start, "2026-12-18"):
        f = OUT / f"{day.date()}.npz"
        if f.exists():
            continue
        a = pd.Timestamp(day.date()).tz_localize("America/New_York") + pd.Timedelta(hours=4)
        q = pull(mt5, "USTECm", a)
        if q is None or len(q[0]) < 20000:
            print(day.date(), "no USTECm", flush=True)
            continue
        t, b, k = q
        m = (b + k) / 2
        db, dk, dm = np.r_[False, np.diff(b) != 0], np.r_[False, np.diff(k) != 0], np.r_[0, np.diff(m)]
        d = dict(nq_mid=asof(t, m, sec).astype(np.float64), nq_spr=asof(t, k - b, sec).astype(np.float32),
                 nq_cnt=counts(t, np.ones(len(t), bool), sec), nq_bidch=counts(t, db, sec), nq_askch=counts(t, dk, sec),
                 nq_up=counts(t, dm > 0, sec), nq_dn=counts(t, dm < 0, sec))
        for s in OTHERS:
            z = pull(mt5, s, a)
            if z is None:
                d[f"{s}_mid"] = np.full(N, np.nan)
                d[f"{s}_cnt"] = np.zeros(N, np.float32)
            else:
                d[f"{s}_mid"] = asof(z[0], (z[1] + z[2]) / 2, sec)
                d[f"{s}_cnt"] = counts(z[0], np.ones(len(z[0]), bool), sec)
        np.savez_compressed(f, **d)
        print(day.date(), f"NQ ticks {len(t):,}", flush=True)


if __name__ == "__main__":
    main()
