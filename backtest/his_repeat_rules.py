"""s145 - The two shapes from s144 as rules on every tick day (2026-12-11)

s144 (descriptive, 12 repeats / 9 flips) and its pictures:
  REPEAT  after his first push ran (median 13 points), price came back about 40% from the push's best, the best was ~30 s old
          and the last 10 s were flat -> he went the SAME way again (sell the first lower high / buy the first higher low)
  FLIP    the push was still near its best (the best ~10 s old) and the last 10 s had started to turn -> he went the OTHER way
          (fade the spike right at the top)
RULES (fixed before the run, on the Exness tick mid, 1-s grid; a PUSH = the move from the lowest (highest) point of the last 3 min to
the best since, at least 10 points, the best reached after the low)
  R-REPEAT  push >= 10, best 15-60 s ago, pulled back 25-60% of the push, |last 10 s| <= 1.5 points -> the push's direction
  R-FLIP    push >= 10, best <= 15 s ago, last 10 s moving against the push by >= 2 points, pulled back <= 40% -> against the push
Checked every 5 s from 10:00 to 19:00 New York on all tick days, one position per rule at a time (2 min apart), his sittings out;
+-7 race on the mid and points after the half-spread; first half of the days vs second half.
REGISTERED: G1 both rules win 47-53% of mid races and lose after the spread on both halves (80%).

RESULT (2026-12-11, logs/his_repeat_rules.txt; 225 tick days): G1 RIGHT. R-REPEAT 20,894 trades, 49.6% of mid races (49.8 / 49.5
by half), -1.90 points a trade after the half-spread; R-FLIP 24,817 trades, 49.9% (49.7 / 50.1), -1.91. The shapes of his repeats
and flips are ordinary market shapes; at other moments they say nothing about the next minute.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_repeat_rules.txt"


def push_state(g, t):
    w = g[t - 180:t + 1]
    if not np.isfinite(w).all():
        return None
    res = []
    for d in (1, -1):
        x = d * w
        i_lo = int(np.argmin(x))
        i_hi = i_lo + int(np.argmax(x[i_lo:]))
        size = x[i_hi] - x[i_lo]
        if size >= 10:
            res.append((d, size, 180 - i_hi, (x[i_hi] - x[-1]) / size))
    if not res:
        return None
    return max(res, key=lambda z: z[1])                        # (direction, size, seconds since best, pulled-back share)


def main():
    X, TK = trades(), ticks()
    clicks = {}
    for r in X.itertuples():
        clicks.setdefault(pd.Timestamp(r.d).normalize(), []).append(int(r.t))
    days = sorted(TK)
    rows = []
    for k_, d in enumerate(days):
        v = TK[d]
        g = grid(v[0], v[1])
        hs = float(np.median(v[2])) / 2
        cl = clicks.get(pd.Timestamp(d).normalize(), [])
        nxt = {"R-REPEAT": 0, "R-FLIP": 0}
        for t in range(1800, 34200, 5):
            if t + 600 >= len(g):
                break
            st = push_state(g, t)
            if st is None:
                continue
            dr, size, since, pb = st
            l10 = dr * (g[t] - g[t - 10])
            calls = {}
            if 15 <= since <= 60 and 0.25 <= pb <= 0.60 and abs(l10) <= 1.5:
                calls["R-REPEAT"] = dr
            if since <= 15 and l10 <= -2 and pb <= 0.40:
                calls["R-FLIP"] = -dr
            for k, s in calls.items():
                if t < nxt[k] or any(abs(t - x) <= 1200 for x in cl):
                    continue
                nxt[k] = t + 120
                p = s * (g[t + 1:t + 601] - g[t])
                up, dn = np.flatnonzero(p >= 7), np.flatnonzero(p <= -7)
                if not len(up) and not len(dn):
                    continue
                win = 1.0 if len(up) and (not len(dn) or up[0] < dn[0]) else 0.0
                q = p - hs
                uq, dq = np.flatnonzero(q >= 7), np.flatnonzero(q <= -7)
                wq = np.nan if not len(uq) and not len(dq) else (1.0 if len(uq) and (not len(dq) or uq[0] < dq[0]) else 0.0)
                pts = np.nan if np.isnan(wq) else (7.0 if wq else -7.0) - hs
                rows.append((k, 0 if k_ < len(days) / 2 else 1, win, wq, pts))
    R = pd.DataFrame(rows, columns=["rule", "half", "mid", "quote", "pts"])
    out = [f"backtest/his_repeat_rules.py - {len(days)} tick days, every 5 s 10:00-19:00 NY, his sittings out", "",
           f"   {'rule':<10}{'trades':>8}{'mid race':>10}{'after spread':>14}{'pts/trade':>11}{'   mid half1 / half2':>22}"]
    for k in ("R-REPEAT", "R-FLIP"):
        q = R[R.rule == k]
        h = [q[q.half == z].mid.mean() * 100 for z in (0, 1)]
        out.append(f"   {k:<10}{len(q):>8}{q.mid.mean() * 100:>9.1f}%{q.quote.mean() * 100:>13.1f}%{q.pts.mean():>+11.2f}{h[0]:>14.1f}% / {h[1]:.1f}%")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    sys.exit(main())
