"""s152 - EVERY COMBINATION: an evolutionary search over all the leads (2026-12-11)

THE USER (2026-12-11): "build and run it - I don't want any stone unturned, everything we have tested with even a little lead,
every possible combination of leads, him and everything."
BUILDING BLOCKS (all computed at the decision second, from data closed before it)
  CALLS (a side: +1 buy / -1 sell / 0 none), 34: the 26 chart readings of s133 (4h A1-A7, day D1-D5, 1-minute B1-B8, links C1-C6),
    the tick moves over the last 10 / 30 / 60 / 300 s (T10..T300), fade the last 3-minute extreme (FX, s148), the sweep reclaim side
    (SW, s149), the last big 30-s burst's side (BU, s138), the forming 1-minute candle so far (F1).
  CONDITIONS, 23 values x 14 quintile ranges = 322: distance to the 4h resistance / support, to yesterday's high / low, to the 1-minute
    swing high / low, vs today's open, vs VWAP; 4h RSI, 1-minute RSI, 15- and 60-minute momentum, 4h ATR, |60-s move|; age of the
    last 3-minute extreme, V10, BIG5, burst AGE, RETRACE, N30 (s138); tick pace last 10 s vs the 60 s before; second of the minute;
    time of day.
  RULE = a call, used as it is or flipped, AND 0-3 conditions. Fires where the call is not 0 and every condition holds.
OUTCOME  +7 before -7 within 600 s on the tick mid (a resolved race; 'neither' left out), as in every study of him.
MOMENTS  market: every 37 s from 10:00 to 19:18 New York on 225 days, never within 20 minutes of his clicks. His: the clicks with
  tick data in that window. Days split in time order: TRAIN 60% / VALIDATION 20% / TEST 20%; his clicks by the same day split.
SEARCH   (1) EXHAUSTIVE: every call x flip x (no condition or one) = 21,964 rules. (2) EVOLUTION for 2-3 conditions: population
  400, 60 generations, 5 independent runs per objective (mutation: swap a call / flip / a condition; crossover of conditions).
OBJECTIVES  M money: train market win z (fired >= 300). H him: agreement z at his train clicks (fired >= 4) + market z (fired >= 150).
  I imitate: his agreement z with fired >= 6 at his clicks, no market term.
SELECTION  each objective's top 100 by train, the best ON VALIDATION is the one rule read on TEST - once. Plus how the top 100 do on
  test (the overfit picture).
PASS (written before the run)  the selected rule's test win >= 57% (the spread's break-even on a +-7 race, roughly) with a
  day-clustered t >= 2 on >= 200 test races; for H / I also agreement with his side at his test clicks above 50%.
REGISTERED (2026-12-11, before the run)
  G1 every objective's train winners look strong (train win 56-65% or his agreement 80-100%)          (90%)
  G2 no selected rule passes on TEST: test win 48-54%                                                (90%)
  G3 the imitate rules agree with his TEST clicks 35-65%                                             (85%)

RESULT (2026-12-11, logs/his_rule_search.txt; 99,690 / 34,745 / 34,040 market moments, 27 / 4 / 15 of his clicks; ~77,000 rules
  per objective) - NO PASS. Train winners looked strong (money 66-69%, imitate 12 of 12 of his clicks; G1 right). Selected on
  validation, read on TEST: money 51.7% (t +0.43), him + money 51.4% and 4 of 9 of his test clicks, imitate 51.0% and 1 of 4 (G2, G3
  right). One cluster looked alive (the money objective's top 100: test median 55.7%); his_rule_check.py: it fires on 2 test days and
  0 fresh days, and counted one race a day it wins 37.5% (train) / 40% (val) - the overlap of 37-s moments made it. Dead.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid, T_END, day_state, read
from backtest.his_chart_link import Charts
from backtest.his_event_clusters import extreme
from backtest.his_sweep_start import sweep

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_rule_search.txt"
CACHE = ROOT / "strategy_analysis" / "data" / "his_rule_search_moments.pkl"
CHART_CALLS = [f"A{i}" for i in range(1, 8)] + [f"D{i}" for i in range(1, 6)] + [f"B{i}" for i in range(1, 9)] + [f"C{i}" for i in range(1, 7)]
TICK_CALLS = ["T10", "T30", "T60", "T300", "FX", "SW", "BU", "F1"]
CALLS = CHART_CALLS + TICK_CALLS
VARS = ["d_4h_res", "d_4h_sup", "d_y_high", "d_y_low", "d_1m_res", "d_1m_sup", "vs_open", "vs_vwap", "4h_rsi", "1m_rsi",
        "1m_mom15", "1m_mom60", "4h_atr", "abs_m60", "ext_age", "V10", "BIG5", "AGE", "RETRACE", "N30", "pace", "sec", "tod"]
RANGES = [(a, b) for a in range(5) for b in range(a, 5) if (a, b) != (0, 4)]


def ny0(day) -> int:
    """unix second of 09:30 New York on that date"""
    return int(pd.Timestamp(f"{pd.Timestamp(day).date()} 09:30", tz="America/New_York").tz_convert("UTC").value // 10**9)


def moment(C, g, cnt, st, day0, t):
    a = C.at(day0 + t)
    if a is None:
        return None
    calls, v = a
    if not np.isfinite(g[t - 300:t + 1]).all():
        return None
    rd = read(g, *st, t)
    if rd is None:
        return None
    row = {k: calls.get(k, 0) for k in CHART_CALLS}
    for k, w in (("T10", 10), ("T30", 30), ("T60", 60), ("T300", 300)):
        row[k] = int(np.sign(g[t] - g[t - w]))
    e = extreme(g, t)
    row["FX"] = e[1] if e else 0
    sw = sweep(g, t, 5)
    row["SW"] = sw[0] if sw else 0
    row["BU"] = int(rd.get("b", 0))
    row["F1"] = int(np.sign(g[t] - g[t - (t % 60)])) if t % 60 else 0
    p = v["price"]
    row.update({"d_4h_res": v["4h_res"] - p, "d_4h_sup": p - v["4h_sup"], "d_y_high": v["y_high"] - p, "d_y_low": p - v["y_low"],
                "d_1m_res": v["1m_res"] - p, "d_1m_sup": p - v["1m_sup"], "vs_open": p - v["today_open"], "vs_vwap": p - v["vwap"],
                "4h_rsi": v["4h_rsi"], "1m_rsi": v["1m_rsi"], "1m_mom15": v["1m_mom15"], "1m_mom60": v["1m_mom60"],
                "4h_atr": v["4h_atr"], "abs_m60": abs(g[t] - g[t - 60]), "ext_age": e[0] if e else np.nan,
                "V10": rd["V10"], "BIG5": rd["BIG5"], "AGE": rd["AGE"], "RETRACE": rd["RETRACE"], "N30": rd["N30"],
                "pace": np.log((cnt[t - 10:t].sum() + 1) / (cnt[t - 70:t - 10].sum() / 6 + 1)), "sec": t % 60, "tod": t})
    return row


def race_lab(g, t):
    p = g[t + 1:t + 601] - g[t]
    up, dn = np.flatnonzero(p >= 7), np.flatnonzero(p <= -7)
    if len(up) and (not len(dn) or up[0] < dn[0]):
        return 1
    return -1 if len(dn) else 0


class Space:
    def __init__(self, M, H):
        self.M, self.H = M, H
        tr = M[M.split == "train"]
        self.edges = {v: np.nanquantile(tr[v].to_numpy(float), [0.2, 0.4, 0.6, 0.8]) for v in VARS}
        self.cm = {s: self.cond_matrix(M[M.split == s]) for s in ("train", "val", "test")}
        self.ch = {s: self.cond_matrix(H[H.split == s]) for s in ("train", "val", "test")}
        self.km = {s: M[M.split == s][CALLS].to_numpy(np.int8).T for s in ("train", "val", "test")}
        self.kh = {s: H[H.split == s][CALLS].to_numpy(np.int8).T for s in ("train", "val", "test")}
        self.ym = {s: M[M.split == s].lab.to_numpy() for s in ("train", "val", "test")}
        self.dm = {s: M[M.split == s].day.to_numpy() for s in ("train", "val", "test")}
        self.sh = {s: H[H.split == s].side.to_numpy() for s in ("train", "val", "test")}

    def cond_matrix(self, F):
        out = []
        for v in VARS:
            x = F[v].to_numpy(float)
            q = np.where(np.isfinite(x), np.searchsorted(self.edges[v], x), -1)
            for a, b in RANGES:
                out.append((q >= a) & (q <= b))
        return np.array(out, bool)

    def fire(self, rule, s, his=False):
        c, f, conds = rule
        side = (self.kh if his else self.km)[s][c].astype(np.int8) * f
        m = side != 0
        cm = (self.ch if his else self.cm)[s]
        for j in conds:
            m &= cm[j]
        return side, m

    def market(self, rule, s):
        side, m = self.fire(rule, s)
        y = self.ym[s]
        m = m & (y != 0)
        n = int(m.sum())
        w = int((side[m] == y[m]).sum())
        return n, w, m, side

    def his(self, rule, s):
        side, m = self.fire(rule, s, True)
        k = int(m.sum())
        return k, int((side[m] == self.sh[s][m]).sum())

    def fitness(self, rule, obj, s="train"):
        n, w, _, _ = self.market(rule, s)
        k, a = self.his(rule, s)
        zm = (w - n / 2) / np.sqrt(n / 4) if n else 0.0
        zh = (a - k / 2) / np.sqrt(k / 4) if k else 0.0
        if obj == "M":
            return zm if n >= (300 if s == "train" else 100) else -9
        if obj == "H":
            return zm + zh if n >= (150 if s == "train" else 50) and k >= (4 if s == "train" else 1) else -9
        return zh if k >= (6 if s == "train" else 1) else -9


def name(rule):
    c, f, conds = rule
    txt = f"{CALLS[c]}{'' if f > 0 else ' FLIPPED'}"
    for j in conds:
        v, (a, b) = VARS[j // len(RANGES)], RANGES[j % len(RANGES)]
        txt += f" & {v} in q{a + 1}-q{b + 1}"
    return txt


def evolve(sp, obj, seed, pop=400, gens=60):
    rng = np.random.default_rng(seed)
    nc, ncond = len(CALLS), len(VARS) * len(RANGES)

    def rnd():
        return (int(rng.integers(nc)), int(rng.choice([-1, 1])), tuple(sorted(rng.choice(ncond, int(rng.integers(2, 4)), replace=False))))

    def mutate(r):
        c, f, cs = r
        u = rng.random()
        if u < 0.25:
            c = int(rng.integers(nc))
        elif u < 0.4:
            f = -f
        else:
            cs = list(cs)
            cs[int(rng.integers(len(cs)))] = int(rng.integers(ncond))
            if rng.random() < 0.2 and len(cs) < 3:
                cs.append(int(rng.integers(ncond)))
            if rng.random() < 0.1 and len(cs) > 2:
                cs.pop(int(rng.integers(len(cs))))
            cs = tuple(sorted(set(cs)))
        return (c, f, cs)

    P = [rnd() for _ in range(pop)]
    seen = {}
    for _ in range(gens):
        for r in P:
            if r not in seen:
                seen[r] = sp.fitness(r, obj)
        P = sorted(set(P), key=lambda r: -seen[r])[:pop // 4]
        kids = []
        while len(kids) < pop - len(P):
            a, b = P[int(rng.integers(len(P)))], P[int(rng.integers(len(P)))]
            if rng.random() < 0.3:
                cs = tuple(sorted(set(a[2][:1] + b[2][1:])))
                kid = (a[0], a[1], cs if len(cs) >= 1 else a[2])
            else:
                kid = mutate(a)
            kids.append(kid)
        P = P + kids
    return seen


def test_read(sp, rule, pr, label):
    n, w, m, side = sp.market(rule, "test")
    y, d = sp.ym["test"], sp.dm["test"]
    win = (side == y)[m]
    dd = pd.Series(win.astype(float)).groupby(d[m]).mean()
    t = (dd.mean() - 0.5) / (dd.std() / np.sqrt(len(dd))) if len(dd) > 2 else 0.0
    k, a = sp.his(rule, "test")
    pas = n >= 200 and w / max(n, 1) >= 0.57 and t >= 2
    pr(f"  {label}: {name(rule)}")
    pr(f"     TEST market: {w}/{n} = {w / max(n, 1) * 100:.1f}% (day-clustered t {t:+.2f})   his test clicks: {a} of {k} agree   "
       f"-> {'PASS' if pas else 'no pass'}")


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    X, TK = trades(), ticks()
    C = Charts()
    days = sorted(TK)
    split = {d: ("train" if i < 0.6 * len(days) else "val" if i < 0.8 * len(days) else "test") for i, d in enumerate(days)}
    clicks = {}
    for r in X.itertuples():
        clicks.setdefault(r.d, []).append((int(r.t), int(r.s)))
    MR, HR = [], []
    for i, d in enumerate(days):
        ts, mid = TK[d][0], TK[d][1]
        g = grid(ts, mid)
        st = day_state(g)
        sec = np.floor(ts).astype(np.int64)
        cnt = np.bincount(sec[(sec >= 0) & (sec < len(g))], minlength=len(g)).astype(float)
        d0 = ny0(d)
        cl = clicks.get(d, [])
        for t in range(1800, T_END - 700, 37):
            if any(abs(t - x) <= 1200 for x, _ in cl):
                continue
            row = moment(C, g, cnt, st, d0, t)
            if row is None:
                continue
            row.update(day=str(d)[:10], split=split[d], lab=race_lab(g, t))
            MR.append(row)
        for t, s in cl:
            if 1800 <= t <= T_END - 700:
                row = moment(C, g, cnt, st, d0, t)
                if row is not None:
                    row.update(day=str(d)[:10], split=split[d], side=s)
                    HR.append(row)
        if i % 25 == 0:
            print(f"  day {i + 1}/{len(days)}  market moments {len(MR)}", flush=True)
    M, H = pd.DataFrame(MR), pd.DataFrame(HR)
    pd.to_pickle((M, H), CACHE)
    pr(f"backtest/his_rule_search.py - {len(CALLS)} calls x 2 x {len(VARS) * len(RANGES)} conditions")
    for s in ("train", "val", "test"):
        mm = M[M.split == s]
        pr(f"  {s}: {len(mm)} market moments ({(mm.lab != 0).mean() * 100:.0f}% resolved), {int((H.split == s).sum())} of his clicks")
    sp = Space(M, H)
    nc, ncond = len(CALLS), len(VARS) * len(RANGES)
    for obj, title in (("M", "MONEY (win on market days)"), ("H", "HIM + MONEY"), ("I", "IMITATE HIM")):
        pr(f"\n=== OBJECTIVE {title} ===")
        allr = {}
        for c in range(nc):
            for f in (-1, 1):
                for cs in [()] + [(j,) for j in range(ncond)]:
                    r = (c, f, cs)
                    allr[r] = sp.fitness(r, obj)
        pr(f"  exhaustive 0-1 condition rules: {len(allr)}")
        for seed in range(5):
            allr.update(evolve(sp, obj, 1000 * seed + ord(obj)))
        pr(f"  rules evaluated in all (incl. 5 evolution runs): {len(allr)}")
        top = sorted(allr, key=lambda r: -allr[r])[:100]
        tr = [sp.market(r, "train") for r in top[:5]]
        for r, (n, w, _, _) in zip(top[:5], tr):
            k, a = sp.his(r, "train")
            pr(f"   train best: {name(r)}  | market {w}/{n} = {w / max(n, 1) * 100:.1f}% | his {a} of {k}")
        vfit = {r: sp.fitness(r, obj, "val") for r in top}
        best = max(top, key=lambda r: vfit[r])
        n, w, _, _ = sp.market(best, "val")
        k, a = sp.his(best, "val")
        pr(f"  chosen on VALIDATION: market {w}/{n} = {w / max(n, 1) * 100:.1f}%, his {a} of {k}")
        test_read(sp, best, pr, "SELECTED")
        ts_ = []
        for r in top:
            n, w, _, _ = sp.market(r, "test")
            if n >= 50:
                ts_.append(w / n)
        if ts_:
            pr(f"  the top 100 (by train) on TEST: median win {np.median(ts_) * 100:.1f}%, best {max(ts_) * 100:.1f}%, "
               f"share above 57%: {np.mean(np.array(ts_) >= 0.57) * 100:.0f}%")
    pr("\nbase rate: a random side wins 50% of resolved races on the mid; the spread makes ~57% the break-even")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
