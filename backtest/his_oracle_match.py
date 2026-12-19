"""What must he know? Match his edge's SHAPE against perfect-knowledge 'oracles' (2026-12-18, his_strategy s217).

His edge has a shape, not just a win rate: the market moves his way +1.5 / +2.6 / +5.7 / +7 points at 5 / 15 / 30 / 60 s, the lead
peaks near 90 s, and he wins small races less often than big ones (about 62% at +-2, 88% at +-7..12). Different kinds of foreknowledge
leave different shapes. A trader who knows where the price is 10 s from now wins +-2 races easily and +-15 races barely; one who knows
the next 15 minutes wins big races and is near a coin flip on small ones.

Method. Moments: for each of his clicks, up to 150 random times in the same sitting (+-20 min, not within 60 s of the click), same tick
data (Exness USTECm mid, HIS_TICKS_EXT on). For each ORACLE o, the side it would take at a moment is s_o. Following it gives the
'right' fingerprint: mean move his way at each horizon and the +-K race win rate. A NOISY oracle that is right with probability q has
fingerprint  race_K(q) = 0.5 + (2q-1)(R_K - 0.5),  move_h(q) = (2q-1) M_h  (exact: flipping the side flips every race and move;
moments with a zero signal take a coin side, which the formula carries). q is set so that the noisy oracle wins his +-7 race rate; the
rest of its curve is then a PREDICTION to compare with his, by a chi-square on his sitting-bootstrap standard errors.

Oracles (all read the future; that is the point):
  P{H}: sign of the mid H seconds ahead (H 5 .. 1800)
  C1:   the next full 1-minute candle (close vs open);  C1now: the current minute's close vs now;  C5now: the current 5-minute candle's close vs now
  F60:  next 60 s Exness tick flow (upticks minus downticks; stand-in for CME aggressor flow, rank +0.57 in s96)
  X{H}: the side of the biggest excursion in the next H s (where the extreme goes first: max-up vs max-down)

Predictions registered before the first run (2026-12-18):
  O1 no perfect-knowledge oracle of 5-10 s can reach his +-7 rate's SHAPE: they win +-2 far more than his 62%
  O2 the best match is a horizon of 60-180 s (the price ~1-3 minutes ahead), chi-square clearly better than 15 s or 15 min
  O3 the next-candle oracles (C1, C1now) fit worse than P60-P120
  O4 F60 (tick flow) can reach 87% only near q = 1, i.e. he would have to know the next minute's flow almost perfectly
  O5 the required accuracy q for the best oracle is >= 0.85

RESULT (2026-12-18/19, 70 clicks on 37 days, 10,500 same-sitting moments; logs/his_oracle_match.txt):
  * NO knowledge of where the price will be at a fixed time reaches his +-7 rate (87%), even when ALWAYS right: P5..P1800 win 59-77%
    (best P45/P60 77%), next 1-min candle 64%, the current minute's / 5-minute candle's close 76% / 71%, next-60-s tick flow 75%. A
    perfect trend / candle / hour reader cannot produce his record.
  * Only knowing which way the next SWING goes gets there: 'first 5-point swing' 87%, 'first 10-point swing' 86% when perfect; 'which
    extreme is bigger in 60 s' 84%. So he would have to call the next ~5-10 point swing almost perfectly at the moments he picks.
  * Shape: the 10-point-swing oracle matches his small races almost exactly (61/67/76/86% vs his 60/71/74/87% at +-2/3/5/7), but it
    would win 100% of +-10 races and keep drifting (+6.9 at 90 s -> +8.8 at 240 s); he wins 86% of +-10 and his move is FRONT-LOADED
    (+8.2 at 90 s) and then fades (+5.1 at 240 s) - the shape of a temporary push, not of news about value.
  * Same endpoint, same sitting (scratch within_match.py, within each click's own +-20 min): with the move at 60 / 90 / 120 s matched
    to +-2 points he wins the +-7 race 86 / 87 / 89% vs 71 / 70 / 66% for the market (z +3.4 / +3.5 / +4.3; day-clustered +16 points,
    t +3.5, 78% of days). The move his way comes first and fast. Not his dip habit (matching the last 3-30 s too: market 68-74%).
  * A pooled comparison read his moments as far 'busier' (rank 0.75, p 4e-13); within his own sitting it is 0.52 - pooling quiet and
    busy days made it (trap: match within the sitting).
  Predictions: O1 right; O2 WRONG (no fixed horizon reaches him at all); O3 right; O4 right (F60 75% even at q = 1); O5 right (q ~ 1).
  Reading: every test aimed at the +-7 race (the swing) was aimed at the right target; the trend / hour / candle families were
  ruled out by construction - even perfect, they cannot make his record.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault("HIS_TICKS_EXT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backtest.his_decompose import trades, ticks, mid_path, at, race  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_oracle_match.txt"
HM = (5, 10, 15, 30, 60, 90, 120, 180, 240, 300, 600)          # move horizons in the fingerprint
KS = (2, 3, 5, 7, 10, 12, 15)                                    # race sizes
PH = (5, 10, 15, 30, 45, 60, 90, 120, 180, 300, 600, 900, 1800)  # oracle horizons
XH = (30, 60, 120, 300)
PRE = (3, 5, 10, 30)
NCTL, WIN = 150, 1200


def fp(tt, p):
    """fingerprint of a path already signed by a side: moves at HM, races at KS."""
    return [at(tt, p, h) for h in HM] + [race(tt, p, k) for k in KS]


def raw_path(ts, mid, t, w=1800):
    i = np.searchsorted(ts, t, "right") - 1
    if i < 0 or ts[-1] < t + w:
        return None
    j = np.searchsorted(ts, t + w, "right")
    return ts[i + 1:j] - t, mid[i + 1:j] - mid[i], i, j


def oracles(ts, mid, t, tt, dp, i, j, rng):
    o = {}
    for h in PH:
        o[f"P{h}"] = np.sign(at(tt, dp, h))
    # 1-minute candles on New York clock: t is seconds from 09:30; minute boundaries at multiples of 60
    m0 = np.floor(t / 60) * 60
    mid_at = lambda x: mid[max(np.searchsorted(ts, x, "right") - 1, 0)]
    o["C1"] = np.sign(mid_at(m0 + 120) - mid_at(m0 + 60))
    o["C1now"] = np.sign(mid_at(m0 + 60) - mid[i])
    f0 = np.floor(t / 300) * 300
    o["C5now"] = np.sign(mid_at(f0 + 300) - mid[i])
    k = np.searchsorted(ts, t + 60, "right")
    d = np.diff(mid[i:k])
    o["F60"] = np.sign(np.sum(d > 0) - np.sum(d < 0))
    for h in XH:
        m = tt <= h
        up, dn = dp[m].max(initial=0), -dp[m].min(initial=0)
        o[f"X{h}"] = np.sign(up - dn)
    for k in (3, 5, 10, 12, 15, 20):                       # S{K}: which way the next K-point swing goes (first +-K hit)
        rr = race(tt, dp, k, w=600)
        o[f"S{k}"] = 0.0 if np.isnan(rr) else (1.0 if rr == 1 else -1.0)
    for key, v in o.items():
        if v == 0:
            o[key] = rng.choice((-1.0, 1.0))
    return o


def tv(ts, mid, a, b):
    """total variation of the mid on a 1-s grid over [a, b]: how much it wiggles, whatever its direction"""
    idx = np.searchsorted(ts, np.arange(a, b + 1), "right") - 1
    return float(np.abs(np.diff(mid[np.maximum(idx, 0)])).sum())


def main():
    out = []
    pr = lambda *a: (print(*a), out.append(" ".join(str(x) for x in a)))
    rng = np.random.default_rng(217)
    X, C = trades(), ticks()
    his, mom = [], []
    for r in X.itertuples():
        v = C.get(r.d)
        if v is None:
            continue
        ts, mid = v[0], v[1]
        q = raw_path(ts, mid, r.t)
        if q is None:
            continue
        tt, dp, _, _ = q
        pre = [r.s * (mid[np.searchsorted(ts, r.t, "right") - 1] - mid[max(np.searchsorted(ts, r.t - b, "right") - 1, 0)]) for b in PRE]
        his.append([r.d] + fp(tt, r.s * dp) + pre + [tv(ts, mid, r.t, r.t + 90), tv(ts, mid, r.t - 60, r.t)])
        got = 0
        for off in rng.uniform(-WIN, WIN, NCTL * 3):
            if abs(off) < 60:
                continue
            t = r.t + off
            q = raw_path(ts, mid, t)
            if q is None:
                continue
            tt, dp, i, j = q
            o = oracles(ts, mid, t, tt, dp, i, j, rng)
            pre = [mid[i] - mid[max(np.searchsorted(ts, t - b, "right") - 1, 0)] for b in PRE]
            mom.append(dict(d=r.d, raw=fp(tt, dp) + pre + [tv(ts, mid, t, t + 90), tv(ts, mid, t - 60, t)], **{name: fp(tt, s * dp) for name, s in o.items()}))
            got += 1
            if got >= NCTL:
                break
    cols = [f"m{h}" for h in HM] + [f"r{k}" for k in KS]
    pcols = [f"pre{b}" for b in PRE] + ["vpost90", "vpre60"]
    H = pd.DataFrame(his, columns=["d"] + cols + pcols)
    pr(f"his clicks with 30 min of ticks after: {len(H)} on {H.d.nunique()} days; moments {len(mom)}")

    # his fingerprint and sitting(day)-bootstrap se
    hv = H[cols].mean().to_numpy()
    days = H.d.unique()
    bs = []
    for _ in range(2000):
        pick = rng.choice(days, len(days))
        bs.append(pd.concat([H[H.d == d] for d in pick])[cols].mean().to_numpy())
    hse = np.nanstd(np.array(bs), axis=0)
    pr("\nHIS FINGERPRINT (Exness mid, points his way / race win rate), se by day bootstrap")
    pr("   " + "  ".join(f"{c:>6}" for c in cols))
    pr("   " + "  ".join(f"{x:+6.2f}" if c[0] == "m" else f"{x * 100:5.0f}%" for c, x in zip(cols, hv)))
    pr("   " + "  ".join(f"{x:6.2f}" if c[0] == "m" else f"{x * 100:5.1f} " for c, x in zip(cols, hse)))

    names = [k for k in mom[0].keys() if k not in ("d", "raw")]
    pr("\nPERFECT oracles (always right), same columns")
    for n in names:
        full = np.nanmean(np.array([m[n] for m in mom], dtype=float), axis=0)
        pr(f"   {n:<6} " + "  ".join(f"{x:+6.2f}" if c[0] == "m" else f"{x * 100:5.0f}%" for c, x in zip(cols, full)))
    R = {n: np.nanmean(np.array([m[n] for m in mom], dtype=float), axis=0) for n in names}
    ik = cols.index("r7")
    res = []
    # fit only the shape it was not calibrated on: all moves and all races except r7
    use = [c for c in cols if c != "r7"]
    ui = [cols.index(c) for c in use]
    for n in names:
        full = R[n]
        r7 = full[ik]
        if r7 < hv[ik]:
            res.append((n, np.nan, np.inf, full, r7))
            continue
        a = (hv[ik] - 0.5) / (r7 - 0.5)            # a = 2q - 1
        pred = np.array([a * x if c[0] == "m" else 0.5 + a * (x - 0.5) for c, x in zip(cols, full)])
        chi = float(np.nansum(((pred[ui] - hv[ui]) / np.maximum(hse[ui], 1e-6)) ** 2))
        res.append((n, (a + 1) / 2, chi, pred, r7))
    res.sort(key=lambda z: z[2])
    pr(f"\nORACLES: perfect-knowledge +-7 race win, the accuracy q a noisy copy needs to match his {hv[ik] * 100:.0f}%, and how well the REST of")
    pr(f"its curve then matches his (chi-square over {len(use)} points, lower = better; ~{len(use)} = a fit within his noise)")
    pr("   oracle    perfect r7   q needed   chi2    predicted fingerprint at that q")
    for n, q, chi, pred, r7 in res:
        if not np.isfinite(chi):
            pr(f"   {n:<8}  {r7 * 100:6.1f}%     cannot reach his rate even when always right")
            continue
        s = "  ".join(f"{x:+6.2f}" if c[0] == "m" else f"{x * 100:5.0f}%" for c, x in zip(cols, pred))
        pr(f"   {n:<8}  {r7 * 100:6.1f}%     {q:5.2f}   {chi:7.1f}   {s}")
    # ENDPOINT-MATCHED: every moment, both sides, reweighted so its move his way at H has HIS distribution. If its race rates then
    # equal his, his 87% is explained by WHICH outcomes he gets (direction + size of the move), nothing special about the path.
    RAW = np.array([m["raw"] for m in mom], dtype=float)
    allc = cols + pcols
    both = np.vstack([RAW, np.array([[-x if c[0] in "mp" else (1 - x) for c, x in zip(allc, row)] for row in RAW])])
    pr("\nENDPOINT-MATCHED controls: all moments both sides, reweighted to HIS distribution of the move at H (2-point bins)")
    pr("   match on   " + "  ".join(f"{c:>6}" for c in cols if c[0] == "r") + "   (his: " + " ".join(f"{hv[cols.index(c)] * 100:.0f}%" for c in cols if c[0] == "r") + ")")
    for h in (30, 60, 90, 120, 180):
        j = cols.index(f"m{h}")
        edges = np.arange(-60, 62, 2.0)
        hh, _ = np.histogram(np.clip(H[f"m{h}"], -59.9, 59.9), edges)
        cb = np.clip(np.digitize(both[:, j], edges) - 1, 0, len(edges) - 2)
        cn = np.bincount(cb, minlength=len(edges) - 1)
        w = np.where(cn[cb] > 0, hh[cb] / np.maximum(cn[cb], 1), 0.0)
        miss = hh[(cn == 0) & (hh > 0)].sum()
        vals = []
        for c in cols:
            if c[0] != "r":
                continue
            x = both[:, cols.index(c)]
            ok = ~np.isnan(x) & (w > 0)
            vals.append(np.sum(w[ok] * x[ok]) / np.sum(w[ok]))
        pr(f"   m{h:<5}     " + "  ".join(f"{v * 100:5.0f}%" for v in vals) + f"   (his clicks with no matching moment: {miss})")
    # path smoothness: among moves that END >= +7 his way at 90 s, how often did -7 come first?
    for h in (60, 90, 120):
        j = cols.index(f"m{h}")
        sel = both[:, j] >= 7
        hs = H[f"m{h}"] >= 7
        pr(f"   ended >= +7 at {h} s: market loses the +-7 race first {np.nanmean(1 - both[sel, ik]) * 100:.1f}% of {sel.sum()};"
           f" his {np.nanmean(1 - H.loc[hs, 'r7']) * 100:.1f}% of {hs.sum()}")
    # 2-D: match on the move at H AND the move in the last b seconds before the click (his dip-entry habit)
    pr("\nENDPOINT + PRE-CLICK matched (move at H in 2-pt bins x move over the last b s in 1-pt bins), race win rates")
    for h in (60, 90):
        for b in PRE:
            j, k = cols.index(f"m{h}"), allc.index(f"pre{b}")
            e1, e2 = np.arange(-60, 62, 2.0), np.arange(-15.5, 16.5, 1.0)
            hb = np.clip(np.digitize(np.clip(H[f"m{h}"], -59.9, 59.9), e1) - 1, 0, len(e1) - 2) * 100 + np.clip(np.digitize(np.clip(H[f"pre{b}"], -15.4, 15.4), e2) - 1, 0, len(e2) - 2)
            cb = np.clip(np.digitize(both[:, j], e1) - 1, 0, len(e1) - 2) * 100 + np.clip(np.digitize(np.clip(both[:, k], -15.4, 15.4), e2) - 1, 0, len(e2) - 2)
            hc = pd.Series(hb).value_counts()
            cc = pd.Series(cb).value_counts()
            w = pd.Series(cb).map(lambda z: hc.get(z, 0) / cc[z]).to_numpy()
            miss = sum(v for z, v in hc.items() if z not in cc.index)
            vals = []
            for c in cols:
                if c[0] != "r":
                    continue
                x = both[:, cols.index(c)]
                ok = ~np.isnan(x) & (w > 0)
                vals.append(np.sum(w[ok] * x[ok]) / np.sum(w[ok]))
            pr(f"   m{h} x pre{b:<3} " + "  ".join(f"{v * 100:5.0f}%" for v in vals) + f"   (unmatched clicks {miss})")
    pr("   his pre-click moves his way (mean): " + "  ".join(f"pre{b} {H[f'pre{b}'].mean():+.2f}" for b in PRE)
       + "   | all moments both sides: 0 by symmetry")
    for h in (90,):
        j = cols.index(f"m{h}")
        for b in (5, 10):
            k = allc.index(f"pre{b}")
            pr(f"   ended >= +7 at {h} s, by the move over the last {b} s before (market -7-first rate):")
            for lo, hi in ((-99, -2), (-2, -0.5), (-0.5, 0.5), (0.5, 2), (2, 99)):
                sel = (both[:, j] >= 7) & (both[:, k] > lo) & (both[:, k] <= hi)
                hs = (H[f"m{h}"] >= 7) & (H[f"pre{b}"] > lo) & (H[f"pre{b}"] <= hi)
                pr(f"      pre in ({lo:>4},{hi:>3}]: market {np.nanmean(1 - both[sel, ik]) * 100:5.1f}% of {sel.sum():>5}   his {hs.sum()} trades, {int(np.nansum(1 - H.loc[hs, 'r7']))} lost")
    # wiggle: same endpoint, how much did the path wiggle after the click (vpost90) and before it (vpre60)?
    j = cols.index("m90")
    pr("\nWIGGLE (total variation on a 1-s grid, points), his clicks vs moments with the SAME move at 90 s (2-pt bins)")
    for name in ("vpost90", "vpre60"):
        k = allc.index(name)
        e1 = np.arange(-60, 62, 2.0)
        hb = np.clip(np.digitize(np.clip(H["m90"], -59.9, 59.9), e1) - 1, 0, len(e1) - 2)
        cb = np.clip(np.digitize(both[:, j], e1) - 1, 0, len(e1) - 2)
        ranks = []
        for hbin, val in zip(hb, H[name]):
            pool = both[cb == hbin, k]
            if len(pool) >= 20:
                ranks.append(np.mean(pool < val) + 0.5 * np.mean(pool == val))
        ranks = np.array(ranks)
        from scipy import stats as _st
        pv = _st.wilcoxon(ranks - 0.5).pvalue
        pr(f"   {name}: his median {H[name].median():.1f}; his rank among same-endpoint moments mean {ranks.mean():.3f} (0.5 = ordinary, low = calmer), "
           f"below median {np.mean(ranks < 0.5) * 100:.0f}% of {len(ranks)}, p {pv:.2g}")
    pr("   race win rates, matched on move at 90 s x pre-click wiggle (vpre60, terciles of all moments):")
    k = allc.index("vpre60")
    q1, q2 = np.nanpercentile(both[:, k], [33.3, 66.7])
    e1 = np.arange(-60, 62, 2.0)
    tb = lambda v: np.where(v <= q1, 0, np.where(v <= q2, 1, 2))
    hb = np.clip(np.digitize(np.clip(H["m90"], -59.9, 59.9), e1) - 1, 0, len(e1) - 2) * 10 + tb(H["vpre60"].to_numpy())
    cb = np.clip(np.digitize(both[:, j], e1) - 1, 0, len(e1) - 2) * 10 + tb(both[:, k])
    hc, cc = pd.Series(hb).value_counts(), pd.Series(cb).value_counts()
    w = pd.Series(cb).map(lambda z: hc.get(z, 0) / cc[z]).to_numpy()
    vals = []
    for c in cols:
        if c[0] == "r":
            x = both[:, cols.index(c)]
            ok = ~np.isnan(x) & (w > 0)
            vals.append(np.sum(w[ok] * x[ok]) / np.sum(w[ok]))
    pr("      " + "  ".join(f"{v * 100:5.0f}%" for v in vals) + f"   his pre-click wiggle terciles: " + " ".join(str(int(np.sum(tb(H['vpre60'].to_numpy()) == g))) for g in range(3)))
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
