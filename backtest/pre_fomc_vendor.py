"""NASDAQ BEFORE THE FED on a second vendor - CME NQ futures (Databento), S&P and DAX (2026-12-05)

The forward ledger's 'pre_fomc' lead (long NASDAQ from 24 h before each FOMC statement to 5 minutes before it, 1.27bp) was measured on
HistData's NSXUSD CFD only: +0.250% (t 3.14) before the daylight-saving fix, +0.210% (t 2.69) after (histdata_1m.dst_gap). This file
re-measures it, unchanged, on the CME NQ front contract (a different vendor and instrument, no HistData clock), and on the S&P and the
DAX (HistData, corrected) as a breadth check. Same statement times (ForexFactory), same entry / exit, same cost.

REGISTERED BEFORE THE FIRST RUN (2026-12-05)
  V1  On NQ futures the mean is > 0 with t >= 2. (60%)
  V2  Per-statement returns on NQ and on the CFD correlate >= 0.90. (85%)
  V3  The S&P version is positive but smaller than NASDAQ's. (60%)
  V4  Both halves (first 60% of statements / the rest) are positive on NQ. (55%)

RESULT (2026-12-05 00:42 UTC, logs/pre_fomc_vendor.txt): V1-V4 all RIGHT. CME NQ futures, 131 statements 2010-06..2026-09: +0.186% a
  statement after 1.27bp (t 2.39), won 55%; per-statement correlation with the CFD 1.000 on 123 shared (the CFD read is not a vendor
  artifact). S&P +0.146% (t 2.36), DAX +0.156% (t 1.74). BUT the first 60% of statements are ~0 (NQ +0.028%, t 0.38) and the rest
  +0.419% (t 2.68): by year it is mostly 2020 (+1.04%) and 2022 (+1.30%); 2025-26 ~0. A real effect on two vendors, concentrated in
  two years - a lead, about +1.5% a year at 1x (8 statements), not a book on its own.

    python -m backtest.pre_fomc_vendor
"""
from __future__ import annotations

import sys
from math import sqrt
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import backtest.his_hour_drivers as D  # noqa: E402

LOG = ROOT / "logs" / "pre_fomc_vendor.txt"
COST = 1.27e-4


def statements():
    from backtest import fx_macro_data as md
    ff = md.load("ff_2007_2026.csv")
    st = pd.to_datetime(ff[(ff.currency == "USD") & (ff.name == "FOMC Statement")].utc)
    return np.array(sorted(set(st.values.astype("datetime64[ns]"))))


def legs(series: pd.Series, st: np.ndarray) -> pd.DataFrame:
    a = D.at(series, st - np.timedelta64(24, "h"))
    b = D.at(series, st - np.timedelta64(5, "m"))
    r = (b / a - 1 - COST) * 100
    return pd.DataFrame({"st": st, "r": r}).dropna()


def stats(x):
    x = np.asarray(x, float)
    return len(x), x.mean(), x.mean() / (x.std(ddof=1) / sqrt(len(x)))


def main():
    st = statements()
    nq = D.load_nq()
    nq.index = nq.index + np.timedelta64(60, "s")            # close-of-minute convention, as load_hd
    out = {"NQ futures (CME)": legs(nq, st)}
    for lab, sym in (("NASDAQ CFD (HistData)", "NSXUSD"), ("S&P CFD (HistData)", "SPXUSD"), ("DAX CFD (HistData)", "GRXEUR")):
        out[lab] = legs(D.load_hd(sym), st)
    L = [f"backtest/pre_fomc_vendor.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; long 24 h before each FOMC statement to 5 min "
         f"before, {COST * 1e4:.2f}bp", "", f"   {'series':<24}{'n':>5}{'mean %':>9}{'t':>7}{'tune':>9}{'t':>6}{'holdout':>9}{'t':>6}{'won':>6}"]
    halves = {}
    for lab, d in out.items():
        n, m, t = stats(d.r)
        k = int(n * 0.6)
        n1, m1, t1 = stats(d.r.iloc[:k])
        n2, m2, t2 = stats(d.r.iloc[k:])
        halves[lab] = (m1, m2)
        L.append(f"   {lab:<24}{n:>5}{m:>+9.3f}{t:>+7.2f}{m1:>+9.3f}{t1:>+6.2f}{m2:>+9.3f}{t2:>+6.2f}{np.mean(d.r > 0) * 100:>5.0f}%"
                 f"   {pd.Timestamp(d.st.iloc[0]):%Y-%m} .. {pd.Timestamp(d.st.iloc[-1]):%Y-%m}")
    j = out["NQ futures (CME)"].merge(out["NASDAQ CFD (HistData)"], on="st")
    c = float(np.corrcoef(j.r_x, j.r_y)[0, 1])
    L += ["", f"   NQ vs NASDAQ CFD on {len(j)} shared statements: correlation {c:.3f}; mean NQ {j.r_x.mean():+.3f}% vs CFD {j.r_y.mean():+.3f}%"]
    nqd = out["NQ futures (CME)"]
    yr = nqd.assign(y=pd.to_datetime(nqd.st).dt.year).groupby("y").r.agg(["count", "mean"])
    L.append("   NQ by year: " + ", ".join(f"{y} {r['mean']:+.2f}%" for y, r in yr.iterrows()))
    n, m, t = stats(nqd.r)
    v1 = m > 0 and t >= 2
    v2 = c >= 0.90
    sp = out["S&P CFD (HistData)"].r.mean()
    v3 = 0 < sp < out["NASDAQ CFD (HistData)"].r.mean()
    v4 = min(halves["NQ futures (CME)"]) > 0
    L += ["", "PREDICTIONS", f"  V1 NQ futures mean > 0, t >= 2 ({m:+.3f}%, t {t:+.2f}) -> {'RIGHT' if v1 else 'WRONG'}",
          f"  V2 NQ vs CFD correlation >= 0.90 ({c:.3f}) -> {'RIGHT' if v2 else 'WRONG'}",
          f"  V3 S&P positive and smaller ({sp:+.3f}%) -> {'RIGHT' if v3 else 'WRONG'}",
          f"  V4 both NQ halves positive -> {'RIGHT' if v4 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
