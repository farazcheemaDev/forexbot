"""HOW PRICE BEHAVES AT THE LEVEL BEFORE HIS CLICKS: does the behaviour tell hold or break, and does he follow it? (2026-12-14)

THE USER (2026-12-14): "check how price behaves at the level before his clicks" (after s198: he trades AT levels, both ways).
LEVEL  the nearest extreme of the last 60 minutes (the high if price sits in the top half of that range, else the low). A moment is
       'at the level' if it sits in the outer quarter of the range (place >= 0.75 or <= 0.25).
HIS CHOICE  BREAK = his side goes through the level (buy at the high, sell at the low); HOLD = against it.
BEHAVIOUR IN THE LAST 120 s (Exness USTECm tick mid, the 1-s grid):
  touches     separate visits within 2 points of the level (a visit ends after 10 s away)
  near_s      seconds spent within 3 points of the level
  dist        how far price is from the level now (points)
  poke        price went beyond the old level in the last 30 s (made a new 60-min extreme)
  failed      it poked and is now back inside by >= 2 points
  push30      move toward the level over the last 30 s (points)
  lows_rise   the last 60 s' pullback low vs the 60 s before, toward the level (rising lows into a high = pressure building)
  pace        ticks in the last 30 s vs the 10 minutes before
TEST   (1) at his clicks: does any behaviour differ between his BREAK and HOLD trades (Mann-Whitney, Holm over 8)?
       (2) at every at-the-level moment of his sittings (every 15 s, +-20 min, >= 60 s from a click): does the behaviour predict whether
           the level breaks or holds (the +-7 race: break = price goes 7 through first)? Each feature's textbook call, and a logistic
           model fitted on half the days and read on the other half.
       (3) does that model's call agree with HIS choice at his clicks?
REGISTERED (2026-12-14, before the run)
  B1 no feature separates his BREAK and HOLD trades after Holm (80%)
  B2 no feature, and not the model, calls hold / break better than 55% on the held-out days (80%)
  B3 the model agrees with his choice 40-60% (80%)
RESULT (2026-12-14, logs/his_level_behaviour.txt) - B1, B2, B3 RIGHT. 44 of 70 clicks were at a level; he went through it 20 times,
  against it 24 (race wins 91%). Before his BREAK trades price sat ON the level (0.3 points away, had poked through in the last 30 s,
  pushing +2.3 points); before his HOLD trades it was already 14 points back from the level and moving away (-1.5): raw p 0.04-0.05,
  Holm 0.30 - he goes with the last half-minute's push. At 5,530 at-the-level moments of his sittings the level broke 52.4%; every
  textbook behaviour calls hold / break 45-54%, the 8-feature model 50.0% on unseen days, and it agrees with his choice 52%.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from backtest.his_china import path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_level_behaviour.txt"
FEATS = ["touches", "near_s", "dist", "poke", "failed", "push30", "lows_rise", "pace"]
TEXTBOOK = {"touches": 1, "near_s": 1, "dist": -1, "poke": 1, "failed": -1, "push30": 1, "lows_rise": 1, "pace": 1}   # + = favours BREAK


def grid(t, m):
    s = np.arange(int(np.floor(t[0])) + 1, int(np.ceil(t[-1])))
    i = np.searchsorted(t, s, "right") - 1
    return s, m[np.clip(i, 0, None)], np.bincount(np.searchsorted(s, t, "left").clip(0, len(s) - 1), minlength=len(s))


def feats(s, g, cnt, c):
    """Behaviour at second c (index into the grid by value)."""
    k = np.searchsorted(s, c)
    if k < 3600 or k + 1 > len(s):
        return None
    past = g[k - 3600:k + 1]
    hi, lo, now = past[:-120].max(), past[:-120].min(), past[-1]          # the level as it stood before the last 120 s
    rng = max(past.max(), hi) - min(past.min(), lo)
    hi60, lo60 = past.max(), past.min()
    if hi60 - lo60 < 5:
        return None
    place = (now - lo60) / (hi60 - lo60)
    if 0.25 < place < 0.75:
        return None
    d = 1 if place >= 0.75 else -1                                         # +1 = at the high, -1 = at the low
    L = hi if d == 1 else lo
    w = past[-121:]
    rel = d * (w - L)                                                      # <= 0 inside the old level, > 0 beyond it
    near = rel >= -2
    vis, away = 0, 99
    for v in near:
        if v:
            if away >= 10:
                vis += 1
            away = 0
        else:
            away += 1
    poke = float((rel[-31:] > 0).any())
    a, b = past[-121:-61], past[-61:]
    lows = (b.min() - a.min()) if d == 1 else (a.max() - b.max())
    return dict(d=d, touches=vis, near_s=float((rel >= -3).sum()), dist=float(-rel[-1]), poke=poke,
                failed=float(poke and rel[-1] <= -2), push30=float(d * (w[-1] - w[-31])), lows_rise=float(lows),
                pace=float(cnt[k - 30:k + 1].sum() / max(cnt[k - 630:k - 30].sum() / 20, 1e-9)), _rng=rng)


def race(s, g, c, K=7.0):
    k = np.searchsorted(s, c)
    seg = g[k + 1:k + 601] - g[k]
    up, dn = np.flatnonzero(seg >= K), np.flatnonzero(seg <= -K)
    if not len(up) and not len(dn):
        return 0
    return 1 if (len(up) and (not len(dn) or up[0] < dn[0])) else -1


def holm(ps):
    ps = np.asarray(ps, float)
    o = np.argsort(ps)
    hp = np.empty_like(ps)
    run = 0.0
    for k, i in enumerate(o):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        hp[i] = run
    return hp


def main():
    import MetaTrader5 as mt5
    from scipy.stats import mannwhitneyu
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from backtest.his_decompose import trades
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    X = trades()
    X["utc"] = pd.to_datetime(X.utc)
    X = X[X.utc >= "2026-01-01"].sort_values("utc").reset_index(drop=True)
    allu = X.utc.to_numpy()
    assert mt5.initialize(), mt5.last_error()
    H, C = [], []
    try:
        for x in X.itertuples():
            u = pd.Timestamp(x.utc)
            P = path(mt5, "USTECm", u, 3600 + 1300, 2000)
            if P is None:
                continue
            s, g, cnt = grid(*P)
            f = feats(s, g, cnt, 0)
            if f is not None:
                f["brk"] = int(x.s == f["d"])
                f["won"] = race(s, g, 0) == x.s
                f["day"] = str(u.date())
                H.append(f)
            for c in range(-1200, 1201, 15):
                if abs(c) < 60 or np.min(np.abs((allu - np.datetime64(u + pd.Timedelta(seconds=c))) / np.timedelta64(1, "s"))) < 60:
                    continue
                f = feats(s, g, cnt, c)
                if f is None:
                    continue
                r = race(s, g, c)
                if r == 0:
                    continue
                f["brk"] = int(r == f["d"])
                f["day"] = str(u.date())
                C.append(f)
    finally:
        mt5.shutdown()
    H, C = pd.DataFrame(H), pd.DataFrame(C).drop_duplicates(subset=FEATS + ["day"])
    pr(f"backtest/his_level_behaviour.py - {len(H)} of his 2026 clicks were AT a level (outer quarter of the last 60-min range); "
       f"he went through it (BREAK) {H.brk.sum()} times, against it (HOLD) {(1 - H.brk).sum()}; his race wins {H.won.mean():.0%}")
    pr(f"  {len(C):,} at-the-level moments of his sittings: the level broke (7 through first) {C.brk.mean():.1%}")
    pr(f"\n  (1) behaviour before his BREAK vs his HOLD trades (median)        | (2) at all moments: the textbook call wins (break vs hold)")
    ps = []
    for k in FEATS:
        a, b = H.loc[H.brk == 1, k], H.loc[H.brk == 0, k]
        p = mannwhitneyu(a, b).pvalue if len(a) > 3 and len(b) > 3 else np.nan
        ps.append(p)
        med = C[k].median()
        call = np.where(TEXTBOOK[k] * (C[k] - med) > 0, 1, np.where(TEXTBOOK[k] * (C[k] - med) < 0, 0, -1))
        ok = call >= 0
        acc = (call[ok] == C.brk.to_numpy()[ok]).mean()
        pr(f"   {k:<10} break {a.median():7.2f}  hold {b.median():7.2f}  p {p:.2f}           | {acc:.1%} of {ok.sum():,}")
    hp = holm(ps)
    pr(f"   Holm (1): {', '.join(f'{k} {v:.2f}' for k, v in zip(FEATS, hp))}")
    days = np.array(sorted(C.day.unique()))
    rng = np.random.default_rng(1)
    accs, agree = [], []
    for rep in range(20):
        A = set(rng.choice(days, len(days) // 2, replace=False))
        tr, te = C[C.day.isin(A)], C[~C.day.isin(A)]
        sc = StandardScaler().fit(tr[FEATS])
        m = LogisticRegression(max_iter=1000).fit(sc.transform(tr[FEATS]), tr.brk)
        accs.append((m.predict(sc.transform(te[FEATS])) == te.brk).mean())
    sc = StandardScaler().fit(C[FEATS])
    m = LogisticRegression(max_iter=1000).fit(sc.transform(C[FEATS]), C.brk)
    ph = m.predict(sc.transform(H[FEATS]))
    agree = (ph == H.brk).mean()
    base = max(C.brk.mean(), 1 - C.brk.mean())
    pr(f"\n  model on all 8 behaviours, fitted on half the days, read on the other half (20 splits): {np.mean(accs):.1%} "
       f"(always guessing the commoner outcome {base:.1%})")
    pr(f"  (3) that model's hold / break call at his clicks agrees with his choice {agree:.0%} ({int((ph == H.brk).sum())} of {len(H)})")
    pr("\n  PREDICTIONS")
    pr(f"   B1 nothing separates his BREAK / HOLD after Holm -> {'RIGHT' if np.nanmin(hp) >= 0.05 else 'WRONG'} (smallest {np.nanmin(hp):.2f})")
    best = max(np.mean(accs), 0)
    pr(f"   B2 nothing calls hold / break above 55% held out -> {'RIGHT' if best <= 0.55 else 'WRONG'} (model {best:.1%})")
    pr(f"   B3 model agrees with him 40-60% -> {'RIGHT' if 0.4 <= agree <= 0.6 else 'WRONG'} ({agree:.0%})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
