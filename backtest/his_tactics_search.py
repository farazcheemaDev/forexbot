"""s158 - Simulations of every combination of his tactics, ENTRY x FILTERS x EXIT, scored in points after costs (2026-12-12)

THE USER (2026-12-12): "run simulations of all the possible combinations of his tactics and stuff until you find one good".
'Until one is good' guarantees a winner by luck (s154 -> s155 showed it: 74% on 2026, 50% on 2025). So the search is as wide as
the budget allows, but a winner COUNTS only if it passes TWO sets it never touched: the 2026 Exness TEST days and CME NQ 2025 H2.
ENTRY  a call (34: his tactics - with the 4h trend, buy the dip in the trend (C1), with / against the last 10-300 s push, fade or
  re-join the last 3-min extreme (FX / flipped), a sweep's reclaim or its second push (SW / flipped), fade a 1m or 4h level or
  follow its break (B7, B8, A6, A7, C3, C4), burst side, forming candle, ...) used as is or flipped, AND 0-4 filters (368: his
  timing, pace, pullback, extreme age, distance to every level, RSI, momentum, ATR, time of day ...).
EXIT   E1 +-7 race (600 s)  E2 +7 or out at 90 s, no stop  E3 +7 or out at 120 s  E4 +10 or out at 300 s  E5 +5 or out at 60 s
       E6 +-10 race (600 s). Unresolved -> the price at the time limit.
SCORE  points a trade after costs (Exness 2.16 = its median spread; NQ 0.5 = one tick in and out), at most 3 trades a day, 30+ min
  apart; fitness = t of the mean (>= 25 train trades).
SEARCH exhaustive for 0-1 filter x 6 exits, then 10 evolution runs (2-4 filters, exit mutates too). Exness days in time order
  60 / 20 / 20 (train / validation / test). Top 200 by train; the best on validation is THE pick.
PASS (written before the run) the pick is positive after costs on the Exness TEST days AND on NQ 2025 H2, each with a day-clustered
  t >= 2 on >= 20 trades. Also: how many of the top 200 pass both (luck would give ~1-3%).
REGISTERED (2026-12-12, before the run)
  T1 train winners look good: +2 to +6 points a trade after costs                                              (85%)
  T2 the pick does not pass both                                                                               (90%)
  T3 under 5% of the top 200 pass both                                                                          (85%)
RESULT (2026-12-12, logs/his_tactics_search.txt; 319,468 combinations; re-run with the same seeds reproduced the log exactly and
  saved the top 200 to strategy_analysis/data/his_tactics_top200.pkl) - NO PASS. Train winners hit the +10 target on EVERY trade
  (+7.84 after the spread, t absurd): memorised. The pick (A1 & d_y_low q5 & 4h_atr >= p90 & V10 q2-q5 & pace q1-q4, exit +10 /
  300 s): train +7.54 (28), val +7.84 (12), Exness TEST +1.56 (18, day t +0.50), NQ 2025 H2 -11.33 (30, t -1.32). Of the top
  200, 33 have >= 20 trades on both sets, 0 pass both. T2, T3 right; T1 wrong in the flattering direction (+7.8, not +2..+6).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

import backtest.his_rule_search as R
import backtest.his_rare_search as S
import backtest.his_rare_check as K
import backtest.his_rare_nq2025 as N
from backtest.his_decompose import ticks
from backtest.his_burst_phase import grid, T_END

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_tactics_search.txt"
PNL_CACHE = ROOT / "strategy_analysis" / "data" / "his_tactics_pnl.pkl"
TOP_CACHE = ROOT / "strategy_analysis" / "data" / "his_tactics_top200.pkl"
EXITS = [("E1 +-7 race", 7, 7, 600), ("E2 +7 / 90 s", 7, None, 90), ("E3 +7 / 120 s", 7, None, 120),
         ("E4 +10 / 300 s", 10, None, 300), ("E5 +5 / 60 s", 5, None, 60), ("E6 +-10 race", 10, 10, 600)]


def exit_pnl(p, tp, sl, L):
    up = np.flatnonzero(p[:L] >= tp)
    if sl is not None:
        dn = np.flatnonzero(p[:L] <= -sl)
        if len(dn) and (not len(up) or dn[0] < up[0]):
            return -float(sl)
    if len(up):
        return float(tp)
    return float(p[min(L, len(p)) - 1])


def pnl_arrays(F, gridfn):
    """(n_exits, 2 sides [buy, sell], n) points before costs, aligned to Rare._split order (day, t)"""
    F = F.sort_values(["day", "t"], kind="stable")
    out = np.full((len(EXITS), 2, len(F)), np.nan)
    days, ts = F.day.to_numpy(), F.t.to_numpy()
    for i in range(len(F)):
        g = gridfn(days[i])
        t = int(ts[i])
        seg = g[t + 1:t + 601] - g[t]
        if len(seg) < 600 or not np.isfinite(seg).all():
            continue
        for e, (_, tp, sl, L) in enumerate(EXITS):
            out[e, 0, i] = exit_pnl(seg, tp, sl, L)
            out[e, 1, i] = exit_pnl(-seg, tp, sl, L)
        if i % 20000 == 0:
            print(f"    pnl {i}/{len(F)}", flush=True)
    return out


class Tactics:
    def __init__(self, sp, pnl, cost):
        self.sp, self.pnl, self.cost = sp, pnl, cost

    def trades(self, rule, s):
        c, f, cs, e = rule
        D = self.sp.S[s]
        side = D["call"][c] * f
        m = side != 0
        for j in cs:
            m &= D["cond"][j]
        P = self.pnl[s][e]
        val = np.where(side > 0, P[0], P[1])
        m &= np.isfinite(val)
        idx = np.flatnonzero(m)
        kept, last_day, last_t, n = [], None, -10**9, 0
        for i in idx:
            if D["day"][i] != last_day:
                last_day, n, last_t = D["day"][i], 0, -10**9
            if n < S.PER_DAY and D["t"][i] - last_t >= S.SPACING:
                kept.append(i)
                n += 1
                last_t = D["t"][i]
        kept = np.array(kept, int)
        return kept, (val[kept] - self.cost[s]) if len(kept) else np.array([])

    def fit(self, rule, s="train", nmin=25):
        k, v = self.trades(rule, s)
        if len(v) < nmin or v.std() == 0:
            return -9.0
        return v.mean() / (v.std() / np.sqrt(len(v)))

    def day_t(self, rule, s):
        k, v = self.trades(rule, s)
        if len(v) < 3:
            return len(v), (v.mean() if len(v) else np.nan), np.nan
        dd = pd.Series(v).groupby(self.sp.S[s]["day"][k]).mean()
        t = dd.mean() / (dd.std() / np.sqrt(len(dd))) if len(dd) > 2 and dd.std() > 0 else np.nan
        return len(v), v.mean(), t


def evolve(T, seed, pop=400, gens=80):
    rng = np.random.default_rng(seed)
    nc, ncond, ne = len(R.CALLS), T.sp.ncond, len(EXITS)

    def rnd():
        return (int(rng.integers(nc)), int(rng.choice([-1, 1])), tuple(sorted(rng.choice(ncond, int(rng.integers(2, 5)), replace=False))),
                int(rng.integers(ne)))

    def mutate(r):
        c, f, cs, e = r
        u = rng.random()
        if u < 0.15:
            c = int(rng.integers(nc))
        elif u < 0.25:
            f = -f
        elif u < 0.4:
            e = int(rng.integers(ne))
        else:
            cs = list(cs)
            cs[int(rng.integers(len(cs)))] = int(rng.integers(ncond))
            if rng.random() < 0.25 and len(cs) < 4:
                cs.append(int(rng.integers(ncond)))
            if rng.random() < 0.15 and len(cs) > 2:
                cs.pop(int(rng.integers(len(cs))))
            cs = tuple(sorted(set(cs)))
        return (c, f, cs, e)

    P = [rnd() for _ in range(pop)]
    seen = {}
    for _ in range(gens):
        for r in P:
            if r not in seen:
                seen[r] = T.fit(r)
        P = sorted(set(P), key=lambda r: -seen[r])[:pop // 4]
        kids = []
        while len(kids) < pop - len(P):
            a, b = P[int(rng.integers(len(P)))], P[int(rng.integers(len(P)))]
            if rng.random() < 0.3:
                cs = tuple(sorted(set(a[2][:2] + b[2][2:])))
                kids.append((a[0], a[1], cs if len(cs) >= 2 else a[2], b[3]))
            else:
                kids.append(mutate(a))
        P = P + kids
    return seen


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    E = K.load()
    Q = pd.read_pickle(N.CACHE)
    spE = S.Rare(E)
    spQ = S.Rare(Q)                                  # NQ fifths from its own sample (as calibrated in s156)
    if PNL_CACHE.exists():
        pnl = pd.read_pickle(PNL_CACHE)
    else:
        TK = ticks()
        key = {str(d)[:10]: d for d in TK}
        GE = {}

        def gE(day):
            if day not in GE:
                GE.clear()
                GE[day] = grid(TK[key[day]][0], TK[key[day]][1])
            return GE[day]

        ts, px, _ = N.seconds()
        GN = {}

        def gN(day):
            if day not in GN:
                GN.clear()
                d0 = R.ny0(pd.Timestamp(day))
                m = (ts >= d0 - 60) & (ts <= d0 + T_END + 700)
                GN[day] = grid((ts[m] - d0).astype(float), px[m])
            return GN[day]

        pnl = {s: pnl_arrays(E[E.split == s], gE) for s in ("train", "val", "test")}
        pnl["nq"] = pnl_arrays(Q, gN)
        pd.to_pickle(pnl, PNL_CACHE)
    spE.S["nq"] = spQ.S["train"]
    T = Tactics(spE, pnl, {"train": 2.16, "val": 2.16, "test": 2.16, "nq": 0.5})
    pr(f"backtest/his_tactics_search.py - {len(R.CALLS)} entry tactics x flip x {spE.ncond} filters x {len(EXITS)} exits")
    allr = {}
    for c in range(len(R.CALLS)):
        for f in (-1, 1):
            for e in range(len(EXITS)):
                allr[(c, f, (), e)] = T.fit((c, f, (), e))
                for j in range(spE.ncond):
                    allr[(c, f, (j,), e)] = T.fit((c, f, (j,), e))
        print(f"  exhaustive: call {c + 1}/{len(R.CALLS)}", flush=True)
    pr(f"  exhaustive 0-1 filter rules: {len(allr)}")
    for seed in range(10):
        allr.update(evolve(T, 158000 + seed))
        print(f"  evolution {seed + 1}/10: {len(allr)}", flush=True)
    pr(f"  combinations evaluated: {len(allr)}")

    def name(r):
        c, f, cs, e = r
        return (f"{R.CALLS[c]}{'' if f > 0 else ' FLIPPED'}" + "".join(f" & {spE.cname(j)}" for j in cs) + f"  | exit {EXITS[e][0]}")

    top = sorted(allr, key=lambda r: -allr[r])[:200]
    pd.to_pickle([(r, allr[r]) for r in top], TOP_CACHE)
    pr("\nTRAIN best five (points a trade after the 2.16 spread):")
    for r in top[:5]:
        n, m, t = T.day_t(r, "train")
        pr(f"  {m:+.2f} pts x {n} (day t {t:+.1f})  {name(r)}")
    pick = max(top, key=lambda r: T.fit(r, "val", 8))
    pr(f"\nTHE PICK (best of the top 200 on validation): {name(pick)}")
    ok = True
    for s in ("train", "val", "test", "nq"):
        n, m, t = T.day_t(pick, s)
        pr(f"  {s:<5}: {m:+.2f} points a trade after costs on {n} trades (day t {t:+.2f})")
        if s in ("test", "nq"):
            ok &= n >= 20 and m > 0 and np.nan_to_num(t) >= 2
    pr(f"  -> {'PASS' if ok else 'no pass'}")
    both, nboth = 0, 0
    for r in top:
        a = T.day_t(r, "test")
        b = T.day_t(r, "nq")
        if a[0] >= 20 and b[0] >= 20:
            nboth += 1
            if a[1] > 0 and np.nan_to_num(a[2]) >= 2 and b[1] > 0 and np.nan_to_num(b[2]) >= 2:
                both += 1
                pr(f"  passes both: {name(r)}  test {a[1]:+.2f} (t {a[2]:+.1f}, {a[0]})  NQ {b[1]:+.2f} (t {b[2]:+.1f}, {b[0]})")
    pr(f"\nof the top 200 by train, {nboth} have >= 20 trades on both; {both} pass both")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
