"""s140 - Everything we know about him, as CONFIRMATIONS that must all line up before a trade (2026-12-11)

THE USER (2026-12-11): "take all the things from him and see if all the things align like confirmations, then we open trades".
(s65 his_style_bot / his_style_grid built a bot from his habits and lost; this is the confirmation version with everything since.)

WHEN (all must hold - his habits)
  H1 his hours: 09:30-12:00 or 13:00-15:15 New York (where 47 of his 59 clicks fall)
  H2 a burst (30-s move >= 2.5 sd) in the last 30 min - he trades the digestion after one (s138's picture)
  H3 the last 10 s are moving: |10-s move| >= 0.4 sd (s138: more active at his clicks)
SIDE (confirmations; each +1 buy / -1 sell)
  4h trend (close vs EMA20, app clock), 1m 15-min move, 1m EMA9 vs EMA21, price vs VWAP, the last burst's direction, the last 10 s
  ALL6  all six agree -> that side;  FIVE  at least 5 of 6 agree -> that side;  and the mirror (FADE ALL6) for symmetry
EXITS (his shape, on the Exness tick mid every second; the half-spread charged at entry)
  RACE  +-7 first touch (10 min)   HIS  take +7, no stop, out at 70 s if not hit (his median hold)   B15  +-15 bracket (30 min; s129:
  the bracket that matches his banked points from his entries)
DAYS  every 30 s inside H1 on all Exness tick days 2026-01..11, his own sittings left out; one trade at a time (no new entry until the
  last one is out); first half of the days vs second half. No parameter was tuned on this run.

REGISTERED (2026-12-11, before the run)
  F1 ALL6 and FIVE win 46-54% of +-7 races on the mid, on both halves                                                         (80%)
  F2 every exit loses points after the half-spread on both halves                                                             (85%)
  F3 the FADE mirror is no better than ALL6 by more than 3 points of race                                                     (75%)

RESULT (2026-12-11, logs/his_confluence.txt; 224 tick days): F1, F2, F3 RIGHT. ALL6 (2,618 trades, 11.7 a day) wins 48.7% of +-7
races and loses -2.05 points a trade with his exit (+7 / 70 s), -1.56 with a +-15 bracket; FIVE (7,782) 49.4%, -1.92 / -1.21; the
FADE mirror 51.1%, -1.16 / -0.32 - every version loses on both halves. Six aligned confirmations carry no side: when everything
points one way the next minute is a coin flip, slightly against it. His own entries: +9.2 points a trade, 84% of races.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from backtest.his_chart_link import Charts
from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid, day_state, read, T_END

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_confluence.txt"
WIN = ((0, 9000), (12600, 20700))                  # seconds after 09:30 NY: 09:30-12:00, 13:00-15:15


def exits(g, t, s, hs):
    p = s * (g[t + 1:min(t + 1801, len(g))] - g[t]) - hs
    if len(p) < 600:
        return None
    up7, dn7 = np.flatnonzero(p[:600] + hs >= 7), np.flatnonzero(p[:600] + hs <= -7)   # race on the mid
    race = np.nan if not len(up7) and not len(dn7) else (1.0 if len(up7) and (not len(dn7) or up7[0] < dn7[0]) else 0.0)
    h = np.flatnonzero(p[:70] >= 7)
    his = 7.0 if len(h) else float(p[69])
    hold = int(h[0]) + 1 if len(h) else 70
    u, d = np.flatnonzero(p >= 15), np.flatnonzero(p <= -15)
    if len(u) and (not len(d) or u[0] < d[0]):
        b15, out = 15.0, int(u[0]) + 1
    elif len(d):
        b15, out = -15.0, int(d[0]) + 1
    else:
        b15, out = float(p[-1]), len(p)
    return race, his, b15, max(hold, 600 if np.isnan(race) else 1), out


def main():
    ch, TK, X = Charts(), ticks(), trades()
    clicks = {}
    for r in X.itertuples():
        clicks.setdefault(pd.Timestamp(r.d).normalize(), []).append(int(r.t))
    days = sorted(d for d in TK if pd.Timestamp("2026-01-05") <= pd.Timestamp(d) <= pd.Timestamp("2026-11-30"))
    rows = []
    for k_, d in enumerate(days):
        v = TK[d]
        g = grid(v[0], v[1])
        st = day_state(g)
        hs = float(np.median(v[2])) / 2
        t0 = int(pd.Timestamp(d).tz_localize("America/New_York").normalize().tz_convert("UTC").timestamp()) + 34200
        cl = clicks.get(pd.Timestamp(d).normalize(), [])
        busy = {k: -1 for k in ("ALL6", "FIVE", "FADE ALL6")}
        for a, b in WIN:
            for t in range(max(a, 1800), min(b, T_END - 1810), 30):
                if any(abs(t - x) <= 1200 for x in cl):
                    continue
                q = read(g, *st, t)
                if q is None or not q["b"] or not np.isfinite(q["V10"]) or abs(q["V10"]) < 0.4:
                    continue
                got = ch.at(t0 + t)
                if got is None:
                    continue
                c = got[0]
                votes = [c["A1"], c["B1"], c["B3"], c["B6"], q["b"], int(np.sign(q["V10"]))]
                tot = sum(votes)
                calls = {}
                if abs(tot) == 6:
                    calls["ALL6"] = int(np.sign(tot))
                    calls["FADE ALL6"] = -int(np.sign(tot))
                if abs(tot) >= 4 and sum(1 for x in votes if x == np.sign(tot)) >= 5:
                    calls["FIVE"] = int(np.sign(tot))
                for k, s in calls.items():
                    if t < busy[k]:
                        continue
                    e = exits(g, t, s, hs)
                    if e is None:
                        continue
                    busy[k] = t + e[4]
                    rows.append((d, 0 if k_ < len(days) / 2 else 1, k, s, *e[:3]))
    R = pd.DataFrame(rows, columns=["d", "half", "rule", "side", "race", "his", "b15"])
    out = [f"backtest/his_confluence.py - {len(days)} tick days, every 30 s in his hours, his sittings left out, one trade at a time",
           "", f"   {'rule':<11}{'trades':>8}{'per day':>8}{'+-7 race':>10}{'HIS exit pts':>14}{'+-15 pts':>10}"
               f"{'   race half1 / half2':>22}{'   HIS pts half1 / half2':>26}"]
    for k in ("ALL6", "FIVE", "FADE ALL6"):
        g = R[R.rule == k]
        if not len(g):
            out.append(f"   {k:<11} none")
            continue
        rc = g.race.dropna()
        h = [g[g.half == z] for z in (0, 1)]
        out.append(f"   {k:<11}{len(g):>8}{len(g) / len(days):>8.2f}{rc.mean() * 100:>9.1f}%{g.his.mean():>+14.2f}{g.b15.mean():>+10.2f}"
                   f"{h[0].race.mean() * 100:>13.1f}% / {h[1].race.mean() * 100:.1f}%{h[0].his.mean():>+15.2f} / {h[1].his.mean():+.2f}")
    out.append("\n   (points are after the half-spread; his own record from his entries: +9.2 a trade, 84% of +-7 races)")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    sys.exit(main())
