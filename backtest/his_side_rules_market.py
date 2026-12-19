"""s165 - The five frozen side rules as MARKET rules on unseen data (2026-12-12)

THE USER (2026-12-12): "these rules - can't we test them on unseen data". As predictors of HIS side only his new clicks are unseen
(backtest/his_side_shortlist.py records them). As predictors of the MARKET they can be read now: he is right ~77% at 90 s, so a rule
that truly carried his side would also call the market. Data the rules were not built on: every 37-s moment of the 221 Exness days
(his sittings +-20 min left out; the s152 cache) and of 120 CME NQ days of 2025 H2 (s155 cache).
RULES  exactly backtest/his_side_shortlist.rule_sides (pinned thresholds, the same function).
SCORE  the +-7 race on the mid (600 s) where it resolved: win share, with a day-clustered t of (win - 0.5); and points after cost on the
  +-7 race (+7 / -7 / the price at 600 s if unresolved, from s158's cached outcomes) minus 2.16 (Exness spread) or 0.5 (NQ). Every
  moment counts (overlapping; the clustered t accounts for days). Break-even win share: Exness 65%, NQ 54%.
REGISTERED (2026-12-12, before the run)
  U1 every rule wins 47-53% of the races on both data sets                                                       (85%)
  U2 no rule is positive after cost on both data sets with a clustered t >= 2                                     (95%)
RESULT (2026-12-12, logs/his_side_rules_market.txt) - ALL FIVE ARE COIN FLIPS AS MARKET RULES (U1, U2 right). Exness 2026 (157,454 moments):
  race win 49.6-50.0%, points after the 2.16 spread -2.15..-2.22. NQ 2025 H2 (86,712): 49.3-50.5% (best S4 50.5%, t +1.56), points after
  0.5 -0.43..-0.59. They fire 15-100% of moments. Whatever their agreement with his side, none carries the market's direction, so none
  carries his edge; the side list (his_side_shortlist.py) can still say whether he USES one of them, not whether it pays.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

import backtest.his_rare_check as K
import backtest.his_rare_nq2025 as N
import backtest.his_tactics_search as TS
from backtest.his_side_shortlist import rule_sides, NAMES

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_side_rules_market.txt"


def clustered_t(v, day):
    mu = v.mean()
    g = pd.DataFrame({"d": day, "e": v - mu}).groupby("d").e.sum()
    G = len(g)
    cv = (g ** 2).sum() * G / (G - 1)
    return mu / (np.sqrt(cv) / len(v)) if cv > 0 else np.nan


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    pnl = pd.read_pickle(TS.PNL_CACHE)
    E = K.load()
    Q = pd.read_pickle(N.CACHE)
    sets = []
    parts = [E[E.split == s].sort_values(["day", "t"], kind="stable") for s in ("train", "val", "test")]
    Es = pd.concat(parts, ignore_index=True)
    PE = np.concatenate([pnl[s] for s in ("train", "val", "test")], axis=2)
    sets.append(("Exness 2026 (221 days)", Es, PE, 2.16))
    Qs = Q.sort_values(["day", "t"], kind="stable").reset_index(drop=True)
    sets.append(("CME NQ 2025 H2 (120 days)", Qs, pnl["nq"], 0.5))
    pr("backtest/his_side_rules_market.py - the frozen side rules as market rules, every 37-s moment, his sittings left out")
    for name, D, P, cost in sets:
        rs = pd.DataFrame([rule_sides(r) for r in D[["B1", "FX", "SW", "T60", "d_y_low", "ext_age", "V10"]].to_dict("records")])
        pr(f"\n  {name}: {len(D)} moments")
        for k in ("S1", "S2", "S3", "S4", "S5"):
            s = rs[k].to_numpy()
            m = s != 0
            lab = D.lab.to_numpy()
            r = m & (lab != 0)
            win = (s[r] == lab[r]).astype(float)
            tw = clustered_t(win - 0.5, D.day.to_numpy()[r]) if r.sum() > 10 else np.nan
            pts = np.where(s[m] > 0, P[0, 0, m], P[0, 1, m]) - cost
            tp = clustered_t(pts, D.day.to_numpy()[m]) if m.sum() > 10 else np.nan
            pr(f"   {k} {NAMES[k]:<36} fires {m.sum():6d} ({m.mean() * 100:4.1f}%)  race win {win.mean() * 100:5.1f}% of {r.sum():6d} "
               f"(t {tw:+.2f})  points after cost {pts.mean():+.2f} (t {tp:+.2f})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
