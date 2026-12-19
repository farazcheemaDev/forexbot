"""s144 - How the window "formed again" before he repeated the same side, vs before he flipped (2026-12-11)

THE USER (2026-12-11), after s143 (9 flips, 14 same-side repeats): "the times he repeated the same direction - see how that window was
formed again: the clues, anything, charts".
FOR EACH PAIR of consecutive same-day trades within 30 min (Exness tick mid, 1-s grid; all in points of the FIRST trade's direction):
  RUN     the best point the first direction reached between the two clicks (from the first entry)
  PULL    how far price came back from that best by the second click (RUN minus where it is at the 2nd click)
  PULL%   PULL / RUN  (0 = still at the best, 1 = all of it back)
  SINCE   seconds from that best to the second click
  LAST30 / LAST10  the move in the 30 / 10 s before the second click (first trade's direction)
  NEXT    the second trade's own move at 60 / 90 s (its own side)
Then the repeats are compared with the flips, and the same measures for the repeats are compared with what an ordinary moment looks like
(every 30 s in the same sittings, measured from his first click). Pictures: logs/his_repeat_window/pair_XX.png (tick mid from 2 min
before the first click to 4 min after the second, both clicks marked, the run's best and the 1-minute closes).
No predictions registered: 14 repeats and 9 flips are too few for a test; this is a description, to be checked on his next trades.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_repeat_window.txt"
PICS = ROOT / "logs" / "his_repeat_window"


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    PICS.mkdir(parents=True, exist_ok=True)
    X = trades().sort_values(["d", "t"]).reset_index(drop=True)
    TK = ticks()
    rows = []
    n = 0
    for a, b in zip(X.iloc[:-1].itertuples(), X.iloc[1:].itertuples()):
        if a.d != b.d or b.t - a.t > 1800 or a.t < 120:
            continue
        v = TK.get(a.d)
        if v is None:
            continue
        g = grid(v[0], v[1])
        ta, tb = int(a.t), int(b.t)
        if tb + 240 >= len(g):
            continue
        seg = a.s * (g[ta:tb + 1] - g[ta])
        ib = int(np.nanargmax(seg))
        run = seg[ib]
        at2 = seg[-1]
        pull = run - at2
        rec = dict(d=str(pd.Timestamp(a.d).date()), kind="FLIP" if a.s != b.s else "REPEAT", gap=tb - ta,
                   first_banked=a.banked, run=run, pull=pull, pull_pct=pull / run if run > 0 else np.nan, since=tb - (ta + ib),
                   last30=a.s * (g[tb] - g[tb - 30]), last10=a.s * (g[tb] - g[tb - 10]),
                   next60=b.s * (g[tb + 60] - g[tb]), next90=b.s * (g[tb + 90] - g[tb]), second_banked=b.banked)
        rows.append(rec)
        n += 1
        lo, hi = ta - 120, min(tb + 240, len(g) - 1)
        xs = np.arange(lo, hi)
        fig, ax = plt.subplots(figsize=(11, 4))
        ax.plot((xs - ta) / 60, g[lo:hi], color="#333", lw=0.8)
        for m in range(int(np.ceil(lo / 60)) * 60, hi, 60):
            ax.axvline((m - ta) / 60, color="#ddd", lw=0.5, zorder=0)
        for t_, s_, nm in ((ta, a.s, "1st"), (tb, b.s, "2nd")):
            ax.scatter([(t_ - ta) / 60], [g[t_]], marker="^" if s_ > 0 else "v", s=140, color="green" if s_ > 0 else "red", zorder=5)
            ax.annotate(nm, ((t_ - ta) / 60, g[t_]), xytext=(4, 8), textcoords="offset points")
        ax.scatter([(ta + ib - ta) / 60], [g[ta + ib]], marker="o", s=60, facecolors="none", edgecolors="blue", zorder=5)
        ax.set_title(f"{rec['d']}  {rec['kind']}: {'BUY' if a.s > 0 else 'SELL'} then {'BUY' if b.s > 0 else 'SELL'}, {rec['gap']} s apart | "
                     f"run {run:+.1f}, pulled back {pull:.1f} ({rec['pull_pct'] * 100:.0f}%), best {rec['since']} s before 2nd | "
                     f"2nd: +60 s {rec['next60']:+.1f}", fontsize=9)
        ax.set_xlabel("minutes from his first click (grey lines = 1-minute closes; blue circle = the run's best)")
        fig.tight_layout()
        fig.savefig(PICS / f"pair_{n:02d}.png", dpi=80)
        plt.close(fig)
    P = pd.DataFrame(rows)
    out = [f"backtest/his_repeat_window.py - {len(P)} pairs with ticks: {(P.kind == 'REPEAT').sum()} repeats, {(P.kind == 'FLIP').sum()} flips",
           "", P.to_string(index=False, float_format=lambda x: f"{x:+.1f}"), "",
           "MEDIANS            run   pull  pull%  since  last30  last10  next60  next90"]
    for k in ("REPEAT", "FLIP"):
        q = P[P.kind == k]
        out.append(f"   {k:<12}{q.run.median():>6.1f}{q.pull.median():>7.1f}{q.pull_pct.median() * 100:>6.0f}%{q.since.median():>7.0f}"
                   f"{q.last30.median():>8.1f}{q.last10.median():>8.1f}{q.next60.median():>8.1f}{q.next90.median():>8.1f}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    sys.exit(main())
