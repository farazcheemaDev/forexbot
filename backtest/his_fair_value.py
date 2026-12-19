"""THE PRO'S 'FAIR VALUE' SCREEN: futures rich / cheap against the cash market, and the big stocks ahead of the index (2026-11-27)

THE USER (2026-11-27): "keep looking, try something else". Index-futures desks watch the PREMIUM - the futures price against the cash index
it must converge to - and index arbitrage programs close a gap within about a minute, his horizon. Never tested at his clicks (SMT / ES lead /
cross-market leads were MOVES, not this LEVEL; s106 found no market leading at any lag). Two readings, on data already on disk for his 31
statement windows (22 min before to 20 min after each click):
  B  BASIS  dev = log(NQ mid) - log(QQQ last lit print) minus its own mean over the 10 minutes before (prior seconds only), in NQ points.
            Futures cheap (dev < 0) -> BUY, rich -> SELL (arbitrage pulls the futures back).
  C  COMPONENTS AHEAD  the 8 mega-caps' equal-weight log move over the last 60 s minus QQQ's, in NQ points: components up more -> BUY.
DATA  NQ bbo-1s mid (nq_bbo1s.pkl); QQQ and AAPL MSFT NVDA AMZN GOOGL META AVGO TSLA lit Nasdaq prints (nasdaq_basic_trades.pkl, the
      FINRA reporting facilities 82 / 83 left out), each marked as of the second (last print at or before it).
MEASURES  A: his side vs each rule at his 46 clicks (binomial, Holm over 2); B: each rule at every 15th second of the windows (>= 60 s from
      any click), |signal| >= 1 point, the +-7 race on the NQ mid within 10 minutes, one-sided, against 50%.

REGISTERED BEFORE THE FIRST RUN (2026-11-27)
  F1  His side agrees with each rule 35-65% of the clicks it calls; neither survives Holm at 0.05. (80%)
  F2  Each rule wins 45-56% of races at the window moments. (80%)

RESULT (2026-11-27, logs/his_fair_value.txt) - THE FAIR-VALUE SCREEN IS NOT HIS SIDE. F1, F2 right. Basis (futures cheap -> buy): his side
  agrees 6 of 11; components ahead: 23 of 36 (64%, p 0.13, Holm 0.27). As rules: 50.8% of 924 and 51.9% of 2,996 races. POST HOC sweep
  (scratch, look-backs 30 / 60 / 120 s x gaps 1 / 2 / 3 / 5 points): the rule stays at 49.3-51.9% and his agreement 36-64% with no rise as
  the gap grows - the 64% is the best of 12 cells, not a dose-response.

    python -m backtest.his_fair_value
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_fair_value.txt"
MEGA = ("AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "AVGO", "TSLA")
DARK = (82, 83)


def on_grid(s: pd.Series, grid: pd.DatetimeIndex) -> np.ndarray:
    s = s[~s.index.duplicated(keep="last")].sort_index()
    i = np.searchsorted(s.index.values, grid.values, "right") - 1
    v = np.where(i >= 0, s.values[np.clip(i, 0, None)], np.nan)
    return v.astype(float)


def race(mid: np.ndarray, i: int, s: int, k=7.0, W=600):
    seg = s * (mid[i + 1:i + 1 + W] - mid[i])
    seg = seg[np.isfinite(seg)]
    up, dn = np.flatnonzero(seg >= k), np.flatnonzero(seg <= -k)
    if not len(up) and not len(dn):
        return None
    if not len(dn):
        return 1
    if not len(up):
        return 0
    return int(up[0] < dn[0])


def signals(nq, qqq, mega):
    n = len(nq)
    dev = np.log(nq) - np.log(qqq)
    base = pd.Series(dev).rolling(600, min_periods=300).mean().shift(1).to_numpy()
    B = (dev - base) * nq
    if mega is not None:
        lg = np.log(mega)
        lq = np.log(qqq)
        C = ((lg - np.r_[np.full(60, np.nan), lg[:-60]]) - (lq - np.r_[np.full(60, np.nan), lq[:-60]])) * nq
    else:
        C = np.full(n, np.nan)
    return B, C


def main():
    from scipy.stats import binomtest
    import backtest.his_tape as TP
    x = TP.entries()
    nqd = pickle.loads((DATA / "nq_bbo1s.pkl").read_bytes())
    tr = pickle.loads((DATA / "nasdaq_basic_trades.pkl").read_bytes())
    agree = {"B basis": [], "C components ahead": []}
    races = {"B basis": [], "C components ahead": []}
    nwin = 0
    for key, s in nqd.items():
        a, b = pd.Timestamp(key[0]), pd.Timestamp(key[1])
        T = tr.get(key)
        if T is None:
            continue
        grid = pd.date_range(a, b, freq="1s")
        nq = on_grid(s, grid)
        lit = T[~T.pub.isin(DARK)]
        sec = pd.to_datetime(lit.ns.to_numpy())
        px = {}
        for sym in ("QQQ",) + MEGA:
            m = (lit.sym == sym).to_numpy()
            if m.any():
                px[sym] = on_grid(pd.Series(lit.px.to_numpy()[m], index=sec[m]), grid)
        if "QQQ" not in px:
            continue
        mega = None
        if all(k in px for k in MEGA):
            lg = np.stack([np.log(px[k]) for k in MEGA])
            mega = np.exp(np.nanmean(lg - np.nanmedian(lg, axis=1, keepdims=True), axis=0))
        B, C = signals(nq, px["QQQ"], mega)
        nwin += 1
        cl = x[(x.utc >= a) & (x.utc <= b)]
        ci = [int((pd.Timestamp(r.utc) - a).total_seconds()) for r in cl.itertuples()]
        for r, i in zip(cl.itertuples(), ci):
            for lab, sig, sgn in (("B basis", B, -1), ("C components ahead", C, 1)):
                v = sig[i - 1] if i >= 1 else np.nan                 # the second before his click
                if np.isfinite(v) and abs(v) >= 1.0:
                    agree[lab].append(int(sgn * np.sign(v) == r.s))
        for i in range(600, len(grid) - 1, 15):
            if ci and min(abs(i - c) for c in ci) < 60:
                continue
            for lab, sig, sgn in (("B basis", B, -1), ("C components ahead", C, 1)):
                v = sig[i]
                if np.isfinite(v) and abs(v) >= 1.0:
                    w = race(nq, i, int(sgn * np.sign(v)))
                    if w is not None:
                        races[lab].append(w)
    L = [f"backtest/his_fair_value.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; {nwin} windows with NQ and QQQ", "",
         "A. HIS SIDE vs THE SCREEN (the second before his click, |signal| >= 1 NQ point)"]
    ps = {k: (binomtest(sum(v), len(v), 0.5).pvalue if v else 1.0) for k, v in agree.items()}
    holm = {k: min(1.0, p * (2 - r)) for r, (k, p) in enumerate(sorted(ps.items(), key=lambda z: z[1]))}
    for k, v in agree.items():
        L.append(f"   {k:<20} calls {len(v):>3}  his side agrees {sum(v):>3} ({(np.mean(v) * 100 if v else 0):5.1f}%)  p {ps[k]:.3f}  Holm {holm[k]:.3f}")
    L += ["", "B. THE SCREEN AS A RULE at every 15th second of the windows (>= 60 s from his clicks), +-7 race on NQ, 10 min"]
    for k, v in races.items():
        L.append(f"   {k:<20} n {len(v):>5}  won {(np.mean(v) * 100 if v else 0):5.1f}%")
    f1 = all((not v) or 0.35 <= np.mean(v) <= 0.65 for v in agree.values()) and all(h >= 0.05 for h in holm.values())
    f2 = all(0.45 <= np.mean(v) <= 0.56 for v in races.values() if v)
    L += ["", "PREDICTIONS", f"  F1 his side 35-65%, none Holm < 0.05 -> {'RIGHT' if f1 else 'WRONG'}",
          f"  F2 each rule 45-56% of races -> {'RIGHT' if f2 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
