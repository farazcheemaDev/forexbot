"""s163 - Does he SWITCH with the market? With the 15-min move when it keeps going, against it when it snaps back (2026-12-12)

THE USER (2026-12-12, after s162 showed he went with the 15-min move before August and not after): "that means the market moves in a
certain way, he does that; when in a certain way, he behaves that". Testable in three steps:
  1 THE MARKET: did 'go with the last 15 minutes' move' (B1) win more of the +-7 races before August and less after? (Exness moments
    every 37 s, 221 days, the s152 cache; month by month.)
  2 HIM: month by month, how often was his side B1's side - and does that follow step 1?
  3 A LIVE SWITCH: each day, follow B1 if it won > 50% of the races over the previous N trading days (N = 5, 10, 20), fade it otherwise.
    (a) does the switch call HIS side better than B1 alone? (b) does it win the races on all moments of the next day?
REGISTERED (2026-12-12, before the run)
  W1 B1's race win stays within 47-53% in every month (no regime big enough to switch on)                        (70%)
  W2 the switch agrees with his side no better than B1 or its flip, best of the two (binomial p > 0.05)            (80%)
  W3 the switch wins 48-52% of the next day's races at every N                                                   (85%)
RESULT (2026-12-12, logs/his_regime_switch.txt) - NO SWITCH TO FOLLOW. 1: the market's 'with the 15-min move' race win is 48.2-51.1% in
  every month (49.3% before 08-10, 50.4% after; W1 right) - there is no regime at this scale. 2: he went with the 15-min move 63% of
  30 clicks before 08-10 and 56% of 16 after (s162's 15/16 -> 1/4 was the SELECTED combination with 'away from yesterday's low', not
  plain B1 - my wording after s162 overstated it); month by month his share does not follow the market's (rank +0.32, p 0.37, 10
  months, 2-8 clicks each). 3: the live switch calls his side 18-23 of 44-46 (worse than plain B1, 26-28; W2 right) and wins 50.1-50.3%
  of next-day races (N = 5 day t +1.90, best of three; W3 right).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import backtest.his_rule_search as R
from backtest.his_tactics_him import CACHE as ROWS

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_regime_switch.txt"


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    M, _ = pd.read_pickle(R.CACHE)
    M = M[(M.lab != 0) & (M.B1 != 0)].copy()
    M["win"] = (M.B1 == M.lab).astype(int)
    M["month"] = M.day.str[:7]
    F = pd.read_pickle(ROWS)
    H = F[(F.kind == "his")].copy()
    H["month"] = H.day.str[:7]
    H["with"] = (H.B1 == H.side).astype(float).where(H.B1 != 0)
    pr("backtest/his_regime_switch.py - market = Exness moments (+-7 race resolved, B1 non-zero); his = 46 corrected clicks")
    pr("\n1-2  MONTH BY MONTH: the market's 'with the 15-min move' race win vs how often HE went with it")
    mm = M.groupby("month").win.agg(["mean", "size"])
    hh = H.groupby("month")["with"].agg(["mean", "count"])
    T = mm.join(hh, how="left", rsuffix="_his")
    for m, r in T.iterrows():
        his = f"{r['mean_his'] * 100:5.0f}% of {int(r['count']):2d}" if r["count"] == r["count"] and r["count"] > 0 else "      -     "
        pr(f"  {m}: market with-15m wins {r['mean'] * 100:5.1f}% of {int(r['size']):5d} races | he went with it {his}")
    pre, post = M[M.day < "2026-08-10"], M[M.day >= "2026-08-10"]
    pr(f"  market before 2026-08-10 {pre.win.mean() * 100:.1f}% ({len(pre)}), from 08-10 {post.win.mean() * 100:.1f}% ({len(post)})")
    hp, hq = H[H.day < "2026-08-10"]["with"].dropna(), H[H.day >= "2026-08-10"]["with"].dropna()
    pr(f"  he went with it: before {hp.mean() * 100:.0f}% ({len(hp)}), after {hq.mean() * 100:.0f}% ({len(hq)})")
    j = T.dropna()
    j = j[j["count"] >= 2]
    if len(j) >= 4:
        rho, p = stats.spearmanr(j["mean"], j["mean_his"])
        pr(f"  months with >= 2 of his clicks: rank correlation market vs him {rho:+.2f} (p {p:.2f}, {len(j)} months)")

    pr("\n3  THE LIVE SWITCH (follow the 15-min move if it won > 50% over the previous N trading days, else fade)")
    daily = M.groupby("day").win.agg(["sum", "size"]).sort_index()
    days = list(daily.index)
    for N in (5, 10, 20):
        cs = daily["sum"].rolling(N).sum().shift(1)
        cn = daily["size"].rolling(N).sum().shift(1)
        reg = np.sign(cs / cn - 0.5).where(cn > 0)          # +1 follow, -1 fade, for the day (known before it)
        M["reg"] = M.day.map(reg)
        x = M.dropna(subset=["reg"])
        x = x[x.reg != 0]
        sw = ((x.B1 * x.reg) == x.lab).mean()
        n = len(x)
        z = (sw - 0.5) / np.sqrt(0.25 / n)
        by = x.assign(w=((x.B1 * x.reg) == x.lab)).groupby("day").w.mean()
        tday = (by.mean() - 0.5) / (by.std() / np.sqrt(len(by)))
        H["reg"] = H.day.map(reg)
        h = H.dropna(subset=["reg"])
        h = h[(h.reg != 0) & (h.B1 != 0)]
        ag = int(((h.B1 * h.reg) == h.side).sum())
        b1 = int((h.B1 == h.side).sum())
        pb = stats.binomtest(ag, len(h), 0.5, alternative="greater").pvalue if len(h) else 1
        pr(f"  N {N:2d}: next-day races {sw * 100:.1f}% of {n} (day t {tday:+.2f}) | his side: switch {ag}/{len(h)} (p {pb:.2f}), "
           f"B1 alone {b1}/{len(h)}, its flip {len(h) - b1}/{len(h)}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
