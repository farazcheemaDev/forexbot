"""s135 - Cues read by eye off the s133 chart pages, measured (2026-12-11)

Looking at logs/his_chart_link/page_*.png, four impressions:
  V1 he trades inside a BIG forming 4h candle (02-04, 06-05, 10-08 x3 sit in long red 4h bars)  -> forming 4h range so far / 4h ATR
  V2 he trades NEAR the 4h EMA20 (02-17 x2, 02-11, 07-01)                                        -> |price - EMA20| / 4h ATR
  V3 he trades as the 1m leaves a FLAT patch (10-13, 07-10)                                      -> range of the last 5 min / range of the
                                                                                                     last 60 min (small = compressed)
  V4 he trades soon after a SHARP 1m leg (02-11, 10-08)                                          -> |15-min move| / 4h ATR
Plus two side readings the pictures suggested: S1 toward the 4h EMA20 (buy below it, sell above it); S2 after a sharp leg
(|15-min move| >= 0.3 x 4h ATR) does he FOLLOW it (agreement with the leg's sign)?
CONTROLS  (i) same sitting: whole minutes +-2..20 away (as s133); (ii) every other weekday: every 10 minutes at the clock times of
his clicks (+-30 min), 2026-01..11 - the "is this an unusual chart" question, since a sitting shares its 4h candle.
Rank of his values among the controls (0.5 = ordinary), Mann-Whitney p, Holm over the 8 comparisons.

REGISTERED (before the run): E1 none of V1-V4 has Holm < 0.05 against either control (60%); E2 S1 and S2 agree with his side 40-60%
(75%).

RESULT (2026-12-11, logs/his_chart_cues.txt; 57 clicks, 1,140 same-sitting and 8,038 other-day controls): E1 RIGHT, E2 RIGHT. All four
impressions were wrong: the forming 4h candle is ordinary in size (median 1.02 ATR vs 1.02 / 1.00), the distance to the EMA20 is
ordinary (1.17 vs 1.14 / 1.13), the 1m is not unusually flat (5-min / 60-min range 0.26 vs 0.24 / 0.26) and no sharper leg precedes
him (0.10 vs 0.13 / 0.12); ranks 0.45-0.55, Holm 1.00. Toward the EMA20 54%; following a sharp leg 6 of 9. The pages I picked out
were memorable, not typical.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_chart_link import Charts, K4
from backtest.his_decompose import trades, holm

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_chart_cues.txt"


def cues(ch, T):
    i = int(np.searchsorted(ch.mt, T - 60, "right") - 1)
    if i < 130 or T - (ch.mt[i] + 60) > 180:
        return None
    cs = (T - K4 * 3600) // 14400 * 14400 + K4 * 3600
    J = int(np.searchsorted(ch.bst, cs) - 1)
    if J < 25 or ch.bst[J] + 14400 > T:
        return None
    f0 = int(np.searchsorted(ch.mt, cs))
    atr = ch.batr[J]
    p = ch.C[i]
    fr = (ch.H[f0:i + 1].max() - ch.L[f0:i + 1].min()) / atr if f0 <= i else 0.0
    r5 = ch.H[i - 4:i + 1].max() - ch.L[i - 4:i + 1].min()
    r60 = ch.H[i - 59:i + 1].max() - ch.L[i - 59:i + 1].min()
    m15 = p - ch.C[i - 15]
    return dict(V1=fr, V2=abs(p - ch.bema[J]) / atr, V3=r5 / r60 if r60 > 0 else np.nan, V4=abs(m15) / atr,
                S1=-int(np.sign(p - ch.bema[J])), S2=int(np.sign(m15)) if abs(m15) >= 0.3 * atr else 0)


def main():
    ch, X = Charts(), trades()
    rng = np.random.default_rng(135)
    H, CS, CA = [], [], []
    for r in X.itertuples():
        T = int(pd.Timestamp(r.utc).tz_localize("UTC").timestamp())
        c = cues(ch, T)
        if c is None:
            continue
        H.append(dict(s=r.s, **c))
        for m in rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False):
            cc = cues(ch, T + 60 * int(m))
            if cc:
                CS.append(cc)
    his_days = set(pd.Timestamp(d).normalize() for d in X.d)
    clock = sorted(set(int(((pd.Timestamp(u) - pd.Timestamp(u).normalize()).total_seconds())) for u in X.utc))
    for d in pd.bdate_range("2026-01-12", "2026-11-27"):
        if d in his_days:
            continue
        base = int(d.tz_localize("UTC").timestamp())
        for sec in rng.choice(clock, 6, replace=False):
            for off in range(-1800, 1801, 600):
                cc = cues(ch, base + int(sec) + off)
                if cc:
                    CA.append(cc)
    H, CS, CA = pd.DataFrame(H), pd.DataFrame(CS), pd.DataFrame(CA)
    out = [f"backtest/his_chart_cues.py - {len(H)} clicks; {len(CS)} same-sitting controls; {len(CA)} other-day controls", "",
           f"   {'cue':<44}{'his median':>11}{'same sitting':>13}{'rank':>6}{'p':>7}{'other days':>12}{'rank':>6}{'p':>7}"]
    names = {"V1": "forming 4h candle range / 4h ATR", "V2": "|price - 4h EMA20| / 4h ATR",
             "V3": "last 5-min range / last 60-min range", "V4": "|15-min move| / 4h ATR"}
    ps, rows = [], []
    for k, nm in names.items():
        a = H[k].dropna()
        res = []
        for C in (CS, CA):
            b = C[k].dropna()
            rk = np.mean([(b < v).mean() + 0.5 * (b == v).mean() for v in a])
            p = stats.mannwhitneyu(a, b).pvalue
            ps.append(p)
            res.append((b.median(), rk, p))
        rows.append((nm, a.median(), res))
    hp = iter(holm(ps))
    for nm, med, res in rows:
        h1, h2 = next(hp), next(hp)
        out.append(f"   {nm:<44}{med:>11.2f}{res[0][0]:>13.2f}{res[0][1]:>6.2f}{res[0][2]:>7.3f}{res[1][0]:>12.2f}{res[1][1]:>6.2f}"
                   f"{res[1][2]:>7.3f}   Holm {h1:.2f} / {h2:.2f}")
    out.append("")
    for k, nm in (("S1", "S1 toward the 4h EMA20"), ("S2", "S2 follow a sharp 15-min leg (>= 0.3 4h ATR)")):
        hh = H[H[k] != 0]
        ag = (hh[k] == hh.s)
        out.append(f"   {nm:<46} agrees with his side {ag.sum()} of {len(hh)} = {ag.mean() * 100:.0f}%  (p {stats.binomtest(int(ag.sum()), len(hh), 0.5).pvalue:.2f})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    sys.exit(main())
