"""s148 - Council items #4 (event time) and #3 (his setups as clusters), done with honest checks (2026-12-11)

#4 EVENT TIME  At each moment: the last 3-minute extreme (the more recent of the last 180 s high and low), its AGE in seconds and its
   type. Reading: FADE the extreme (sell after a recent high, buy after a recent low), split by age (0-10, 10-30, 30-60, 60-180 s).
   His agreement vs same-sitting controls; each age bin as a rule every 30 s on all tick days (+-7 race on the mid).
#3 SETUPS      His 60-s pre-click paths (Exness mid, minus the price at the click, divided by their own std), flipped so the 60-s
   move is UP, so a buy-the-dip and a sell-the-rip share a shape; his side becomes FOLLOW (+1, with the 60-s move) or FADE (-1).
   k-means with k = 2..5. Honest check: LEAVE-ONE-OUT - for each of his trades, cluster the others, put the held-out trade in its
   nearest cluster and predict FOLLOW / FADE by that cluster's majority; the share right. A cluster that is real predicts the
   held-out trade; a cluster made by overfitting predicts 50%. The best k is then run as a rule every 30 s on all tick days.
REGISTERED (2026-12-11, before the run)
  E1 no fade-by-age bin agrees with him beyond controls at p < 0.05, rules 47-53%                          (75%)
  E2 leave-one-out accuracy of the setups 40-62% for every k                                             (75%)
  E3 the best-k setup rule wins 47-53% of races on 225 days                                              (85%)

RESULT (2026-12-11, logs/his_event_clusters.txt; 47 clicks, 940 same-sitting controls)
  #4: fading the last 3-min extreme, by its age: 0-9 s 62% (controls 48%, p 0.41), 10-29 s 62% (49%, p 0.50), 30-59 s 10% (1 of
      10; controls 45%, raw p 0.03, Holm over 4 bins ~0.12), 60-180 s 50% (41%, p 0.61). The one odd bin says he FOLLOWS a move whose
      extreme is 30-59 s old (= s144's repeats re-joining ~34 s after the peak), on 10 trades. His extremes are no younger or older
      than controls' (median 35 vs 31 s, p 1.00). As rules on 225 days every bin wins 49.4-50.6% (following = the complement).
      E1 right in substance (raw 0.03, not after correction).
  #3: he followed the 60-s move 45%. In-sample clusters look pure (up to 71%, one 100% cluster of 1 trade) - leave-one-out they
      predict 45% / 34% / 49% / 51% for k = 2-5 (k=3 BELOW chance, p 0.04: the leave-one-out base-rate artifact, s3 trap). The setup
      rule wins 50.2% of 202,499 races. E2 wrong at k=3 (artifact direction), E3 right. The clusters are made by overfitting, as the
      council's reviewers said.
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
LOG = ROOT / "logs" / "his_event_clusters.txt"
BINS = ((0, 10), (10, 30), (30, 60), (60, 181))


def extreme(g, t):
    w = g[t - 180:t + 1]
    if not np.isfinite(w).all():
        return None
    ih, il = int(np.argmax(w)), int(np.argmin(w))
    if ih >= il:
        return 180 - ih, -1                      # last extreme was a HIGH -> fade = sell
    return 180 - il, 1                           # a LOW -> fade = buy


def shape(g, t):
    w = g[t - 60:t + 1]
    if not np.isfinite(w).all():
        return None
    p = w - w[-1]
    d = np.sign(w[-1] - w[0]) or 1.0
    sd = p.std()
    if sd == 0:
        return None
    return (d * p / sd)[::2], int(d)             # every 2nd second, 31 points


def kmeans(Z, k, rng, it=60):
    C = Z[rng.choice(len(Z), k, replace=False)]
    for _ in range(it):
        lab = np.argmin(((Z[:, None, :] - C[None]) ** 2).sum(2), 1)
        C = np.array([Z[lab == j].mean(0) if np.any(lab == j) else C[j] for j in range(k)])
    return C, lab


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
    rng = np.random.default_rng(148)
    X = X[(X.t >= 1800) & (X.t <= T_END - 700)]
    G = {}
    H, C, SH = [], [], []
    for r in X.itertuples():
        v = TK.get(r.d)
        if v is None:
            continue
        g = G.setdefault(r.d, grid(v[0], v[1]))
        t = int(r.t)
        e = extreme(g, t)
        sh = shape(g, t)
        if e is None or sh is None:
            continue
        H.append(dict(age=e[0], fade=e[1], side=r.s))
        SH.append((sh[0], r.s * sh[1]))           # +1 = he followed the 60-s move
        for m in rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False):
            ec = extreme(g, t + 60 * int(m))
            if ec:
                C.append(dict(age=ec[0], fade=ec[1], side=r.s))
    H, C = pd.DataFrame(H), pd.DataFrame(C)
    pr(f"backtest/his_event_clusters.py - {len(H)} clicks with ticks, {len(C)} same-sitting controls")
    pr("\n#4 EVENT TIME: fade the last 3-min extreme, by its age")
    pr(f"   {'age of extreme':>15}{'his':>16}{'controls':>10}{'p':>7}")
    for a, b in BINS:
        h, c = H[H.age.between(a, b - 1)], C[C.age.between(a, b - 1)]
        ag = int((h.fade == h.side).sum())
        cr = (c.fade == c.side).mean() if len(c) else 0.5
        p = stats.binomtest(ag, len(h), cr).pvalue if len(h) else 1.0
        pr(f"   {f'{a}-{b - 1} s':>15}{ag:>6} of {len(h):<3}={ag / max(len(h), 1) * 100:4.0f}%{cr * 100:>9.0f}%{p:>7.2f}")
    pr(f"   his median age of the last extreme {H.age.median():.0f} s, controls {C.age.median():.0f} s "
       f"(Mann-Whitney p {stats.mannwhitneyu(H.age, C.age).pvalue:.2f})")
    # #3 clusters with leave-one-out
    Z = np.array([s[0] for s in SH]); y = np.array([s[1] for s in SH])
    pr(f"\n#3 SETUPS: {len(Z)} pre-click shapes; he FOLLOWED the 60-s move in {np.mean(y > 0) * 100:.0f}%")
    best = (None, -1)
    for k in (2, 3, 4, 5):
        right = []
        for i in range(len(Z)):
            msk = np.arange(len(Z)) != i
            Cc, lab = kmeans(Z[msk], k, np.random.default_rng(i))
            j = int(np.argmin(((Cc - Z[i]) ** 2).sum(1)))
            yy = y[msk][lab == j]
            pred = 1 if (yy > 0).mean() >= 0.5 else -1
            right.append(pred == y[i])
        acc = np.mean(right)
        Cfull, labf = kmeans(Z, k, np.random.default_rng(0))
        sizes = [int((labf == j).sum()) for j in range(k)]
        purity = [max(np.mean(y[labf == j] > 0), np.mean(y[labf == j] < 0)) for j in range(k) if np.any(labf == j)]
        pr(f"   k={k}: in-sample cluster purity {', '.join(f'{p * 100:.0f}%' for p in purity)} (sizes {sizes});"
           f" LEAVE-ONE-OUT right {acc * 100:.0f}% (binomial p {stats.binomtest(int(sum(right)), len(right), 0.5).pvalue:.2f})")
        if acc > best[1]:
            best = (k, acc, Cfull, np.array([1 if np.mean(y[labf == j] > 0) >= 0.5 else -1 for j in range(k)]))
    # rules on all tick days
    k, acc, Cb, rule = best
    clicks = {}
    for r in X.itertuples():
        clicks.setdefault(pd.Timestamp(r.d).normalize(), []).append(int(r.t))
    R4 = {b: [] for b in BINS}
    R3 = []
    for d, v in TK.items():
        g = G.get(d)
        if g is None:
            g = grid(v[0], v[1])
        cl = clicks.get(pd.Timestamp(d).normalize(), [])
        for t in range(1800, T_END - 700, 30):
            if any(abs(t - x) <= 1200 for x in cl):
                continue
            e = extreme(g, t)
            if e:
                for a, b in BINS:
                    if a <= e[0] < b:
                        R4[(a, b)].append(race(g, t, e[1]))
            sh = shape(g, t)
            if sh is not None:
                j = int(np.argmin(((Cb - sh[0]) ** 2).sum(1)))
                R3.append(race(g, t, int(rule[j] * sh[1])))
    pr("\nRULES every 30 s on all tick days (his sittings out): +-7 race on the mid")
    for (a, b), v in R4.items():
        x = np.array(v, float); x = x[np.isfinite(x)]
        pr(f"   fade the extreme, age {a}-{b - 1} s: {x.mean() * 100:.1f}% of {len(x)}")
    x = np.array(R3, float); x = x[np.isfinite(x)]
    pr(f"   his setups (k={k}, nearest-shape rule): {x.mean() * 100:.1f}% of {len(x)}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
