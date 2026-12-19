"""s149 - Does his push start right as a nearby SWEEP completes? (2026-12-11)

WHY  s146-s147: his edge lives inside the trade - fresh flow his way starts after the click, peaks ~90 s, fades by 3 min. Earlier
  sweep tests (s93-s98, s112) asked whether a sweep PREDICTS the side; this asks whether a sweep has JUST COMPLETED in the 10-60 s
  before his click (price ran past a recent high / low, then came back inside) with his side = back through (the reclaim).
DEFINITION  at second t: level = the high (low) of the N minutes ending 60 s before t (N = 5, 15); a SWEEP UP completed if in
  (t-60, t] the mid went >= 1 point above the high and at t is back at or below it; reclaim side = sell. Mirror for lows.
  The sweep's age = t minus the second of its extreme.
PARTS  A  share of his clicks with a completed sweep vs same-sitting controls (same second of the minute, +-2..20 min)
       B  of those, his side = the reclaim side, vs controls
       C  as a RULE on all 225 tick days (his sittings out): trade the reclaim 10-16 s after a sweep completes, +-7 race on the mid
REGISTERED (2026-12-11, before the run)
  W1 sweeps before his clicks are no more common than at controls (rank within +-10 points, p > 0.05)          (70%)
  W2 his side = reclaim side 50-75% when a sweep is there (s93's 7 of 7 was picked; here every sweep counts)    (60%)
  W3 the rule wins 48-53%                                                                                        (85%)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy import stats

from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid, T_END

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_sweep_start.txt"


def sweep(g, t, n):
    a = t - 60 - 60 * n
    if a < 0:
        return None
    ref = g[a:t - 60]
    w = g[t - 59:t + 1]
    if not (np.isfinite(ref).all() and np.isfinite(w).all()):
        return None
    hi, lo = ref.max(), ref.min()
    up = w.max() >= hi + 1 and g[t] <= hi
    dn = w.min() <= lo - 1 and g[t] >= lo
    if up and dn:
        return 0, 0
    if up:
        return -1, 59 - int(np.argmax(w))
    if dn:
        return 1, 59 - int(np.argmin(w))
    return 0, 0


def race(g, t, s):
    p = s * (g[t + 1:t + 601] - g[t])
    up, dn = np.flatnonzero(p >= 7), np.flatnonzero(p <= -7)
    if not len(up) and not len(dn):
        return np.nan
    return 1.0 if len(up) and (not len(dn) or up[0] < dn[0]) else 0.0


def main():
    out = []
    pr = lambda *a: (print(*a), out.append(" ".join(str(x) for x in a)))
    X, TK = trades(), ticks()
    X = X[(X.t >= 1800) & (X.t <= T_END - 700)]
    rng = np.random.default_rng(149)
    G = {}
    pr("backtest/his_sweep_start.py - completed sweep (run >= 1 pt past the N-minute high/low, back inside) in the 60 s before")
    for n in (5, 15):
        H, C = [], []
        for r in X.itertuples():
            v = TK.get(r.d)
            if v is None:
                continue
            g = G.setdefault(r.d, grid(v[0], v[1]))
            t = int(r.t)
            e = sweep(g, t, n)
            if e is None:
                continue
            H.append((e[0], e[0] == r.s if e[0] else None, e[1]))
            for m in rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False):
                ec = sweep(g, t + 60 * int(m), n)
                if ec is not None:
                    C.append((ec[0], ec[0] == r.s if ec[0] else None))
        hs = np.array([h[0] != 0 for h in H]); cs = np.array([c[0] != 0 for c in C])
        pr(f"\nN = {n} min")
        pr(f"  A  sweep completed before the click: his {hs.sum()} of {len(hs)} = {hs.mean() * 100:.0f}%  controls {cs.mean() * 100:.0f}%"
           f"  (binomial p {stats.binomtest(int(hs.sum()), len(hs), cs.mean()).pvalue:.2f})")
        hr = [h[1] for h in H if h[0]]; cr = [c[1] for c in C if c[0]]
        if hr:
            pr(f"  B  his side = reclaim: {sum(hr)} of {len(hr)} = {np.mean(hr) * 100:.0f}%  controls {np.mean(cr) * 100:.0f}%"
               f"  (p {stats.binomtest(int(sum(hr)), len(hr), np.mean(cr)).pvalue:.2f});"
               f" sweep age at his clicks {', '.join(str(h[2]) for h in H if h[0])} s")
    # rule
    clicks = {}
    for r in X.itertuples():
        clicks.setdefault(r.d, []).append(int(r.t))
    for n in (5, 15):
        res = []
        for d, v in TK.items():
            g = G.get(d)
            if g is None:
                g = G.setdefault(d, grid(v[0], v[1]))
            cl = clicks.get(d, [])
            last = -10**9
            for t in range(1800, T_END - 700):
                if t - last < 120 or any(abs(t - x) <= 1200 for x in cl):
                    continue
                e = sweep(g, t, n)
                if e and e[0] and 10 <= e[1] <= 16:
                    res.append(race(g, t, e[0]))
                    last = t
        x = np.array(res, float); x = x[np.isfinite(x)]
        pr(f"\nC  RULE N={n}: reclaim 10-16 s after the sweep's extreme, all tick days: {x.mean() * 100:.1f}% of {len(x)} races")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
