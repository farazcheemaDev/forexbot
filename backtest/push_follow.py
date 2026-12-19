"""Don't predict the push - react to it: join a push once it is visible and exit the way he does (2026-12-19, his_strategy s221).

The user: "what if we don't predict the push, but after it happens we behave like he does on the kind of pushes he trades". Precedent:
copying HIS clicks 5-10 s late kept the edge (s107: +6.6 / +7.0 points). Question: do pushes that LOOK like his in their first b seconds
keep going without him?

Method (250 days of 2026, push_atlas 1-s Exness grids, 04:05-16:00 New York). A trigger at second k: the mid moved >= T points over the
last b seconds (b 5 / 10 / 15), first trigger only, then 60 s dead time. Entry 1 s later (k+1) in the move's direction; exit at +7 his way
or after 90 s (his style; no stop), cost = half the spread at entry + half at exit (the real Exness spread). Also the +-7 race (10 min).
Context filters known at k (his kind): the minute BEFORE the push (quiet / against / with), the 5-min wiggle inside his band, his hours.
Yardstick: his own 70 clicks entered b seconds late with the same exit and cost (so his pushes, joined as late as we can see them).
Halves Jan-Jun / Jul-Dec must agree.

Predictions (registered before the run): R1 plain triggers win the race 48-53% and lose about the spread per trade on both halves;
R2 his own pushes entered 5-10 s late stay clearly positive (> +3 points a trade); R3 no context filter makes look-alike pushes positive
after cost on both halves.

RESULT (2026-12-19, 250 days, 1,610,715 trigger trades, 69 clicks; logs/push_follow.txt):
  * Every visible push joined 1 s later: race 48.6-49.7% on both halves, -2.1 .. -3.3 points a trade (about the spread) in all 12
    trigger sizes (2-6 points in 5 / 10 / 15 s).
  * His kind (minute before quiet / against / with, mid wiggle, his hours): 0 of 192 cells positive after cost on both halves; the best
    -1.9 .. -2.6 points, races 48.6-50.6%.
  * HIS pushes joined as late: +3.01 points a trade at 5 s (race 78%), +2.59 at 10 s (75%), +0.5..+1.4 at 15-30 s.
  So once a push is visible, his keep going and look-alikes do not: the difference is not in how the push starts.
  Predictions: R1 right; R2 half (5 s +3.0, 10 s +2.6 - positive but under +3); R3 right.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault("HIS_TICKS_EXT", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA = ROOT / "strategy_analysis" / "data" / "push_atlas"
LOG = ROOT / "logs" / "push_follow.txt"
BS, TS = (5, 10, 15), (2.0, 3.0, 4.0, 6.0)
TGT, HOLD, RW = 7.0, 90, 600


def exits(g, sp, e, s):
    """his-style exit from entry index e, side s: +7 or 90 s. Returns (points net of cost, race win 1/0/nan)"""
    n = len(g)
    if e + RW >= n or np.isnan(g[e]):
        return np.nan, np.nan
    p = s * (g[e + 1:e + HOLD + 1] - g[e])
    hit = np.flatnonzero(p >= TGT)
    j = hit[0] if len(hit) else HOLD - 1
    pts = (TGT if len(hit) else p[-1]) - 0.5 * (sp[e] + sp[e + 1 + j])
    q = s * (g[e + 1:e + RW + 1] - g[e])
    up, dn = np.flatnonzero(q >= 7), np.flatnonzero(q <= -7)
    race = np.nan if not len(up) and not len(dn) else float(len(up) > 0 and (not len(dn) or up[0] < dn[0]))
    return pts, race


def main():
    from scipy import stats
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    files = sorted(DATA.glob("2026-*.npz"))
    from backtest.his_decompose import trades
    T = trades()
    T["day"] = pd.to_datetime(T.d).dt.strftime("%Y-%m-%d")
    his_k = {d: [(int(np.floor(5.5 * 3600 + r.t)) - 1, r.s) for r in T[T.day == d].itertuples()] for d in T.day.unique()}
    rows, hisr = [], []
    for f in files:
        z = np.load(f)
        g, sp = z["nq_mid"], z["nq_spr"].astype(float)
        day = f.stem
        h2 = day >= "2026-07-01"
        ad = np.abs(np.r_[0, np.diff(g)])
        tv = np.convolve(np.nan_to_num(ad), np.ones(300), "full")[:len(g)]
        for b in BS:
            m = np.full(len(g), np.nan)
            m[b:] = g[b:] - g[:-b]
            for thr in TS:
                trig = np.flatnonzero(np.abs(m) >= thr)
                trig = trig[(trig > 300 + b + 60) & (trig < len(g) - RW - 3)]
                last = -10**9
                for k in trig:
                    if k - last < 60:
                        continue
                    last = k
                    s = np.sign(m[k])
                    pts, race = exits(g, sp, k + 1, s)
                    if np.isnan(pts):
                        continue
                    pre = s * (g[k - b] - g[k - b - 60])          # the minute before the push started, his way
                    rows.append((day, h2, b, thr, pts, race, pre, tv[k - b], (k + 1) // 3600 + 4))
        for k, s in his_k.get(day, []):
            for b in (0, 2, 5, 10, 15, 20, 30):
                if 300 < k + b + 1 < len(g) - RW - 3:
                    pts, race = exits(g, sp, k + b + 1, s)
                    mv = s * (g[k + b] - g[k]) if b else 0.0
                    hisr.append((day, h2, b, pts, race, mv))
    R = pd.DataFrame(rows, columns=["day", "h2", "b", "thr", "pts", "race", "pre", "tv", "hr"])
    Hr = pd.DataFrame(hisr, columns=["day", "h2", "b", "pts", "race", "mv"])
    pr(f"days {len(files)}; trigger trades {len(R):,}; his clicks {Hr[Hr.b == 0].shape[0]}")

    pr("\nYARDSTICK - HIS OWN pushes joined late (enter b s after his click +1 s, exit +7 or 90 s, real spread)")
    pr("   delay   points/trade (net)   race won   his push already moved by then   n")
    for b, g_ in Hr.groupby("b"):
        pr(f"   {b:>3} s    {g_.pts.mean():+6.2f}              {g_.race.mean() * 100:5.1f}%     {g_.mv.mean():+5.2f}                           {len(g_)}")

    pr("\nA. EVERY VISIBLE PUSH joined 1 s later (first trigger, 60 s apart): net points / race, H1 | H2")
    for (b, thr), g_ in R.groupby(["b", "thr"]):
        a, c = g_[~g_.h2], g_[g_.h2]
        pr(f"   moved >= {thr:.0f} pts in {b:>2} s   H1 {a.pts.mean():+5.2f} pts, race {a.race.mean() * 100:4.1f}% (n {len(a):>6,})   |   "
           f"H2 {c.pts.mean():+5.2f}, {c.race.mean() * 100:4.1f}% (n {len(c):>6,})")

    # his kind: from his own clicks, the minute before his click and the wiggle band (cf. s217/s218), and his hours
    pr("\nB. LOOK-ALIKES OF HIS KIND (context known at the trigger), best cells must hold on both halves")
    lo, hi = np.nanpercentile(R.tv, [20, 80])
    hours = {5, 6, 8, 9, 10, 11, 12, 13, 14, 15}
    best = []
    for (b, thr), g_ in R.groupby(["b", "thr"]):
        for prenm, pm in (("any minute before", np.ones(len(g_), bool)), ("minute before against", g_.pre.to_numpy() <= -2),
                          ("minute before quiet", np.abs(g_.pre.to_numpy()) < 2), ("minute before with", g_.pre.to_numpy() >= 2)):
            for bandnm, bm in (("any wiggle", np.ones(len(g_), bool)), ("mid wiggle", ((g_.tv >= lo) & (g_.tv <= hi)).to_numpy())):
                for hnm, hm in (("any hour", np.ones(len(g_), bool)), ("his hours", g_.hr.isin(hours).to_numpy())):
                    sel = g_[pm & bm & hm]
                    a, c = sel[~sel.h2], sel[sel.h2]
                    if len(a) < 200 or len(c) < 200:
                        continue
                    best.append((min(a.pts.mean(), c.pts.mean()), b, thr, prenm, bandnm, hnm, a.pts.mean(), c.pts.mean(),
                                 a.race.mean(), c.race.mean(), len(a), len(c)))
    best.sort(key=lambda z: -z[0])
    pr(f"   cells tried {len(best)}; the 10 best by their WEAKER half:")
    for z in best[:10]:
        pr(f"   >= {z[2]:.0f} in {z[1]:>2} s, {z[3]}, {z[4]}, {z[5]}: H1 {z[6]:+5.2f} ({z[8] * 100:4.1f}%, n {z[10]:,}) | H2 {z[7]:+5.2f} ({z[9] * 100:4.1f}%, n {z[11]:,})")
    pos = sum(1 for z in best if z[0] > 0)
    pr(f"   cells positive after cost on BOTH halves: {pos} of {len(best)}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
