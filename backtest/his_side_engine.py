"""s162 - Can the fast engine predict HIS SIDE? (2026-12-12)

THE USER (2026-12-12): "can we use the engine to predict his side". s158b Part B tried it with 0-1 filters (his later clicks 41.8%,
best score below a shuffled-sides null, p 0.955). The fast engine can search 2-4 filter combinations AND repeat the whole search 200
times on shuffled sides - the only honest yardstick when there are 46 clicks.
DATA  his 46 corrected NASDAQ clicks with tick features (strategy_analysis/data/his_tactics_him_rows.pkl, kind == 'his'): the 34 calls
  and the 368 filters of s158 (edges from the Exness train moments). In time order: the first 30 CHOOSE, the last 16 READ.
SCORE  a rule (call x flip x 0-4 filters) fires at a click when its call is non-zero and its filters hold; it AGREES when its side is his.
  Value per fired click = +1 agree / -1 not; fitness = binomial z = mean x sqrt(n) over the fired early clicks (>= 8 fired;
  a t would be undefined for 8 of 8). Each click is its own
  cluster (no day limit).
SEARCH  exhaustive 0-1 filter (25,092) + 6 evolution runs (2-4 filters) on the early clicks; top 20 read on the later clicks.
NULL  the identical search 200 times with the early clicks' sides flipped at random (same click count, same features).
REGISTERED (2026-12-12, before the run)
  S1 the best early score sits inside the shuffled null (p > 0.05)                                               (85%)
  S2 the top 20 agree with his later clicks 35-65%, inside the null's range for the same statistic                (85%)
RESULT (2026-12-12, logs/his_side_engine.txt; 46 clicks, 200 shuffled-sides searches of the same effort) - THE ENGINE CANNOT PREDICT
  HIS SIDE. The best early rules are 'B1 (the 1-minute chart's trend) & not near yesterday's low': 14 of 14 / 15 of 16 on his first
  30 clicks, 1 of 4 on his last 16. Best early z +3.74 vs the shuffled null's median +3.64 (p 0.48, S1 right): random sides find
  rules this 'perfect'. The top 20 agree with his later clicks 19 of 80 = 23.8%, BELOW the null's 5th percentile (32.7%; p 0.99) - S2
  wrong, in the direction of a reversal: what matched him before August (going with the 1-min trend) is not what he did after
  (cf. s108: his habits drifted). Neither period's pattern carries to the other.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

import backtest.his_rule_search as R
import backtest.his_rare_search as RS
import backtest.his_rare_check as K
from backtest.his_tactics_him import CACHE as ROWS, matrices
from backtest.nq_tactics16 import eval_rules, trade_values

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_side_engine.txt"
RUNS = 6


def pack(c, f, cs):
    cs = sorted(set(int(x) for x in cs))[:4]
    return (c, f, 0) + tuple(cs) + (-1,) * (4 - len(cs))


class Side:
    def __init__(self, sides):
        F = pd.read_pickle(ROWS)
        H = F[F.kind == "his"].sort_values("click", kind="stable").reset_index(drop=True)
        sp = RS.Rare(K.load())
        cond, call = matrices(sp, H)
        self.sp, self.H = sp, H
        self.cond = np.ascontiguousarray(cond.astype(np.uint8))
        self.call = np.ascontiguousarray(call.astype(np.int8))
        self.n = len(H)
        self.cut = 30
        self.day = np.arange(self.n, dtype=np.int32)          # each click its own cluster
        self.mod = np.zeros(self.n, np.int32)
        self.set_sides(sides if sides is not None else H.side.to_numpy())

    def set_sides(self, s):
        self.sides = np.asarray(s, float)
        self.P = np.ascontiguousarray(np.stack([self.sides, -self.sides])[None, :, :].astype(np.float64))

    def ev(self, rules, part="early", nmin=8):
        a, b = (0, self.cut) if part == "early" else (self.cut, self.n)
        r = eval_rules(np.ascontiguousarray(np.array(rules, np.int64).reshape(-1, 7)), self.cond, self.call, self.P, self.day,
                       self.mod, a, b, 1, 0)
        z = np.nan_to_num(r[:, 1]) * np.sqrt(r[:, 0])          # binomial z of agreement (+-1 values; var 1 under chance)
        r[:, 3] = np.where(r[:, 0] >= nmin, z, -9.0)
        return r


def search(S, seed0, runs=10):
    nc, ncond = len(R.CALLS), S.sp.ncond
    rules = [pack(c, f, cs) for c in range(nc) for f in (-1, 1) for cs in [()] + [(j,) for j in range(ncond)]]
    fit = dict(zip(rules, S.ev(rules)[:, 3]))
    for k in range(runs):
        rng = np.random.default_rng(seed0 + k)
        pop = [pack(int(rng.integers(nc)), int(rng.choice([-1, 1])), rng.choice(ncond, int(rng.integers(2, 5)), replace=False)) for _ in range(300)]
        for _ in range(40):
            new = [r for r in set(pop) if r not in fit]
            if new:
                fit.update(zip(new, S.ev(new)[:, 3]))
            P = sorted(set(pop), key=lambda r: -np.nan_to_num(fit[r], nan=-9))[:75]
            kids = []
            while len(kids) < 225:
                a = P[int(rng.integers(len(P)))]
                c, f = a[0], a[1]
                cs = [j for j in a[3:] if j >= 0]
                u = rng.random()
                if u < 0.15:
                    c = int(rng.integers(nc))
                elif u < 0.25:
                    f = -f
                elif cs:
                    cs[int(rng.integers(len(cs)))] = int(rng.integers(ncond))
                    if rng.random() < 0.25 and len(cs) < 4:
                        cs.append(int(rng.integers(ncond)))
                    if rng.random() < 0.15 and len(cs) > 2:
                        cs.pop(int(rng.integers(len(cs))))
                if len(set(cs)) >= 2:
                    kids.append(pack(c, f, cs))
            pop = P + kids
    top = sorted(fit, key=lambda r: -np.nan_to_num(fit[r], nan=-9))[:20]
    best = float(np.nan_to_num(fit[top[0]], nan=-9))
    late = S.ev(top, "late", 1)
    k = int(np.nansum(late[:, 0]))
    agree = float(np.nansum(late[:, 0] * (np.nan_to_num(late[:, 1]) + 1) / 2))
    return best, top, k, agree


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    S = Side(None)
    pr(f"backtest/his_side_engine.py - {S.n} clicks ({S.cut} choose / {S.n - S.cut} read), {len(R.CALLS)} calls x 2 x {S.sp.ncond} filters")
    t0 = time.time()
    best, top, k, agree = search(S, 162000, runs=RUNS)
    pr(f"  real search in {time.time() - t0:.0f} s: best early t {best:+.2f}")
    e = S.ev(top, "early", 1)
    l = S.ev(top, "late", 1)
    for r, x, y in list(zip(top, e, l))[:8]:
        c, f = r[0], r[1]
        nm = f"{R.CALLS[c]}{'' if f > 0 else ' FLIPPED'}" + "".join(f" & {S.sp.cname(j)}" for j in r[3:] if j >= 0)
        pr(f"   {nm}: early {int(round(x[0] * (x[1] + 1) / 2))}/{int(x[0])} agree | later "
           f"{int(round(y[0] * (np.nan_to_num(y[1]) + 1) / 2))}/{int(y[0])}")
    pr(f"  top 20 on his LATER clicks, pooled: {agree:.0f}/{k} = {agree / max(k, 1) * 100:.1f}% agree")
    rng = np.random.default_rng(1620)
    real_sides = S.sides.copy()
    nb, nl = [], []
    for i in range(200):
        s = real_sides.copy()
        flip = rng.random(S.cut) < 0.5
        s[:S.cut][flip] *= -1
        S.set_sides(s)
        b, _, kk, aa = search(S, 362000 + 100 * i, runs=RUNS)
        nb.append(b)
        nl.append(aa / max(kk, 1))
        if i % 25 == 0:
            print(f"    null {i}/200", flush=True)
    S.set_sides(real_sides)
    nb, nl = np.array(nb), np.array(nl)
    pr(f"\n  NULL (200 searches, early sides shuffled; the same search effort):")
    pr(f"    best early t: median {np.median(nb):+.2f}, 95th {np.quantile(nb, 0.95):+.2f}; real {best:+.2f} -> p = {(nb >= best).mean():.3f}")
    pr(f"    later agreement of the top 20: median {np.median(nl) * 100:.1f}%, 5th-95th {np.quantile(nl, 0.05) * 100:.1f}-{np.quantile(nl, 0.95) * 100:.1f}%; "
       f"real {agree / max(k, 1) * 100:.1f}% -> p = {(nl >= agree / max(k, 1)).mean():.3f}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
