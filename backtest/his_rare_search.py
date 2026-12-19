"""s154 - THE RARE-SETUP SEARCH: the one search the independent audit said we never truly ran (2026-12-12)

THE AUDIT (2026-12-12, a fresh agent, read-only): the rule search (s152) required >= 300 train fires and scored overlapping 37-s
moments as independent, so a setup as selective as HIS (about one trade a sitting) could never be selected; it also found the 17:00-
18:00 New York break forward-filled into the grid (the reopen gap 'decides' races) and three of his trades on the wrong day
(fixed in his_decompose.trades the same day).
THIS SEARCH
  MOMENTS   the cached 37-s market moments of his_rule_search (same building blocks: 34 calls, 23 values), minus every moment whose
            look-back (20 min) or race (600 s) touches 17:00-18:05 New York, minus moments within 20 min of his CORRECTED clicks.
  CONDITIONS quintile ranges (14 per value) + the outer tenths (below the 10th / above the 90th percentile): 368.
  RULE      a call, as is or flipped, AND 2-4 conditions.
  TRADES    as a trader would take them: at most 3 a day, at least 30 minutes apart (the first firing, then the next firing 30+ min
            later), so the races do not overlap; scored on the +-7 race on the tick mid.
  FITNESS   z of the win share over those trades, needing >= 25 trades on TRAIN (about one every 5 days); validation >= 8.
  SEARCH    exhaustive for 1 condition (25,024 rules), then 10 evolution runs (population 400, 80 generations) for 2-4 conditions.
  SELECTION the top 200 by train; the best on VALIDATION is read once on TEST. Days in time order 60 / 20 / 20.
PASS (written before the run)  TEST win >= 60% on >= 15 trades with one-sided binomial p < 0.05 against 50%.
REGISTERED (2026-12-12, before the run)
  Q1 train winners look strong: 70-90% win on 25-60 trades                                                  (85%)
  Q2 the selected rule does NOT pass: TEST 40-60%                                                           (85%)
  Q3 the top 200 by train average 48-55% on test                                                            (80%)

RESULT (2026-12-12, logs/his_rare_search.txt; 198,024 rules) - THE REGISTERED TEST PASSED, ON THE MID. Selected on validation:
  C2 (4h trend and 1-minute momentum agree -> that side) & d_y_high q2-q3 & V10 q1-q3 & BIG5 q1-q2 & pace q5 (busiest fifth):
  +-7 race on the mid 126/181 = 69.6% train, 33/54 = 61.1% val, 25/34 = 73.5% TEST (p 0.005). Q1 right, Q2 WRONG, Q3 wrong
  (top 200 on test 55.6%). Checked in his_rare_check.py (logs/his_rare_check.txt): not a few days (best 3 test days hold 8 of 25
  wins; without them 65%), the mirror loses (26-39%), every month 60-85% except two thin ones, the test period is not easy for the
  family (C2 alone 48%, random 3-condition rules 49.5%), fresh days 2026-11-23..12-04 5 of 7. BUT the pass line was set on the MID:
  paying the real Exness spread in and out, the +-7 bracket nets +0.61 / -0.26 / +1.24 points a trade (train / val / test, win
  54% / 48% / 59%); 10 / 10 nets +0.99 / -0.92 / +2.67. A LEAD, not a strategy: positive on 2 of 3 periods after costs, negative
  on validation. Frozen for a forward record.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
from scipy import stats

import backtest.his_rule_search as R
from backtest.his_decompose import trades

LOG = R.ROOT / "logs" / "his_rare_search.txt"
BREAK = (27000 - 600, 30900 + 1200)          # 17:00 NY = 27000 s after 09:30; reopen 18:00 + 5 min; plus race / look-back
SPACING, PER_DAY = 1800, 3


class Rare:
    def __init__(self, M):
        tr = M[M.split == "train"]
        self.ranges = [(a, b) for a in range(5) for b in range(a, 5) if (a, b) != (0, 4)]
        self.q5 = {v: np.nanquantile(tr[v].to_numpy(float), [0.2, 0.4, 0.6, 0.8]) for v in R.VARS}
        self.q10 = {v: np.nanquantile(tr[v].to_numpy(float), [0.1, 0.9]) for v in R.VARS}
        self.S = {s: self._split(M[M.split == s]) for s in ("train", "val", "test")}
        self.ncond = len(R.VARS) * (len(self.ranges) + 2)

    def _split(self, F):
        F = F.sort_values(["day", "t"], kind="stable")
        cond = []
        for v in R.VARS:
            x = F[v].to_numpy(float)
            q = np.where(np.isfinite(x), np.searchsorted(self.q5[v], x), -1)
            cond += [(q >= a) & (q <= b) for a, b in self.ranges]
            cond += [np.isfinite(x) & (x <= self.q10[v][0]), np.isfinite(x) & (x >= self.q10[v][1])]
        day = F.day.to_numpy()
        starts = np.flatnonzero(np.r_[True, day[1:] != day[:-1]])
        return dict(cond=np.array(cond, bool), call=F[R.CALLS].to_numpy(np.int8).T, y=F.lab.to_numpy(),
                    t=F.t.to_numpy(), day=day, bounds=np.r_[starts, len(F)])

    def cname(self, j):
        v, k = R.VARS[j // (len(self.ranges) + 2)], j % (len(self.ranges) + 2)
        if k < len(self.ranges):
            a, b = self.ranges[k]
            return f"{v} in q{a + 1}-q{b + 1}"
        return f"{v} {'<= p10' if k == len(self.ranges) else '>= p90'}"

    def trades_of(self, rule, s):
        c, f, cs = rule
        D = self.S[s]
        side = D["call"][c] * f
        m = side != 0
        for j in cs:
            m &= D["cond"][j]
        m &= D["y"] != 0
        idx = np.flatnonzero(m)
        if not len(idx):
            return np.array([], int), side
        kept = []
        b = D["bounds"]
        dayi = np.searchsorted(b, idx, "right") - 1
        cut = np.flatnonzero(np.r_[True, dayi[1:] != dayi[:-1]])
        for g0, g1 in zip(cut, np.r_[cut[1:], len(idx)]):
            ii = idx[g0:g1]
            tt = D["t"][ii]
            k, n = 0, 0
            while k < len(ii) and n < PER_DAY:
                kept.append(ii[k])
                n += 1
                k = int(np.searchsorted(tt, tt[k] + SPACING))
        return np.array(kept, int), side

    def score(self, rule, s):
        k, side = self.trades_of(rule, s)
        if not len(k):
            return 0, 0
        return len(k), int((side[k] == self.S[s]["y"][k]).sum())

    def fitness(self, rule, s="train"):
        n, w = self.score(rule, s)
        if n < (25 if s == "train" else 8):
            return -9.0
        return (w - n / 2) / np.sqrt(n / 4)

    def name(self, rule):
        c, f, cs = rule
        return f"{R.CALLS[c]}{'' if f > 0 else ' FLIPPED'} & " + " & ".join(self.cname(j) for j in cs)


def evolve(sp, seed, pop=400, gens=80):
    rng = np.random.default_rng(seed)
    nc = len(R.CALLS)

    def rnd():
        return (int(rng.integers(nc)), int(rng.choice([-1, 1])), tuple(sorted(rng.choice(sp.ncond, int(rng.integers(2, 5)), replace=False))))

    def mutate(r):
        c, f, cs = r
        u = rng.random()
        if u < 0.2:
            c = int(rng.integers(nc))
        elif u < 0.3:
            f = -f
        else:
            cs = list(cs)
            cs[int(rng.integers(len(cs)))] = int(rng.integers(sp.ncond))
            if rng.random() < 0.25 and len(cs) < 4:
                cs.append(int(rng.integers(sp.ncond)))
            if rng.random() < 0.15 and len(cs) > 2:
                cs.pop(int(rng.integers(len(cs))))
            cs = tuple(sorted(set(cs)))
        return (c, f, cs)

    P = [rnd() for _ in range(pop)]
    seen = {}
    for _ in range(gens):
        for r in P:
            if r not in seen:
                seen[r] = sp.fitness(r)
        P = sorted(set(P), key=lambda r: -seen[r])[:pop // 4]
        kids = []
        while len(kids) < pop - len(P):
            a, b = P[int(rng.integers(len(P)))], P[int(rng.integers(len(P)))]
            if rng.random() < 0.3:
                cs = tuple(sorted(set(a[2][:2] + b[2][2:])))
                kid = (a[0], a[1], cs if len(cs) >= 2 else a[2])
            else:
                kid = mutate(a)
            kids.append(kid)
        P = P + kids
    return seen


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    M, _ = pd.read_pickle(R.CACHE)
    n0 = len(M)
    M = M[~((M.t >= BREAK[0]) & (M.t <= BREAK[1]))]
    X = trades()
    drop = np.zeros(len(M), bool)
    for r in X.itertuples():
        drop |= (M.day.to_numpy() == str(r.d)[:10]) & (np.abs(M.t.to_numpy() - r.t) <= 1200)
    M = M[~drop].reset_index(drop=True)
    pr(f"backtest/his_rare_search.py - moments {n0} -> {len(M)} after the 17:00-18:05 break mask and his corrected clicks")
    sp = Rare(M)
    for s in ("train", "val", "test"):
        pr(f"  {s}: {int((M.split == s).sum())} moments on {M[M.split == s].day.nunique()} days")
    allr = {}
    for c in range(len(R.CALLS)):
        for f in (-1, 1):
            for j in range(sp.ncond):
                r = (c, f, (j,))
                allr[r] = sp.fitness(r)
    pr(f"  exhaustive 1-condition rules: {len(allr)}")
    for seed in range(10):
        allr.update(evolve(sp, 154000 + seed))
        print(f"  evolution run {seed + 1}/10: {len(allr)} rules so far", flush=True)
    pr(f"  rules evaluated: {len(allr)}")
    top = sorted(allr, key=lambda r: -allr[r])[:200]
    pr("\nTRAIN best five (at most 3 trades a day, 30+ min apart):")
    for r in top[:5]:
        n, w = sp.score(r, "train")
        pr(f"  {w}/{n} = {w / n * 100:.0f}%  {sp.name(r)}")
    best = max(top, key=lambda r: sp.fitness(r, "val"))
    pr(f"\nSELECTED on validation: {sp.name(best)}")
    for s in ("train", "val", "test"):
        n, w = sp.score(best, s)
        p = stats.binomtest(w, n, 0.5, "greater").pvalue if n else 1.0
        pr(f"  {s:<5}: {w}/{n} = {w / max(n, 1) * 100:.1f}%  (one-sided p {p:.3f})")
    n, w = sp.score(best, "test")
    ok = n >= 15 and w / max(n, 1) >= 0.60 and stats.binomtest(w, n, 0.5, "greater").pvalue < 0.05
    pr(f"  -> {'PASS' if ok else 'no pass'}")
    tw, tn = [], 0
    for r in top:
        n, w = sp.score(r, "test")
        if n >= 10:
            tw.append(w / n)
            tn += 1
    pr(f"\nthe top 200 by train on TEST ({tn} with >= 10 test trades): median {np.median(tw) * 100:.1f}%, "
       f"share >= 60%: {np.mean(np.array(tw) >= 0.6) * 100:.0f}%, best {max(tw) * 100:.0f}%")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
