"""s137 - Between 1m support and resistance: against the 1m momentum, or with the 4h trend? (2026-12-11)

THE USER (2026-12-11): "between support and resistance on 1 min and then going against momentum or in favour of the 4-hour chart".
BOX   the nearest 1m swing high above and swing low below in the last 2 h (3-bar fractals, closed minutes; his_chart_link.Charts):
      INSIDE = both exist; MIDDLE = inside and at least a quarter of the box away from either edge.
RULES (side +1 buy / -1 sell)
  H1 FADE    against the 1m momentum (last 5 min, and last 15 min)
  H2 4H      with the 4h trend (last closed 4h close vs EMA20, app clock)
  H3 BOTH    the 1m momentum is against the 4h trend (a pullback) -> the 4h side; no call when they agree
  H4 CONFLICT the 1m momentum is WITH the 4h trend (H1 and H2 disagree): which one does he follow? (share with the 4h side)
TEST  his agreement vs the same side at same-sitting control moments in the same box state (s133 controls), binomial; and each rule
  as a TRADE every 2 minutes on all 224 Exness tick days, his sittings left out: +-7 race on the mid / quote, points after the
  half-spread, both halves.

REGISTERED (2026-12-11, before the run)
  B1 none of H1-H3 agrees with his side beyond the controls at p < 0.05, in any box state or momentum length          (70%)
  B2 as trades every rule wins 47-53% of mid races and loses after the spread                                        (85%)
  B3 in the conflict case (H4) he goes with the 4h 35-65%                                                            (75%)

RESULT (2026-12-11, logs/his_box_4h.txt; 46 trades inside a 1m box, 801 controls, 224 tick days): B1, B2, B3 RIGHT.
  Against the 1m move 39-50% (controls 43-46%); with the 4h trend 39-43% (41-42%); a 1m pullback -> the 4h side 35-40% (36-38%);
  p 0.64-1.00 everywhere. Conflict case: with the 4h 48% / 55% (controls 46% / 50%). As trades every rule 50.1-51.1% of mid races
  on both halves, -1.75..-1.86 points a trade after the half-spread.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_chart_link import Charts
from backtest.his_decompose import trades, ticks
from backtest.break_rules_all_days import races

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_box_4h.txt"


def read(ch, T):
    got = ch.at(T)
    if got is None:
        return None
    c, v = got
    i = int(np.searchsorted(ch.mt, T - 60, "right") - 1)
    p, hi, lo = v["price"], v["1m_res"], v["1m_sup"]
    if not (np.isfinite(hi) and np.isfinite(lo)):
        return None
    w = hi - lo
    mid = min(hi - p, p - lo) >= 0.25 * w
    out = {"MIDDLE": mid, "t4": c["A1"]}
    for L in (5, 15):
        m = int(np.sign(p - ch.C[i - L]))
        out[f"H1_{L}"] = -m
        out[f"H3_{L}"] = c["A1"] if m and m == -c["A1"] else 0
        out[f"H4_{L}"] = c["A1"] if m and m == c["A1"] else 0      # conflict case: call = the 4h side
    out["H2"] = c["A1"]
    return out


KEYS = ["H1_5", "H1_15", "H2", "H3_5", "H3_15"]
NAME = {"H1_5": "against the 1m 5-min move", "H1_15": "against the 1m 15-min move", "H2": "with the 4h trend",
        "H3_5": "1m 5-min pullback -> 4h side", "H3_15": "1m 15-min pullback -> 4h side"}


def main():
    ch, TK, X = Charts(), ticks(), trades()
    rng = np.random.default_rng(137)
    H, Cn = [], []
    for r in X.itertuples():
        T = int(pd.Timestamp(r.utc).tz_localize("UTC").timestamp())
        q = read(ch, T)
        if q is None:
            continue
        H.append(dict(side=r.s, **q))
        for m in rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False):
            qc = read(ch, T + 60 * int(m))
            if qc:
                Cn.append(dict(side=r.s, **qc))
    H, Cn = pd.DataFrame(H), pd.DataFrame(Cn)
    out = [f"backtest/his_box_4h.py - {len(H)} trades inside a 1m box (support and resistance both present), {len(Cn)} controls", "",
           f"   {'rule':<34}{'box':<9}{'his agreement':>16}{'controls':>10}{'p':>7}"]
    for k in KEYS:
        for box in ("INSIDE", "MIDDLE"):
            h = H if box == "INSIDE" else H[H.MIDDLE]
            c = Cn if box == "INSIDE" else Cn[Cn.MIDDLE]
            h, c = h[h[k] != 0], c[c[k] != 0]
            if not len(h):
                continue
            ag = int((h[k] == h.side).sum())
            cr = (c[k] == c.side).mean()
            out.append(f"   {NAME[k]:<34}{box:<9}{ag:>5} of {len(h):<3}= {ag / len(h) * 100:3.0f}%{cr * 100:>9.0f}%"
                       f"{stats.binomtest(ag, len(h), cr).pvalue:>7.2f}")
    out.append("")
    for L in (5, 15):
        h, c = H[H[f"H4_{L}"] != 0], Cn[Cn[f"H4_{L}"] != 0]
        ag = int((h[f"H4_{L}"] == h.side).sum())
        out.append(f"   CONFLICT (1m {L}-min move WITH the 4h): he went with the 4h {ag} of {len(h)} = {ag / max(len(h), 1) * 100:.0f}%"
                   f" (against the 1m move {len(h) - ag}); controls {(c[f'H4_{L}'] == c.side).mean() * 100:.0f}%")
    # the rules as trades on every tick day
    clicks = {}
    for r in X.itertuples():
        clicks.setdefault(pd.Timestamp(r.d).normalize(), []).append(int(pd.Timestamp(r.utc).tz_localize("UTC").timestamp()))
    days = sorted(d for d in TK if pd.Timestamp("2026-01-05") <= pd.Timestamp(d) <= pd.Timestamp("2026-11-30"))
    rows = []
    for k_, d in enumerate(days):
        ts, mid, spr = TK[d][:3]
        t0 = int(pd.Timestamp(d).tz_localize("America/New_York").normalize().tz_convert("UTC").timestamp()) + 34200
        cl = clicks.get(pd.Timestamp(d).normalize(), [])
        for t in np.arange(60, ts[-1] - 700, 120):
            T = int(t0 + t)
            if any(abs(T - x) <= 1200 for x in cl):
                continue
            q = read(ch, T)
            if q is None:
                continue
            for k in KEYS:
                if q[k]:
                    rm, rq, pt = races(ts, mid, spr, t, q[k])
                    rows.append((d, 0 if k_ < len(days) / 2 else 1, k, q["MIDDLE"], rm, rq, pt))
    R = pd.DataFrame(rows, columns=["d", "half", "rule", "mid_box", "mid", "quote", "pts"]).dropna(subset=["mid"])
    out += ["", f"AS TRADES, every 2 min on {len(days)} tick days inside a 1m box (his sittings left out)",
            f"   {'rule':<34}{'box':<9}{'calls':>7}{'mid race':>10}{'quote race':>12}{'pts/trade':>11}{'   half1 / half2':>18}"]
    for k in KEYS:
        for box in ("INSIDE", "MIDDLE"):
            g = R[R.rule == k]
            g = g if box == "INSIDE" else g[g.mid_box]
            h1, h2 = (g[g.half == z].mid.mean() * 100 for z in (0, 1))
            out.append(f"   {NAME[k]:<34}{box:<9}{len(g):>7}{g.mid.mean() * 100:>9.1f}%{g.quote.mean() * 100:>11.1f}%{g.pts.mean():>+11.2f}"
                       f"{h1:>10.1f}% / {h2:.1f}%")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    sys.exit(main())
