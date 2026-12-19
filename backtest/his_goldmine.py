"""s179 - THE GOLD-MINE SEARCH: every 1-, 2- and 3-way combination of every chart reading built so far, aimed at WHICH MOMENT he picks
(2026-12-13)

THE USER (2026-12-13): "just believe we can reverse engineer him today - tests and combinations, every type of permutation and combination
until we hit the gold mine - run". s158 / s161 / s162 searched combinations for MONEY or for his SIDE; this one searches for his PICK: among
all candidate (moment, side) pairs in his sittings, which combination of chart readings singles out his click with his side.
CANDIDATES  for each of his clicks (trades(), corrected clocks, ticks from MT5): his click with HIS side = the positive; his click with the
  OTHER side, and the same sitting's moments 2-20 min away (same second of the minute, >= 60 s from any click) with BOTH sides = negatives.
READINGS (all lined up to the candidate's side, closed candles only; the work of s169-s178)
  finer chart (s178, 13): 4h trend strength, place / room in the 4h range, day move, 1-min push, last candle body / range, 15 / 60-min
    move, last 40 / 3 s, second, time of day
  indicators (s174, 27): RSI14, RSI2, MACD, Stochastic, Bollinger, EMA9-21, EMA50 distance, CCI, ROC on 1 / 5 / 15-min
  shape (s172, 9): price at -60m, -30m, -15m, -5m, -2m, -1m, -30s, -10s, -3s vs now, in hour-ranges
  candle patterns (s173, 39 yes / no)
  CONDITIONS: each of the 49 numbers cut into thirds (low / mid / high, cut points from the candidate pool) + the 39 patterns = 186.
  RULES: every single condition, pair and triple = 1,082,226 rules (bit masks, numba, 8 cores).
SPLIT  his sittings by date: the first 60% = LEARN, the rest = CHECK (never used to pick).
SCORE  on LEARN: share of the rule's firings that are his click with his side (a pick), at least 5 picks; ranked by the Wilson lower bound.
  The top 20 rules are read on CHECK.
NULL  the whole search re-run 100 times with a RANDOM candidate of each sitting labelled as 'his pick'; the real top rules' CHECK picks must
  beat the null's 95th percentile.
GOLD  the top 20 rules as market rules on the Exness tick days (every 74-s moment 10:30-19:18 New York, both sides, his sittings out):
  the +-7 race of their firings, first / second half of the days. A gold mine = CHECK beats the null AND the rule wins >= 60% on both halves.
REGISTERED (2026-12-13, before the run)
  G1 the real search's best CHECK result is inside the null's 95% range                                           (80%)
  G2 none of the top 20 rules wins >= 55% as a market rule on both halves                                          (90%)
  G3 no gold mine (both conditions together)                                                                       (97%)
RESULT (2026-12-13, logs/his_goldmine.txt; 169 s) - NO GOLD MINE. G1, G2, G3 right.
  4,332 candidates in 58 sittings (picks: 34 LEARN, 24 CHECK), 186 conditions, 1,072,631 rules. The best rules on LEARN single out his
  pick 10-15% of the time they fire (base 1.3%); on his later sittings the top 20 together pick him 1.4% of the time = the base rate
  (1.41%); 100 searches with a random 'pick' per sitting reach a median 1.3% / 95th percentile 2.6% (p 0.47). As market rules on 221
  days the top 20 win 47.2-51.8% on both halves. Every LEARN 'hit' was the search fitting 34 picks; nothing carries to his later trades
  or to the market.
"""
from __future__ import annotations

import sys
import time
from itertools import combinations
from pathlib import Path

import numba as nb
import numpy as np
import pandas as pd

from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid
from backtest.his_chart_compare import pull
from backtest.his_candle_patterns import patterns, race, NAMES, TFS as PTF
from backtest.his_indicators import Ind, IND, TFS as ITF
from backtest.his_box_taken import Chart2, align, FE

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_goldmine.txt"
CACHE = ROOT / "strategy_analysis" / "data" / "his_goldmine.pkl"
OFFS = np.array([-3600, -1800, -900, -300, -120, -60, -30, -10, -3])
PCOLS = [n + f"_{tf // 60}m" for tf in PTF for n in NAMES]
ICOLS = [f"{n}_{tf}m" for tf in ITF for n in IND]
SCOLS = [f"sh{o}" for o in OFFS]
NUM = FE + ICOLS + SCOLS


class IndFast(Ind):
    def __init__(self):
        super().__init__()
        self.A = {tf: (D.open_ms.to_numpy(), D[IND].to_numpy()) for tf, D in self.T.items()}

    def at(self, ts_s, s):
        f = {}
        for tf, (om, arr) in self.A.items():
            i = np.searchsorted(om, (ts_s - tf * 60) * 1000, "right") - 1
            if i < 0:
                return None
            for k, n in enumerate(IND):
                f[f"{n}_{tf}m"] = s * arr[i, k]
        return f


def features(C, I, ts, g, c, off, s):
    fc = C.feats(ts, g, c)
    if fc is None or c < 3600 or not np.isfinite(g[c - 3600:c + 1]).all():
        return None
    a = align(fc, s)
    pt = patterns(g, c, s, off)
    it = I.at(ts, s)
    if pt is None or it is None:
        return None
    h = g[c - 3600:c + 1]
    rg = h.max() - h.min()
    if rg <= 0:
        return None
    a.update({k: float(v) for k, v in pt.items()})
    a.update(it)
    for o in OFFS:
        a[f"sh{o}"] = s * (g[c + o] - g[c]) / rg
    return a


def build():
    import MetaTrader5 as mt5
    C, I = Chart2(), IndFast()
    X = trades().sort_values("utc", kind="stable").reset_index(drop=True)
    assert mt5.initialize(), mt5.last_error()
    cand = []
    try:
        for d, G in X.groupby(X.utc.dt.date):
            cl = [(pd.Timestamp(r.utc), int(r.s)) for r in G.itertuples()]
            for ci, (utc, s) in enumerate(cl):
                p = pull(mt5, utc, pre=5300, post=2000)
                if p is None:
                    continue
                sec, g = p
                z = int(np.searchsorted(sec, 0))
                t0 = int(utc.timestamp())
                off = t0 - z
                sit = f"{d}_{ci}"
                for k in [0] + list(range(-20, -1)) + list(range(2, 21)):
                    tc = utc + pd.Timedelta(seconds=60 * k)
                    if k and min(abs((tc - u).total_seconds()) for u, _ in cl) < 60:
                        continue
                    for ss in (1, -1):
                        f = features(C, I, t0 + 60 * k, g, z + 60 * k, off, ss)
                        if f is None:
                            if k == 0 and ss == s:
                                break
                            continue
                        f.update(sit=sit, date=str(d), pos=int(k == 0 and ss == s), race=race(g, z + 60 * k, ss), ts=t0 + 60 * k, side=ss)
                        cand.append(f)
    finally:
        mt5.shutdown()
    D = pd.DataFrame(cand)
    D = D[D.sit.isin(D[D.pos == 1].sit)].reset_index(drop=True)
    TK = ticks()
    import backtest.his_rule_search as R
    Mm, _ = pd.read_pickle(R.CACHE)
    key = {str(dd)[:10]: dd for dd in TK}
    his_days = set(D.date)
    rows = []
    for day, G in Mm.groupby("day"):
        if day not in key or day in his_days:
            continue
        g = grid(TK[key[day]][0], TK[key[day]][1])
        o = int(pd.Timestamp(day + " 09:30", tz="America/New_York").tz_convert("UTC").timestamp())
        for t in G.t.to_numpy()[::2]:
            t = int(t)
            if t < 3600:
                continue
            for ss in (1, -1):
                f = features(C, I, o + t, g, t, o, ss)
                if f is None:
                    continue
                r_ = race(g, t, ss)
                if r_ == r_:
                    f.update(dday=day, race=r_, ts=o + t, side=ss)
                    rows.append(f)
    A = pd.DataFrame(rows)
    pd.to_pickle((D, A), CACHE)
    return D, A


def conditions(D, A):
    names, MD, MA = [], [], []
    for c in NUM:
        lo, hi = np.nanquantile(D[c], [1 / 3, 2 / 3])
        for lab, f in (("low", lambda x: x <= lo), ("mid", lambda x: (x > lo) & (x < hi)), ("high", lambda x: x >= hi)):
            names.append(f"{c} {lab}")
            MD.append(f(D[c].to_numpy()))
            MA.append(f(A[c].to_numpy()))
    for c in PCOLS:
        names.append(f"{c} yes")
        MD.append(D[c].to_numpy() > 0.5)
        MA.append(A[c].to_numpy() > 0.5)
    return names, np.array(MD), np.array(MA)


def pack(M):
    n = M.shape[1]
    W = (n + 63) // 64
    P = np.zeros((M.shape[0], W), np.uint64)
    for j in range(n):
        P[:, j // 64] |= (M[:, j].astype(np.uint64) << np.uint64(j % 64))
    return P


@nb.njit(inline="always")
def pc(x):
    x = x - ((x >> np.uint64(1)) & np.uint64(0x5555555555555555))
    x = (x & np.uint64(0x3333333333333333)) + ((x >> np.uint64(2)) & np.uint64(0x3333333333333333))
    x = (x + (x >> np.uint64(4))) & np.uint64(0x0F0F0F0F0F0F0F0F)
    return (x * np.uint64(0x0101010101010101)) >> np.uint64(56)


@nb.njit(parallel=True)
def score_all(R, P, posL, allL, posC, allC, minp):
    """R: (n_rules, 3) condition ids (-1 pad). Returns picks / firings on LEARN and CHECK."""
    n = R.shape[0]
    W = P.shape[1]
    out = np.zeros((n, 4), np.int64)
    for r in nb.prange(n):
        a, b, c = R[r, 0], R[r, 1], R[r, 2]
        pl = fl = pcc = fc = 0
        for w in range(W):
            m = P[a, w]
            if b >= 0:
                m &= P[b, w]
            if c >= 0:
                m &= P[c, w]
            pl += pc(m & posL[w])
            fl += pc(m & allL[w])
            pcc += pc(m & posC[w])
            fc += pc(m & allC[w])
        out[r, 0], out[r, 1], out[r, 2], out[r, 3] = pl, fl, pcc, fc
    return out


def wilson_lo(k, n, z=1.96):
    n = np.maximum(n, 1)
    p = k / n
    return (p + z * z / (2 * n) - z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def topk(S, minp, k=20):
    ok = S[:, 0] >= minp
    sc = np.where(ok, wilson_lo(S[:, 0], S[:, 1]), -1)
    return np.argsort(-sc)[:k]


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    t_ = time.time()
    D, A = pd.read_pickle(CACHE) if CACHE.exists() and "--rebuild" not in sys.argv else build()
    names, MD, MA = conditions(D, A)
    nc = len(names)
    R = [(i, -1, -1) for i in range(nc)] + [(i, j, -1) for i, j in combinations(range(nc), 2)] + list(combinations(range(nc), 3))
    R = np.array(R, np.int64)
    P = pack(MD)
    sits = D.drop_duplicates("sit").sort_values("date", kind="stable").sit.to_list()
    learn = set(sits[: int(len(sits) * 0.6)])
    isL = D.sit.isin(learn).to_numpy()
    posmask = D.pos.to_numpy() == 1

    def masks(pos):
        return pack(np.array([pos & isL, isL, pos & ~isL, ~isL]))

    mL = masks(posmask)
    S = score_all(R, P, mL[0], mL[1], mL[2], mL[3], 5)
    nL, nC = int((posmask & isL).sum()), int((posmask & ~isL).sum())
    pr(f"backtest/his_goldmine.py - candidates {len(D)} in {len(sits)} sittings (picks: LEARN {nL}, CHECK {nC}); conditions {nc}; "
       f"rules {len(R):,}; base pick share {posmask.mean() * 100:.2f}%; all-days moment-sides {len(A):,}")
    top = topk(S, 5)
    lab = lambda r: " & ".join(names[x] for x in R[r] if x >= 0)
    chk_real = S[top, 2].sum() / max(S[top, 3].sum(), 1)
    pr(f"\nTOP 20 RULES (picked on LEARN); CHECK = his later sittings")
    pr(f"  {'rule':<78} {'LEARN picks/fired':>17} {'CHECK picks/fired':>17}")
    for r in top:
        pr(f"  {lab(r)[:78]:<78} {S[r, 0]:6d}/{S[r, 1]:<6d} {S[r, 0] / S[r, 1] * 100:4.0f}% {S[r, 2]:6d}/{S[r, 3]:<6d} "
           f"{S[r, 2] / max(S[r, 3], 1) * 100:4.0f}%")
    pr(f"  top-20 pooled CHECK pick share {chk_real * 100:.1f}%  (base {posmask[~isL].mean() * 100:.2f}%)")
    # null
    rng = np.random.default_rng(179)
    sid = D.sit.to_numpy()
    groups = [np.flatnonzero(sid == s_) for s_ in sits]
    nullv, nullbest = [], []
    for it in range(100):
        pm = np.zeros(len(D), bool)
        for gi in groups:
            pm[rng.choice(gi)] = True
        m = masks(pm)
        Sn = score_all(R, P, m[0], m[1], m[2], m[3], 5)
        tn = topk(Sn, 5)
        nullv.append(Sn[tn, 2].sum() / max(Sn[tn, 3].sum(), 1))
        nullbest.append(Sn[tn[0], 2] / max(Sn[tn[0], 3], 1))
    nullv = np.array(nullv)
    p_null = (nullv >= chk_real).mean()
    pr(f"\nNULL (100 searches with a random 'pick' per sitting): top-20 CHECK pick share median {np.median(nullv) * 100:.1f}%, "
       f"95th pct {np.quantile(nullv, 0.95) * 100:.1f}%; real {chk_real * 100:.1f}% -> p {p_null:.2f}")
    # gold
    h1 = set(sorted(A.dday.unique())[: A.dday.nunique() // 2])
    A1 = A.dday.isin(h1).to_numpy()
    rc = A.race.to_numpy()
    pr("\nGOLD CHECK - the top 20 as market rules on the Exness tick days (his sittings out): +-7 race of their firings")
    gold = False
    best55 = False
    for r in top:
        m = MA[R[r][0]].copy()
        for x in R[r][1:]:
            if x >= 0:
                m &= MA[x]
        w1, w2 = rc[m & A1], rc[m & ~A1]
        if len(w1) >= 30 and len(w2) >= 30:
            best55 |= w1.mean() >= 0.55 and w2.mean() >= 0.55
            gold |= w1.mean() >= 0.60 and w2.mean() >= 0.60 and p_null < 0.05
        pr(f"  {lab(r)[:78]:<78} n {len(w1):6d} / {len(w2):6d}   {w1.mean() * 100 if len(w1) else float('nan'):5.1f}% / "
           f"{w2.mean() * 100 if len(w2) else float('nan'):5.1f}%")
    pr(f"\n  ({time.time() - t_:.0f} s)")
    pr("  PREDICTIONS")
    pr(f"   G1 best CHECK inside the null's 95% range -> {'RIGHT' if chk_real <= np.quantile(nullv, 0.95) else 'WRONG'}")
    pr(f"   G2 none of the top 20 wins >= 55% on both halves -> {'RIGHT' if not best55 else 'WRONG'}")
    pr(f"   G3 no gold mine -> {'RIGHT' if not gold else 'WRONG - GOLD MINE'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
