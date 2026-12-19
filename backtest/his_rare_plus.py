"""s157 - The rare-setup rule plus HIS habits: does adding what we know about him rescue it where it failed? (2026-12-12)

THE USER (2026-12-12): "what if there's something more to it that we can add from him as well".
ADD-ONS, fixed from HIS trades before looking at the rule's results with them:
  H1 click timing   enter only 5-24 s after a 1-minute close (46% of his 59 clicks; 33% by chance; s73, s147)
  H2 re-join        only when the last 3-minute high/low is 30-59 s old and the trade goes WITH the move (9 of his 10, s148/s149)
  H3 his exit       +7 points or out at 90 s, no stop (his edge peaks ~90 s, s141) - scored in points after costs, beside the race
  (his hours are not distinctive inside 10:00-19:18 New York: 20 clicks 10:00-12:00, 11 12:00-14:00, 16 after 14:00 - not used)
WHERE  Exness 2026 by split (train / val / test, the exact rule, fifths from Exness train) and CME NQ 2025 H2 (the s155 data, fifths
  from that sample; calibrated valid in s156). Costs: Exness 2.16 points (its median spread), NQ 0.5 points.
THE TEST THAT MATTERS  NQ 2025 H2, where the bare rule failed (50.3%). Variants: base, +H1, +H2, +H1+H2 (four looks).
REGISTERED (2026-12-12, before the run)
  A1 on NQ 2025 no variant reaches 60% of races with p < 0.05 after Holm over the four                                  (80%)
  A2 H2 leaves too few trades to judge anywhere (< 30 on NQ 2025)                                                       (60%)
  A3 his exit (H3) does not turn any variant positive after costs on NQ 2025                                             (75%)

RESULT (2026-12-12, logs/his_rare_plus.txt) - HIS HABITS DO NOT RESCUE THE RULE; MOSTLY THEY MAKE IT WORSE. NQ 2025 H2: base 50.3%
  (165), +timing 52.0% (123), +re-join 41.0% (39), both 28.6% (21); Holm 1.00 for all. Exness 2026: adding his timing cuts the train
  win 69.6 -> 56.1%; the re-join cuts the sample to 3-82 trades with no consistent gain. His exit (+7 or out at 90 s): on Exness it
  loses after the 2.16 spread in most cells (-2.25 on test base); on NQ base +0.53 points after a 0.5 cost (57% positive) on a 50%
  race - one cell, not significant. A1 right, A2 wrong (39 trades), A3 wrong in one cell (base, not an add-on).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import backtest.his_rule_search as R
import backtest.his_rare_search as S
import backtest.his_rare_check as K
import backtest.his_rare_nq2025 as N
from backtest.his_decompose import ticks
from backtest.his_burst_phase import grid, T_END

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_rare_plus.txt"


def take(sp, rule, s, F, extra):
    """trades_of with an extra moment mask (aligned to the split's day/t order)"""
    c, f, cs = rule
    D = sp.S[s]
    side = D["call"][c] * f
    m = (side != 0) & (D["y"] != 0) & extra
    for j in cs:
        m &= D["cond"][j]
    idx = np.flatnonzero(m)
    kept, last_day, last_t, n = [], None, -10**9, 0
    for i in idx:
        if D["day"][i] != last_day:
            last_day, n, last_t = D["day"][i], 0, -10**9
        if n < S.PER_DAY and D["t"][i] - last_t >= S.SPACING:
            kept.append(i)
            n += 1
            last_t = D["t"][i]
    return np.array(kept, int), side


def masks(F, side_call):
    F = F.sort_values(["day", "t"], kind="stable")
    sec = (F.t.to_numpy() % 60)
    h1 = (sec >= 5) & (sec <= 24)
    age = F.ext_age.to_numpy(float)
    fx = F.FX.to_numpy()
    h2 = (age >= 30) & (age <= 59) & (fx == -side_call)
    return {"base": np.ones(len(F), bool), "+H1 timing": h1, "+H2 re-join": h2, "+H1+H2": h1 & h2}


def his_exit(g, t, s, cost):
    p = s * (g[t + 1:t + 91] - g[t])
    up = np.flatnonzero(p >= 7)
    return (7.0 if len(up) else p[-1]) - cost


def run(pr, label, sp, F, s, gridfn, cost):
    rule = K.find_rule(sp)
    D = sp.S[s]
    side_call = D["call"][rule[0]] * rule[1]
    out = {}
    for nm, mk in masks(F, side_call).items():
        k, side = take(sp, rule, s, F, mk)
        if not len(k):
            pr(f"  {label} {nm:<12} no trades")
            out[nm] = 1.0
            continue
        win = side[k] == D["y"][k]
        p = stats.binomtest(int(win.sum()), len(win), 0.5, "greater").pvalue
        ex = np.array([his_exit(gridfn(D["day"][i]), int(D["t"][i]), int(side[i]), cost) for i in k])
        pr(f"  {label} {nm:<12} {int(win.sum()):>3}/{len(win):<3} = {win.mean() * 100:5.1f}% races (p {p:.3f})   his exit +7 or 90 s:"
           f" {ex.mean():+.2f} pts a trade after {cost} ({np.mean(ex > 0) * 100:.0f}% positive)")
        out[nm] = p
    return out


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    pr("backtest/his_rare_plus.py - the frozen rule + his habits")
    E = K.load()
    spE = S.Rare(E)
    TK = ticks()
    key = {str(d)[:10]: d for d in TK}
    GE = {}

    def gE(day):
        if day not in GE:
            GE[day] = grid(TK[key[day]][0], TK[key[day]][1])
        return GE[day]

    pr("\nEXNESS 2026 (exact rule):")
    for s in ("train", "val", "test"):
        run(pr, f"{s:<5}", spE, E[E.split == s], s, gE, 2.16)
    Q = pd.read_pickle(N.CACHE)
    spN = S.Rare(Q)
    ts, px, _ = N.seconds()
    GN = {}

    def gN(day):
        if day not in GN:
            d0 = R.ny0(pd.Timestamp(day))
            m = (ts >= d0 - 60) & (ts <= d0 + T_END + 700)
            GN[day] = grid((ts[m] - d0).astype(float), px[m])
        return GN[day]

    pr("\nNQ 2025 H2 (where the bare rule failed):")
    ps = run(pr, "NQ   ", spN, Q, "train", gN, 0.5)
    v = list(ps.values())
    order = np.argsort(v)
    holm, run_ = {}, 0.0
    for r_, i in enumerate(order):
        run_ = max(run_, min(1.0, (len(v) - r_) * v[i]))
        holm[list(ps)[i]] = run_
    pr("  Holm over the four NQ looks: " + ", ".join(f"{k} {h:.3f}" for k, h in holm.items()))
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
