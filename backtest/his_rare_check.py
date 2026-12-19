"""s154b - The rare-setup PASS checked hard before it is believed (2026-12-12)

his_rare_search.py's registered selection passed on TEST: C2 & d_y_high q2-q3 & V10 q1-q3 & BIG5 q1-q2 & pace q5 -> 25 of 34.
Every large improvement in this repo was a bug until proven otherwise. Checks (predictions first):
  1 concentration: test trades by day, by side, by week; without the best 3 days
  2 the same rule FLIPPED must lose about as much (a mirror); the same moments with a random side ~50%
  3 robustness: drop each condition in turn; widen each range by one fifth
  4 the test period itself: do the top 200 / C2 alone / random rules from the search do unusually well there (a period where
    trend-agreement simply paid)?
  5 FRESH days never in any file (2026-11-23 .. 12-04, MT5 ticks): the frozen rule, quantile edges from train
  6 the rule in points: mean points at +90 s and +300 s his... the rule's way, minus the 2.16-point spread
REGISTERED (2026-12-12, before the checks)
  P1 the test result rests on few days: the best 3 days carry >= 40% of the wins                                    (55%)
  P2 dropping any one condition moves the test win under 60%                                                       (60%)
  P3 C2 alone with the same trade spacing does unusually well on the test days (>= 55%): a trending period         (60%)
  P4 fresh days: fewer than 8 trades, cannot conclude                                                               (70%)
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
from scipy import stats

import backtest.his_rare_search as S
import backtest.his_rule_search as R
from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid

LOG = R.ROOT / "logs" / "his_rare_check.txt"
FRESH = R.ROOT / "strategy_analysis" / "data" / "his_rare_fresh_moments.pkl"


def load():
    M, _ = pd.read_pickle(R.CACHE)
    M = M[~((M.t >= S.BREAK[0]) & (M.t <= S.BREAK[1]))]
    X = trades()
    drop = np.zeros(len(M), bool)
    for r in X.itertuples():
        drop |= (M.day.to_numpy() == str(r.d)[:10]) & (np.abs(M.t.to_numpy() - r.t) <= 1200)
    return M[~drop].reset_index(drop=True)


def find_rule(sp):
    want = {"d_y_high": (1, 2), "V10": (0, 2), "BIG5": (0, 1), "pace": (4, 4)}
    cs = []
    for v, (a, b) in want.items():
        k = R.VARS.index(v) * (len(sp.ranges) + 2) + sp.ranges.index((a, b))
        cs.append(k)
    return (R.CALLS.index("C2"), 1, tuple(sorted(cs)))


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    M = load()
    if FRESH.exists():
        Fr = pd.read_pickle(FRESH)
    else:
        from backtest.his_rule_check import fresh_rows
        from backtest.his_chart_link import Charts
        Fr = fresh_rows(Charts())
        Fr = Fr[~((Fr.t >= S.BREAK[0]) & (Fr.t <= S.BREAK[1]))]
        pd.to_pickle(Fr, FRESH)
    sp = S.Rare(M)                                   # quantile edges from train only
    sp.S["fresh"] = sp._split(Fr)
    rule = find_rule(sp)
    pr(f"backtest/his_rare_check.py - rule: {sp.name(rule)}")
    TK = ticks()
    key = {str(d)[:10]: d for d in TK}
    G = {}

    def pts(s, k, side, h):
        D = sp.S[s]
        out_ = []
        for i in k:
            day, t = D["day"][i], int(D["t"][i])
            g = G.setdefault(day, grid(TK[key[day]][0], TK[key[day]][1]) if day in key else None)
            if g is None or t + h >= len(g):
                continue
            out_.append(side[i] * (g[t + h] - g[t]))
        return np.array(out_)

    for s in ("train", "val", "test", "fresh"):
        k, side = sp.trades_of(rule, s)
        D = sp.S[s]
        win = side[k] == D["y"][k]
        if not len(k):
            pr(f"\n{s}: the rule never fires")
            continue
        dd = pd.Series(win.astype(float)).groupby(D["day"][k]).agg(["sum", "size"])
        top3 = dd.sort_values("sum", ascending=False).head(3)["sum"].sum()
        rest = dd.sort_values("sum", ascending=False).iloc[3:]
        sides = pd.Series(win).groupby(side[k]).agg(["mean", "size"])
        p90, p300 = pts(s, k, side, 90), pts(s, k, side, 300)
        pr(f"\n{s}: {win.sum()}/{len(win)} = {win.mean() * 100:.1f}% on {len(dd)} days; best 3 days hold {top3:.0f} wins; "
           f"without them {rest['sum'].sum():.0f}/{rest['size'].sum():.0f} = {rest['sum'].sum() / max(rest['size'].sum(), 1) * 100:.0f}%")
        pr(f"   by side: " + ", ".join(f"{'buy' if i > 0 else 'sell'} {r['mean'] * 100:.0f}% of {int(r['size'])}" for i, r in sides.iterrows()))
        pr(f"   points the rule's way: +90 s {p90.mean():+.2f} (right {np.mean(p90 > 0) * 100:.0f}%), +300 s {p300.mean():+.2f};"
           f" after the 2.16 spread at +90 s {p90.mean() - 2.16:+.2f}")
        flip = (rule[0], -1, rule[2])
        n2, w2 = sp.score(flip, s)
        pr(f"   mirror (flipped): {w2}/{n2} = {w2 / max(n2, 1) * 100:.1f}%")
        months = pd.Series(win.astype(float)).groupby(pd.to_datetime(D["day"][k]).to_period("M")).agg(["mean", "size"])
        pr("   by month: " + ", ".join(f"{p} {r['mean'] * 100:.0f}% of {int(r['size'])}" for p, r in months.iterrows()))
    pr("\nROBUSTNESS on test (train / val / test win, trades):")
    for j in range(len(rule[2])):
        r2 = (rule[0], 1, tuple(c for i, c in enumerate(rule[2]) if i != j))
        row = []
        for s in ("train", "val", "test"):
            n, w = sp.score(r2, s)
            row.append(f"{w / max(n, 1) * 100:.0f}% of {n}")
        pr(f"   without {sp.cname(rule[2][j]):<22} " + " | ".join(row))
    pr("\nTHE TEST PERIOD: is it easy for this family?")
    for lab, r2 in (("C2 alone", (rule[0], 1, ())), ("C2 & pace q5", (rule[0], 1, (rule[2][-1],)))):
        row = []
        for s in ("train", "val", "test"):
            n, w = sp.score(r2, s)
            row.append(f"{s} {w / max(n, 1) * 100:.0f}% of {n}")
        pr(f"   {lab:<16} " + " | ".join(row))
    rng = np.random.default_rng(1541)
    rw = []
    for _ in range(300):
        r2 = (int(rng.integers(len(R.CALLS))), int(rng.choice([-1, 1])), tuple(sorted(rng.choice(sp.ncond, 3, replace=False))))
        n, w = sp.score(r2, "test")
        if n >= 10:
            rw.append(w / n)
    pr(f"   300 random 3-condition rules on test ({len(rw)} with >= 10 trades): median {np.median(rw) * 100:.1f}%, share >= 60% "
       f"{np.mean(np.array(rw) >= 0.6) * 100:.0f}%")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
