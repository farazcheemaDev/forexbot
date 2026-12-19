"""s139 - Is the s133 lead real? "He wins more when the 4h trend and the 1m move disagree" (2026-12-11)

s133 (post hoc): 4h trend (close vs EMA20, app clock) and the 1m 15-min move disagree -> he won 27 of 29 +-7 races; agree -> 12 of 17;
Fisher p 0.083. A real habit should survive (a) a measure with more power than win / loss - his SIGNED move at +60 s, in points -
and (b) other reasonable definitions of the same idea: 4h EMA 10 / 20 / 50, 4h candles on all four clock phases (k = 0..3), the 1m
move over 5 / 15 / 30 min = 36 definitions. For each: mean 60-s move when they DISAGREE minus when they AGREE (Welch t), and the
same difference for HIS SIDE at same-sitting control moments (if the market alone did it, the controls show it too).

REGISTERED (2026-12-11, before the run)
  Q1 the s133 definition (EMA20, k = 1, 15 min) gives a positive difference with t < 2 on the 60-s move                    (60%)
  Q2 across the 36 definitions fewer than a quarter reach t >= 2, and the sign is positive in fewer than 80% of them         (65%)
  If Q2 fails (most definitions t >= 2, positive), the lead is real and goes to his next trades as a registered test.

RESULT (2026-12-11, logs/his_disagree_check.txt; 49 clicks with ticks, 968 control moments): Q1 RIGHT (s133's definition +4.86
points, t 1.1), Q2 RIGHT - the LEAD IS DEAD: positive in 15 of 36 definitions, t >= 2 in none, median t -0.51. The sign follows the
1m length (15 min positive in all 12, 5 and 30 min mostly negative): the 27-of-29 came from one arbitrary choice of 15 minutes.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_chart_link import Charts
from backtest.his_decompose import trades, ticks, mid_path, at

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_disagree_check.txt"


def four_h(ch, k, span):
    st = (ch.mt - k * 3600) // 14400 * 14400 + k * 3600
    b = pd.DataFrame({"st": st, "c": ch.C}).groupby("st").c.last()
    bst, bc = b.index.to_numpy(), b.to_numpy(float)
    ema = pd.Series(bc).ewm(span=span, adjust=False).mean().to_numpy()
    return bst, bc, ema


def move60(TK, d, T, s):
    v = TK.get(d)
    if v is None:
        return np.nan
    t0 = int(pd.Timestamp(d).tz_localize("America/New_York").normalize().tz_convert("UTC").timestamp()) + 34200
    pth = mid_path(v[0], v[1], T - t0, s, 600)
    return np.nan if pth is None else at(*pth, 60)


def main():
    ch, TK, X = Charts(), ticks(), trades()
    rng = np.random.default_rng(139)
    pts = []                                                     # (his?, T, side, day, move60)
    for r in X.itertuples():
        T = int(pd.Timestamp(r.utc).tz_localize("UTC").timestamp())
        pts.append((1, T, r.s, r.d, move60(TK, r.d, T, r.s)))
        for m in rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False):
            Tc = T + 60 * int(m)
            pts.append((0, Tc, r.s, r.d, move60(TK, r.d, Tc, r.s)))
    P = pd.DataFrame(pts, columns=["his", "T", "side", "d", "m60"]).dropna()
    i = np.searchsorted(ch.mt, P["T"].to_numpy() - 60, "right") - 1
    price = ch.C[i]
    out = [f"backtest/his_disagree_check.py - his clicks {int(P.his.sum())}, control moments {int((P.his == 0).sum())} (60-s move in points, his side)", "",
           f"   {'EMA':>4}{'k':>3}{'1m':>5}   {'HIS: disagree':>16}{'agree':>12}{'diff':>8}{'t':>6}   {'CONTROLS: diff':>16}{'t':>6}"]
    res = []
    for span in (10, 20, 50):
        for k in range(4):
            bst, bc, ema = four_h(ch, k, span)
            cs = (P["T"].to_numpy() - k * 3600) // 14400 * 14400 + k * 3600
            J = np.searchsorted(bst, cs) - 1
            t4 = np.sign(bc[J] - ema[J])
            for L in (5, 15, 30):
                m1 = np.sign(price - ch.C[i - L])
                dis = (t4 * m1 == -1)
                agr = (t4 * m1 == 1)
                row = []
                for h in (1, 0):
                    a = P.m60[(P.his == h) & dis]
                    b = P.m60[(P.his == h) & agr]
                    t = stats.ttest_ind(a, b, equal_var=False).statistic if len(a) > 2 and len(b) > 2 else np.nan
                    row.append((a.mean(), b.mean(), a.mean() - b.mean(), t, len(a), len(b)))
                res.append((span, k, L, row))
                hh, cc = row
                mark = "  <- s133" if (span, k, L) == (20, 1, 15) else ""
                out.append(f"   {span:>4}{k:>3}{L:>5}   {hh[0]:>+7.2f} (n {hh[4]:>2}){hh[1]:>+7.2f} (n {hh[5]:>2}){hh[2]:>+8.2f}{hh[3]:>6.1f}"
                           f"   {cc[2]:>+16.2f}{cc[3]:>6.1f}{mark}")
    ts = np.array([r[3][0][3] for r in res])
    d = np.array([r[3][0][2] for r in res])
    out += ["", f"   his difference positive in {np.sum(d > 0)} of {len(d)} definitions; t >= 2 in {np.sum(ts >= 2)}; median t {np.median(ts):.2f}",
            f"   controls: positive in {np.sum(np.array([r[3][1][2] for r in res]) > 0)} of {len(res)}"]
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    sys.exit(main())
