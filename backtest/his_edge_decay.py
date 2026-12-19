"""s141 - When does his edge die, and what happens in that window? (2026-12-11)

THE USER (2026-12-11): "take this window (+1.5 at 5 s, +7 at 60 s, gone by 5 min) and see after what time it is dead, why, and what
happened in that period and around it."
DATA  Exness tick mid on a 1-second grid (last value at or before), 09:30-19:30 New York; his clicks with ticks; same-sitting controls
  (his side, whole minutes +-2..20 away). Everything is measured in points HIS way.
PARTS
  A  the average path his way at 5 s .. 15 min, his vs controls, excess and t; the second the excess peaks; when it stops being
     significant (t < 2)
  B  per trade: the best point reached within 10 min (MFE), the second it was reached, and how much of it was given back by 5 and
     10 min - does the move REVERSE (a temporary push) or HOLD (information)?
  C  his pushes vs ANY push of the same size: every 30 s on all tick days, moments whose first 60 s went 5-10 points one way; the
     path from 60 s to 10 min in that direction. If his 60 s -> 10 min path equals the ordinary push's, his edge dies the way any
     1-minute push dies, and the only special thing is that he knew the push was coming.
  D  around the peak: activity (ticks per 10 s, relative to the 10 min before the click) from -60 s to +10 min; whether the peak
     sits at the last 30 min's high / low in his direction (within 2 points) more often than control peaks
REGISTERED (2026-12-11, before the run)
  D1 his excess peaks between 45 and 150 s and is no longer significant by 5 min                                            (70%)
  D2 his trades give back 30-70% of their 10-min best by the 10-min mark                                                    (60%)
  D3 after 60 s his path matches the ordinary 5-10 point push's within 1.5 points at every horizon to 10 min                (65%)
  D4 activity is above its pre-click level for the first 1-2 minutes and back to it by 5 min                                (55%)

RESULT (2026-12-11, logs/his_edge_decay.txt; 47 clicks with ticks, 916 controls)
  D1 RIGHT: the excess peaks at 96 s (+8.6 points); significant from 10 s to 90 s (t 2.4-3.9); t 1.7 at 2 min, gone by 3 min.
  D2 RIGHT: the 10-min best is a median 22 points at 427 s (a random walk dominates by then); 59% of it given back by 10 min.
  D3 WRONG - the one new fact: after 90 s HIS move REVERSES. His path falls from +7.9 (90 s) to +2.0 (4 min): 90 -> 180 s -4.0
     points (t -2.2 vs controls), 90 -> 240 s -5.9 (t -2.3); controls +0.2 / +1.0, and ORDINARY moves of the same size do NOT
     reverse (48,174 moments up >= 7 in 90 s: next 90 -> 240 s -0.12, 50% fall). Post hoc and borderline (t ~ -2, falls in only
     45-62% of trades - a minority of large reversals). It is mostly the trades that had NOT reached +7 by 90 s: they lose a further
     -8.2 points by 4 min; the ones that had, give back -3.0.
  D4 roughly right: activity only slightly above usual in the first 2 min (1.03-1.08 vs controls 0.96-0.97), back by 3 min - his push
     is not a burst of activity. The 10-min best sits at the last 30 min's high / low 9% vs controls 8% - no level stops it.
  READING: his move is a short push (about 90 s) that tends to give much of itself back - a temporary price push, not news-like
  information - which fits his habit of taking +7 within ~70 s. And when it has not worked by 90 s, it tends to go wrong further.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid, T_END

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_edge_decay.txt"
HZ = (5, 10, 15, 30, 45, 60, 90, 120, 180, 240, 300, 420, 600, 900)


def tick_rate(ts, t, lo=-60, hi=600, step=10):
    """ticks per 10 s in bins from t+lo to t+hi, divided by the mean rate over the 10 min before t."""
    base = (np.searchsorted(ts, t) - np.searchsorted(ts, t - 600)) / 60.0
    edges = np.arange(t + lo, t + hi + 1, step)
    c = np.diff(np.searchsorted(ts, edges))
    return c / base if base > 0 else None


def main():
    X, TK = trades(), ticks()
    rng = np.random.default_rng(141)
    X = X[(X.t >= 1800) & (X.t <= T_END - 960)]
    G = {}
    his, ctl, his_rate, ctl_rate, his_lvl, ctl_lvl = [], [], [], [], [], []
    for r in X.itertuples():
        v = TK.get(r.d)
        if v is None:
            continue
        if r.d not in G:
            G[r.d] = grid(v[0], v[1])
        g = G[r.d]
        for kind, tt in [("h", int(r.t))] + [("c", int(r.t) + 60 * int(m)) for m in
                                              rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False)]:
            if tt < 1800 or tt > T_END - 960 or not np.isfinite(g[tt]):
                continue
            path = r.s * (g[tt:tt + 901] - g[tt])
            if not np.isfinite(path).all():
                continue
            rec = dict(path=path)
            mfe_i = int(np.argmax(path[:601]))
            rec.update(mfe=path[mfe_i], t_mfe=mfe_i, at300=path[300], at600=path[600])
            hi30 = np.nanmax(g[tt - 1800:tt]) if r.s > 0 else np.nanmin(g[tt - 1800:tt])
            peak_px = g[tt + mfe_i]
            lvl = abs(peak_px - hi30) <= 2.0
            rt = tick_rate(v[0], tt)
            if kind == "h":
                his.append(rec); his_lvl.append(lvl)
                if rt is not None:
                    his_rate.append(rt)
            else:
                ctl.append(rec); ctl_lvl.append(lvl)
                if rt is not None:
                    ctl_rate.append(rt)
    out = [f"backtest/his_edge_decay.py - {len(his)} clicks with ticks and 15 min after, {len(ctl)} same-sitting controls", "",
           "A. THE AVERAGE PATH HIS WAY (points)", f"   {'after':>7}{'his':>8}{'controls':>10}{'excess':>9}{'t':>7}{'his way %':>11}"]
    H = np.array([h["path"] for h in his]); C = np.array([c["path"] for c in ctl])
    exc = []
    for s in HZ:
        a, b = H[:, s], C[:, s]
        t = stats.ttest_ind(a, b, equal_var=False).statistic
        exc.append((s, a.mean() - b.mean(), t))
        out.append(f"   {s:>6}s{a.mean():>+8.2f}{b.mean():>+10.2f}{a.mean() - b.mean():>+9.2f}{t:>7.1f}{(a > 0).mean() * 100:>10.0f}%")
    ex_full = H.mean(0) - C.mean(0)
    pk = int(np.argmax(ex_full))
    sig = [s for s, e, t in exc if t >= 2]
    out.append(f"   excess peaks at {pk} s ({ex_full[pk]:+.2f} points); last horizon with t >= 2: {max(sig) if sig else 'none'} s")
    M = pd.DataFrame([{k: h[k] for k in ("mfe", "t_mfe", "at300", "at600")} for h in his])
    MC = pd.DataFrame([{k: c[k] for k in ("mfe", "t_mfe", "at300", "at600")} for c in ctl])
    gb5 = (1 - M.at300 / M.mfe).clip(-1, 2); gb10 = (1 - M.at600 / M.mfe).clip(-1, 2)
    out += ["", "B. PER TRADE: the best point within 10 min and what was given back",
            f"   his: best {M.mfe.median():.1f} points (median), reached at {M.t_mfe.median():.0f} s (median; quartiles "
            f"{M.t_mfe.quantile(.25):.0f}-{M.t_mfe.quantile(.75):.0f} s)",
            f"        given back by 5 min {gb5.median() * 100:.0f}% (median), by 10 min {gb10.median() * 100:.0f}%; "
            f"still positive at 10 min in {(M.at600 > 0).mean() * 100:.0f}%",
            f"   controls: best {MC.mfe.median():.1f}, at {MC.t_mfe.median():.0f} s; positive at 10 min {(MC.at600 > 0).mean() * 100:.0f}%"]
    # C. ordinary pushes of the same size
    days = sorted(TK)
    P = []
    for d in days:
        v = TK[d]
        g = G.get(d)
        if g is None:
            g = grid(v[0], v[1])
        for t in range(1800, T_END - 960, 30):
            m = g[t + 60] - g[t]
            if np.isfinite(m) and 5 <= abs(m) <= 10:
                p = np.sign(m) * (g[t:t + 601] - g[t])
                if np.isfinite(p).all():
                    P.append(p)
    P = np.array(P)
    hs = H[(H[:, 60] >= 5) & (H[:, 60] <= 10)]
    out += ["", f"C. HIS PUSH vs ANY PUSH OF THE SAME SIZE (first 60 s went 5-10 points; his {len(hs)}, ordinary {len(P)})",
            f"   {'after':>7}{'his':>8}{'ordinary':>10}{'his - ord':>11}"]
    for s in (60, 90, 120, 180, 240, 300, 420, 600):
        out.append(f"   {s:>6}s{hs[:, s].mean():>+8.2f}{P[:, s].mean():>+10.2f}{hs[:, s].mean() - P[:, s].mean():>+11.2f}")
    out.append(f"   from 60 s to 10 min his pushes add {np.mean(hs[:, 600] - hs[:, 60]):+.2f}, ordinary pushes {np.mean(P[:, 600] - P[:, 60]):+.2f}")
    # D. activity and levels
    HR, CR = np.array(his_rate), np.array(ctl_rate)
    bins = np.arange(-60, 600, 10)
    out += ["", "D. ACTIVITY around his click (ticks per 10 s / the 10 min before; 1.0 = usual)",
            f"   {'window':>14}{'his':>7}{'controls':>10}"]
    for a, b in ((-60, 0), (0, 30), (30, 60), (60, 120), (120, 180), (180, 300), (300, 600)):
        k = (bins >= a) & (bins < b)
        out.append(f"   {f'{a}..{b} s':>14}{HR[:, k].mean():>7.2f}{CR[:, k].mean():>10.2f}")
    out += ["", f"   the 10-min best sits at the last 30 min's high (buys) / low (sells), within 2 points: his {np.mean(his_lvl) * 100:.0f}%,"
                f" controls {np.mean(ctl_lvl) * 100:.0f}%"]
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    sys.exit(main())
