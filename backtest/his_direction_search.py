"""s153 - The rule search again, scored on DIRECTION ONLY - no fixed take-profit or stop (2026-12-12)

THE USER (2026-12-12): "can we just test directions, because taking profits hard-coded can also be the reason we think rules are
failing". Every rule test so far scored a +-7 race (a fixed target and stop). A rule that reads direction but not move size could
lose under a fixed bracket. Here the outcome is only the SIGN of the move (and its size in points) after 30 s / 90 s / 5 min.
SAME MOMENTS AND BUILDING BLOCKS as his_rule_search.py (cached), same day split, same exhaustive 0-1 condition search + 5 evolution
runs, objective = direction right (z, fired >= 300 on train), best of the top 100 on VALIDATION, read once on TEST. His clicks are
scored the same way for comparison. Points are on the mid; the round-trip cost is the median spread at those moments.
REGISTERED (2026-12-12, before the run)
  D1 his clicks are right on direction 70-90% at 90 s (the race said 86%)                                        (75%)
  D2 the selected rule's TEST direction is 48-54% at every horizon, its mean points his way under the spread       (85%)
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
from scipy import stats

import backtest.his_rule_search as R
from backtest.his_burst_phase import grid, T_END

LOG = R.ROOT / "logs" / "his_direction_search.txt"
HS = (30, 90, 300)


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    M, _ = pd.read_pickle(R.CACHE)
    X, TK = R.trades(), R.ticks()
    G, SP = {}, {}
    mv = {h: np.full(len(M), np.nan) for h in HS}
    spr = np.full(len(M), np.nan)
    key = {str(d)[:10]: d for d in TK}
    for day, idx in M.groupby("day").indices.items():
        d = key[day]
        ts, mid, sp = TK[d][0], TK[d][1], TK[d][2]
        g = G.setdefault(day, grid(ts, mid))
        sg = grid(ts, sp)
        t = M.t.to_numpy()[idx]
        for h in HS:
            mv[h][idx] = g[np.minimum(t + h, len(g) - 1)] - g[t]
        spr[idx] = sg[t]
    cost = float(np.nanmedian(spr))
    pr(f"backtest/his_direction_search.py - {len(M)} market moments, median spread {cost:.2f} points (round-trip cost)")
    # his clicks
    pr("\nHIS CLICKS, direction only (Exness mid):")
    for h in HS:
        r, p = [], []
        for x in X.itertuples():
            v = TK.get(x.d)
            if v is None or not (0 <= x.t <= T_END - h):
                continue
            g = G.get(str(x.d)[:10])
            if g is None:
                g = grid(v[0], v[1])
            m = x.s * (g[int(x.t) + h] - g[int(x.t)])
            if np.isfinite(m) and m != 0:
                r.append(m > 0)
                p.append(m)
        pr(f"  +{h:>3} s: right {np.mean(r) * 100:.0f}% of {len(r)}, mean {np.mean(p):+.1f} points his way")
    H = pd.DataFrame(columns=list(M.columns) + ["side"])
    for h in HS:
        M2 = M.copy()
        M2["lab"] = np.sign(np.nan_to_num(mv[h])).astype(int)
        sp = R.Space(M2, H)
        allr = {}
        nc, ncond = len(R.CALLS), len(R.VARS) * len(R.RANGES)
        for c in range(nc):
            for f in (-1, 1):
                for cs in [()] + [(j,) for j in range(ncond)]:
                    allr[(c, f, cs)] = sp.fitness((c, f, cs), "M")
        for seed in range(5):
            allr.update(R.evolve(sp, "M", 7000 + 100 * seed + h))
        top = sorted(allr, key=lambda r: -allr[r])[:100]
        best = max(top, key=lambda r: sp.fitness(r, "M", "val"))
        pr(f"\n=== DIRECTION AT +{h} s ({len(allr)} rules) ===")
        for s in ("train", "val", "test"):
            n, w, m, side = sp.market(best, s)
            msk = (M2.split == s).to_numpy()
            pts = side[m] * mv[h][msk][m]
            days = M2.day.to_numpy()[msk][m]
            dd = pd.Series(pts).groupby(days).mean()
            t = dd.mean() / (dd.std() / np.sqrt(len(dd))) if len(dd) > 2 else np.nan
            pr(f"  {s:<5}: right {w / max(n, 1) * 100:5.1f}% of {n:>6}  mean {np.mean(pts):+.2f} pts (day t {t:+.2f}) on {len(dd)} days"
               f"  -> after the {cost:.1f}-point spread {np.mean(pts) - cost:+.2f}")
        pr(f"  rule: {R.name(best)}")
        tw = []
        for r in top:
            n, w, _, _ = sp.market(r, "test")
            if n >= 100:
                tw.append(w / n)
        pr(f"  top 100 by train, on TEST: median right {np.median(tw) * 100:.1f}%, best {max(tw) * 100:.1f}%")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
