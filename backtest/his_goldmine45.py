"""s180 - THE GOLD-MINE SEARCH TO 4- AND 5-WAY COMBINATIONS (2026-12-13)

THE USER (2026-12-13): "run it with 4 and 5 way combinations too". Same candidates, 186 conditions, split, score, null and gold check as
s179 (backtest/his_goldmine.py); rules now go up to 5 conditions. C(186, 5) = 1.8 billion, so the search walks the combination tree and
stops a branch as soon as it catches fewer than 5 of his LEARN picks (adding a condition can only lower that count, so nothing that could
qualify is skipped: the result is the same as checking every combination). Every rule with >= 5 LEARN picks is scored.
REGISTERED (2026-12-13, before the run)
  F1 the top 20's CHECK pick share is inside the null's 95% range                                                (85%)
  F2 none of the top 20 wins >= 55% as a market rule on both halves                                               (90%)
  F3 no gold mine                                                                                                  (98%)
RESULT (2026-12-13, logs/his_goldmine45.txt; 42 s with the null) - NO GOLD MINE. F1, F2, F3 right.
  441,126 rules up to 5 conditions caught >= 5 of his 34 LEARN picks. The best 5-way rules caught him in 36-56% of their firings on
  LEARN (5 of 9 .. 5 of 14; base 1.3%) - and on his later sittings the top 20 caught him 0.9% of the time (base 1.41%; 18 of 20 rules
  caught 0). 100 shuffled-pick searches: median 0.4%, 95th pct 6.1% (p 0.41). As market rules on 221 days: 42.5-52.8%, never >= 55%
  on both halves. Deeper combinations fit the learn picks more tightly and carry nothing forward.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numba as nb
import numpy as np
import pandas as pd

from backtest.his_goldmine import CACHE, conditions, pack, pc

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_goldmine45.txt"
MAXD, K, MINP = 5, 20, 5


@nb.njit(inline="always")
def wil(k, n):
    z = 1.96
    p = k / n
    return (p + z * z / (2 * n) - z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


@nb.njit(parallel=True)
def dfs(P, posL, allL, maxd, minp, k):
    nc, W = P.shape
    TS = np.full((nc, k), -1.0)
    TR = np.full((nc, k, maxd), -1, np.int64)
    nodes = np.zeros(nc, np.int64)
    for i in nb.prange(nc):
        masks = np.zeros((maxd, W), np.uint64)
        cur = np.full(maxd, -1, np.int64)
        nxt = np.zeros(maxd + 1, np.int64)
        level = 0
        pl = 0
        fl = 0
        for w in range(W):
            masks[0, w] = P[i, w]
            pl += pc(masks[0, w] & posL[w])
            fl += pc(masks[0, w] & allL[w])
        if pl < minp:
            continue
        cur[0] = i
        nodes[i] += 1
        sc = wil(pl, fl)
        TS[i, 0] = sc
        TR[i, 0, 0] = i
        nxt[1] = i + 1
        level = 1
        while level >= 1:
            if level >= maxd or nxt[level] >= nc:
                level -= 1
                continue
            j = nxt[level]
            nxt[level] += 1
            pl = 0
            fl = 0
            for w in range(W):
                m = masks[level - 1, w] & P[j, w]
                masks[level, w] = m
                pl += pc(m & posL[w])
                fl += pc(m & allL[w])
            if pl < minp:
                continue
            cur[level] = j
            for x in range(level + 1, maxd):
                cur[x] = -1
            nodes[i] += 1
            sc = wil(pl, fl)
            mi = 0
            for q in range(k):
                if TS[i, q] < TS[i, mi]:
                    mi = q
            if sc > TS[i, mi]:
                TS[i, mi] = sc
                for x in range(maxd):
                    TR[i, mi, x] = cur[x] if x <= level else -1
            if level + 1 < maxd:
                nxt[level + 1] = j + 1
                level += 1
    return TS, TR, nodes


def search(P, pmask, isL, maxd=MAXD):
    m = pack(np.array([pmask & isL, isL]))
    TS, TR, nodes = dfs(P, m[0], m[1], maxd, MINP, K)
    S, Rr = TS.ravel(), TR.reshape(-1, maxd)
    o = np.argsort(-S)[:K]
    return Rr[o][S[o] > 0], int(nodes.sum())


def fire(M, rule):
    m = M[rule[0]].copy()
    for x in rule[1:]:
        if x >= 0:
            m &= M[x]
    return m


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    t_ = time.time()
    D, A = pd.read_pickle(CACHE)
    names, MD, MA = conditions(D, A)
    P = pack(MD)
    sits = D.drop_duplicates("sit").sort_values("date", kind="stable").sit.to_list()
    learn = set(sits[: int(len(sits) * 0.6)])
    isL = D.sit.isin(learn).to_numpy()
    pos = D.pos.to_numpy() == 1
    top, nodes = search(P, pos, isL)
    lab = lambda r: " & ".join(names[x] for x in r if x >= 0)

    def chk(rules, pmask):
        p = f = 0
        for r in rules:
            m = fire(MD, r)
            p += int((m & pmask & ~isL).sum())
            f += int((m & ~isL).sum())
        return p / max(f, 1)

    real = chk(top, pos)
    pr(f"backtest/his_goldmine45.py - {len(D)} candidates, {len(sits)} sittings (picks LEARN {int((pos & isL).sum())}, CHECK "
       f"{int((pos & ~isL).sum())}); 186 conditions, combinations up to 5; rules with >= {MINP} LEARN picks scored: {nodes:,} "
       f"({time.time() - t_:.0f} s)")
    pr(f"\nTOP 20 (picked on LEARN)")
    pr(f"  {'rule':<110} {'LEARN':>12} {'CHECK':>12}")
    for r in top:
        m = fire(MD, r)
        lp, lf = int((m & pos & isL).sum()), int((m & isL).sum())
        cp, cf = int((m & pos & ~isL).sum()), int((m & ~isL).sum())
        pr(f"  {lab(r)[:110]:<110} {lp:3d}/{lf:<4d}{lp / lf * 100:4.0f}% {cp:3d}/{cf:<4d}{cp / max(cf, 1) * 100:4.0f}%")
    pr(f"  top-20 pooled CHECK pick share {real * 100:.1f}% (base {pos[~isL].mean() * 100:.2f}%)")
    rng = np.random.default_rng(180)
    sid = D.sit.to_numpy()
    groups = [np.flatnonzero(sid == s_) for s_ in sits]
    nullv = []
    t1 = time.time()
    for it in range(100):
        pm = np.zeros(len(D), bool)
        for gi in groups:
            pm[rng.choice(gi)] = True
        tn, _ = search(P, pm, isL)
        nullv.append(chk(tn, pm))
        if time.time() - t1 > 2400:
            break
    nullv = np.array(nullv)
    p_null = (nullv >= real).mean()
    pr(f"\nNULL ({len(nullv)} searches with a random 'pick' per sitting): top-20 CHECK share median {np.median(nullv) * 100:.1f}%, "
       f"95th pct {np.quantile(nullv, 0.95) * 100:.1f}%; real {real * 100:.1f}% -> p {p_null:.2f}")
    h1 = set(sorted(A.dday.unique())[: A.dday.nunique() // 2])
    A1 = A.dday.isin(h1).to_numpy()
    rc = A.race.to_numpy()
    pr("\nGOLD CHECK - the top 20 as market rules on 221 days (his sittings out): +-7 race of their firings, first / second half")
    best55 = gold = False
    for r in top:
        m = fire(MA, r)
        w1, w2 = rc[m & A1], rc[m & ~A1]
        if len(w1) >= 30 and len(w2) >= 30:
            best55 |= w1.mean() >= 0.55 and w2.mean() >= 0.55
            gold |= w1.mean() >= 0.60 and w2.mean() >= 0.60 and p_null < 0.05
        pr(f"  {lab(r)[:110]:<110} n {len(w1):5d}/{len(w2):<5d} {w1.mean() * 100 if len(w1) else float('nan'):5.1f}% / "
           f"{w2.mean() * 100 if len(w2) else float('nan'):5.1f}%")
    pr(f"\n  ({time.time() - t_:.0f} s)")
    pr("  PREDICTIONS")
    pr(f"   F1 CHECK inside the null's 95% range -> {'RIGHT' if real <= np.quantile(nullv, 0.95) else 'WRONG'}")
    pr(f"   F2 none of the top 20 >= 55% on both halves -> {'RIGHT' if not best55 else 'WRONG'}")
    pr(f"   F3 no gold mine -> {'RIGHT' if not gold else 'WRONG - GOLD MINE'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
