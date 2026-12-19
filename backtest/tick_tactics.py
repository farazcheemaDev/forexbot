"""s161 - His tactics on TICK data, through the fast engine: s158 re-run right, bigger, and with a luck check (2026-12-12)

THE USER (2026-12-12): "plug the tick data into the engine and run it". The minute-bar engine (nq_tactics16.py) cannot see the tick
features; this feeds it s158's tick moments: every 37 s, 10:00-19:18 New York, 221 Exness USTECm days (train 60 / val 20 / test 20 in time
order) and 120 CME NQ days of 2025 H2 from bought 1-s data (s155; NQ fifths from its own sample, as calibrated in s156).
SAME BLOCKS AS s158: 34 entry calls (chart readings A1-A7 D1-D5 B1-B8 C1-C6 + tick calls T10 T30 T60 T300 FX SW BU F1), as is or flipped;
  368 filters (23 variables incl. pace, V10, BIG5, AGE, RETRACE, N30, ext_age); 6 exits (+-7 race 600 s; +7 at 90 / 120 s; +10 at 300 s;
  +5 at 60 s; +-10 race) from s158's cached outcomes (strategy_analysis/data/his_tactics_pnl.pkl). Costs: Exness 2.16, NQ 0.5 points.
WHAT IS NEW vs s158  (1) fitness and every t = the PER-TRADE net mean with DAY-CLUSTERED errors (s158's day_t was the t of per-day means -
  the day-vote trap found in s160); (2) a bigger search: exhaustive 0-1 filter (150,552 rules) + 20 evolution runs (s158: 10);
  (3) a LUCK CHECK: the identical search on two copies whose outcomes are moved ~37 / 61 sessions away from their features.
SCORE  at most 3 trades a day, 1,800+ s apart (exact seconds, as s158). Train needs >= 40 trades; validation >= 15. Top 200 by train; the
  best on validation is THE pick.
PASS (written before the run) the pick is positive on the Exness TEST days AND on NQ 2025 H2, each with a clustered t >= 2 on >= 20
  trades. Also the share of the top 200 passing both vs the share of 5,000 random rules.
REGISTERED (2026-12-12, before the run)
  K1 the pick does not pass                                                                                       (90%)
  K2 the top 200 pass both no more than twice as often as random rules                                             (85%)
  K3 the null searches' best train t is within 25% of the real search's                                            (70%)
RESULT (2026-12-12, logs/tick_tactics.txt; 523,819 rules in 125 s on 8 cores; the engine reproduced s158's pick to the cent first) -
  NO PASS. The pick (D2 & vs_open <= p10 & 1m_mom60 q1-q2 & 4h_atr q2-q4 & V10 q5, +10 or out at 300 s): train +6.48 pts (52, t 10.2),
  val +4.76 (22, t 2.8), Exness TEST -3.05 (23, t -0.53), NQ 2025 H2 -0.11 (46, t -0.04) (K1 right). Top 200 passing both: 0 of 87;
  random rules 0 of 4,573 (K2 right). K3 WRONG, uninformatively: the best train rule's t is +103 (40 trades, ~14 days, nearly all +10)
  vs the nulls' ~10 - a filter that pins down a handful of DAYS memorises their outcomes together, and the shifted-outcome null splits
  a day's features from its own outcomes, so it cannot reproduce that; for few-trade rules it is a weak luck yardstick. The unseen
  sets decide: nothing carries.
  Engine changes for ticks: spacing is a parameter (exact 1,800 s here; minutes in nq_tactics16), NaN outcomes are skipped before they
  use a day's slot, and a t with ~zero variance is undefined (NaN), not 10^16.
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
import backtest.his_rare_nq2025 as N
import backtest.his_tactics_search as TS
from backtest.nq_tactics16 import eval_rules, trade_values

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "tick_tactics.txt"
EXITS = [e[0] for e in TS.EXITS]
COST = {"train": 2.16, "val": 2.16, "test": 2.16, "nq": 0.5}
NMIN = {"train": 40, "val": 15, "test": 20, "nq": 20}


class TickSearch:
    def __init__(self, P=None):
        E = K.load()
        Q = pd.read_pickle(N.CACHE)
        self.spE, self.spQ = RS.Rare(E), RS.Rare(Q)
        pnl = pd.read_pickle(TS.PNL_CACHE)
        parts = [(s, self.spE.S[s]) for s in ("train", "val", "test")] + [("nq", self.spQ.S["train"])]
        conds, calls, Ps, days, mods, segs = [], [], [], [], [], {}
        a = 0
        for s, D in parts:
            n = len(D["t"])
            conds.append(D["cond"])
            calls.append(D["call"])
            Ps.append(pnl[s] - COST[s])
            days.append(pd.to_datetime(D["day"]).values.astype("datetime64[D]").astype(np.int64).astype(np.int32))
            mods.append(D["t"].astype(np.int32))
            segs[s] = (a, a + n)
            a += n
        self.cond = np.ascontiguousarray(np.concatenate(conds, 1).astype(np.uint8))
        self.call = np.ascontiguousarray(np.concatenate(calls, 1).astype(np.int8))
        self.P = np.ascontiguousarray(np.concatenate(Ps, 2).astype(np.float64)) if P is None else P
        self.day = np.concatenate(days)
        self.mod = np.concatenate(mods)
        self.seg = segs
        self.ncond = self.spE.ncond

    def ev(self, rules, s="train", nmin=None):
        a, b = self.seg[s]
        return eval_rules(np.ascontiguousarray(np.array(rules, np.int64).reshape(-1, 7)), self.cond, self.call, self.P, self.day,
                          self.mod, a, b, NMIN[s] if nmin is None else nmin, 1800)

    def day_t(self, rule, s):
        a, b = self.seg[s]
        v, i = trade_values(np.array(rule, np.int64), self.cond, self.call, self.P, self.day, self.mod, a, b, 1800)
        if len(v) < 3:
            return len(v), np.nan, np.nan
        mu = v.mean()
        g = pd.DataFrame({"d": self.day[i], "e": v - mu}).groupby("d").e.sum()
        G = len(g)
        cv = (g ** 2).sum() * G / (G - 1)
        return len(v), mu, (mu / (np.sqrt(cv) / len(v)) if cv > 1e-9 else np.nan)

    def name(self, r):
        c, f, e = r[:3]
        return (f"{R.CALLS[c]}{'' if f > 0 else ' FLIPPED'}" + "".join(f" & {self.spE.cname(j)}" for j in r[3:] if j >= 0)
                + f" | {EXITS[e]}")

    def shifted(self, lag):
        P = self.P.copy()
        for a, b in self.seg.values():
            P[:, :, a:b] = np.roll(P[:, :, a:b], lag, axis=2)
        return P


def pack(c, f, e, cs):
    cs = sorted(set(int(x) for x in cs))[:4]
    return (c, f, e) + tuple(cs) + (-1,) * (4 - len(cs))


def search(T, seed0, runs=20):
    nc, ne, ncond = len(R.CALLS), len(EXITS), T.ncond
    rules = [pack(c, f, e, cs) for c in range(nc) for f in (-1, 1) for e in range(ne) for cs in [()] + [(j,) for j in range(ncond)]]
    fit = dict(zip(rules, T.ev(rules)[:, 3]))
    for k in range(runs):
        rng = np.random.default_rng(seed0 + k)
        pop = [pack(int(rng.integers(nc)), int(rng.choice([-1, 1])), int(rng.integers(ne)), rng.choice(ncond, int(rng.integers(2, 5)), replace=False))
               for _ in range(400)]
        for _ in range(80):
            new = [r for r in set(pop) if r not in fit]
            if new:
                fit.update(zip(new, T.ev(new)[:, 3]))
            P = sorted(set(pop), key=lambda r: -np.nan_to_num(fit[r], nan=-9))[:100]
            kids = []
            while len(kids) < 300:
                a = P[int(rng.integers(len(P)))]
                c, f, e = a[:3]
                cs = [j for j in a[3:] if j >= 0]
                u = rng.random()
                if u < 0.15:
                    c = int(rng.integers(nc))
                elif u < 0.25:
                    f = -f
                elif u < 0.4:
                    e = int(rng.integers(ne))
                elif cs:
                    cs[int(rng.integers(len(cs)))] = int(rng.integers(ncond))
                    if rng.random() < 0.25 and len(cs) < 4:
                        cs.append(int(rng.integers(ncond)))
                    if rng.random() < 0.15 and len(cs) > 2:
                        cs.pop(int(rng.integers(len(cs))))
                if len(set(cs)) >= 2:
                    kids.append(pack(c, f, e, cs))
            pop = P + kids
    return fit


def passes(T, rules):
    a = T.ev(rules, "test")
    b = T.ev(rules, "nq")
    okn = (a[:, 0] >= 20) & (b[:, 0] >= 20)
    ok = okn & (a[:, 1] > 0) & (a[:, 3] >= 2) & (b[:, 1] > 0) & (b[:, 3] >= 2)
    return ok, okn


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    T = TickSearch()
    pr(f"backtest/tick_tactics.py - moments: {', '.join(f'{k} {b - a}' for k, (a, b) in T.seg.items())}; "
       f"{len(R.CALLS)} calls x 2 x {T.ncond} filters x {len(EXITS)} exits")
    t0 = time.time()
    fit = search(T, 161000)
    pr(f"  rules evaluated: {len(fit)} in {time.time() - t0:.0f} s")
    top = sorted(fit, key=lambda r: -np.nan_to_num(fit[r], nan=-9))[:200]
    pr("\nTRAIN best five (points a trade after costs; clustered t):")
    for r in top[:5]:
        n, m, t = T.day_t(r, "train")
        pr(f"  {m:+.2f} pts x {n} (t {t:+.2f})  {T.name(r)}")
    v = T.ev(top, "val")
    pick = top[int(np.nanargmax(np.nan_to_num(v[:, 3], nan=-9)))]
    pr(f"\nTHE PICK: {T.name(pick)}")
    for s in ("train", "val", "test", "nq"):
        n, m, t = T.day_t(pick, s)
        pr(f"  {s:<5}: {m:+.2f} points a trade after costs on {n} trades (clustered t {t:+.2f})")
    ok, okn = passes(T, [pick])
    pr(f"  -> {'PASS' if ok[0] else 'no pass'}")
    okt, oknt = passes(T, top)
    rng = np.random.default_rng(1610)
    rnd = [pack(int(rng.integers(len(R.CALLS))), int(rng.choice([-1, 1])), int(rng.integers(len(EXITS))),
                rng.choice(T.ncond, int(rng.integers(0, 4)), replace=False)) for _ in range(5000)]
    okr, oknr = passes(T, rnd)
    pr(f"\n  top 200 passing BOTH: {okt.sum()} of {oknt.sum()} with >= 20 trades on both   |   random rules: {okr.sum()} of {oknr.sum()}")
    for r in [r for r, o in zip(top, okt) if o][:8]:
        pr(f"   {T.name(r)}: test {T.day_t(r, 'test')}, NQ {T.day_t(r, 'nq')}")
    best_real = float(np.nanmax(np.nan_to_num([fit[r] for r in top], nan=-9)))
    pr("\nLUCK CHECK (outcomes moved away from their features), identical search:")
    for k, lag in enumerate((37 * 700 + 11, 61 * 700 + 29)):
        TN = TickSearch.__new__(TickSearch)
        TN.__dict__.update(T.__dict__)
        TN.P = T.shifted(lag)
        fn = search(TN, 261000 + 1000 * k)
        tn = sorted(fn, key=lambda r: -np.nan_to_num(fn[r], nan=-9))[:200]
        vn = TN.ev(tn, "val")
        pk = tn[int(np.nanargmax(np.nan_to_num(vn[:, 3], nan=-9)))]
        o, on = passes(TN, tn)
        pr(f"  null {k + 1}: best train t {np.nanmax(np.nan_to_num([fn[r] for r in tn], nan=-9)):+.2f} (real {best_real:+.2f}); "
           f"its pick: test {TN.day_t(pk, 'test')[1]:+.2f} pts, NQ {TN.day_t(pk, 'nq')[1]:+.2f} pts; top 200 passing both {o.sum()}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
