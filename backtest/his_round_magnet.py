"""ROUND NUMBERS AS THE SIDE: a magnet toward the next 100 / 50, or a cascade through the one just crossed? (2026-11-27)

THE USER (2026-11-27): "keep looking, try something else". The one market-structure effect this project has confirmed at the minute scale is
the stop cascade through round prices (fx_round_levels.py / fx_round_breakout.py, Osler: a big figure crossed runs further than an arbitrary
level; real over 19 years and on Exness ticks). NQ's round prices are where index traders rest stops and targets too. Never tested as his
SIDE (s26 / s91 looked at whether he enters / exits AT round 25s, not which way they push).
RULES on the CME NQ price (the institutional market, where the clusters sit), at a moment t:
  M1 MAGNET 100   the nearest multiple of 100 is 3-15 points away -> trade toward it
  M2 MAGNET 50    the nearest multiple of 50 is 3-10 points away -> trade toward it
  M3 CASCADE 100  a multiple of 100 was crossed in the last 60 s and price is 0-5 points beyond it -> trade the crossing's direction
MEASURES
  A  his side vs each rule at his 46 clicks (CME bbo-1s mid the second before; binomial, Holm over 3)
  B  each rule on 16 years of CME NQ 1-minute bars (front contract by minute volume): every minute close 10:00-15:45 New York, enter at the
     next minute's open, the +-7 race over the next 10 minutes on highs / lows; a minute touching both levels is dropped (no side gets it);
     the SAME moments with a random side are the control (it must read ~50%). M3 on bars: the crossing within the last minute's range.

REGISTERED BEFORE THE FIRST RUN (2026-11-27)
  R1  His side agrees with each rule 35-65%; none survives Holm at 0.05. (80%)
  R2  M1 and M2 win 47-53% of races over 16 years, within 2 points of the control. (75%)
  R3  M3 wins under 54% (the FX cascade was ~+1 pip on a 1.2-pip cost - small at the minute scale). (70%)

RESULT (2026-11-27, logs/his_round_magnet.txt) - ROUND NUMBERS DO NOT PUSH NQ EITHER WAY AT THE MINUTE SCALE, AND ARE NOT HIS SIDE.
  R2, R3 right; R1 'wrong' only because the cascade called 3 of his clicks (2 agree, 67%, outside the band on n = 3). His side vs the
  magnet to the next 100: 5 of 11; to the next 50: 7 of 15. Sixteen years of NQ minutes: magnet 100 50.4% / 50.1% (tune / holdout, 180k
  races), magnet 50 49.6% / 50.0%, cascade through a 100 49.2% / 49.7%, random side 49.9% / 50.1%. The forex big-figure cascade has no
  NQ counterpart on the +-7 race.

    python -m backtest.his_round_magnet
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.his_staircase_practice import nq_days  # noqa: E402

DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_round_magnet.txt"
RULES = ["M1 magnet 100", "M2 magnet 50", "M3 cascade 100"]
RNG = np.random.default_rng(1129)


def calls(p: float, crossed: int) -> dict:
    out = {}
    r100 = np.round(p / 100) * 100
    d = r100 - p
    if 3 <= abs(d) <= 15:
        out[RULES[0]] = int(np.sign(d))
    r50 = np.round(p / 50) * 50
    d = r50 - p
    if 3 <= abs(d) <= 10:
        out[RULES[1]] = int(np.sign(d))
    if crossed:
        out[RULES[2]] = crossed
    return out


def crossed_100(lo: float, hi: float, p: float, prev: float) -> int:
    """+1 if a multiple of 100 lies between prev and p going up and p is 0-5 beyond it, -1 mirror, else 0."""
    if p > prev:
        k = np.floor(p / 100) * 100
        if prev < k <= p and p - k <= 5:
            return 1
    elif p < prev:
        k = np.ceil(p / 100) * 100
        if p <= k < prev and k - p <= 5:
            return -1
    return 0


def bar_race(o, h, l, m: int, s: int, K=7.0, HOLD=10):
    j = m + 1
    if j + HOLD > len(o) or np.isnan(o[j]):
        return None
    e = o[j]
    for k in range(j, j + HOLD):
        if np.isnan(h[k]):
            continue
        up = (h[k] - e >= K) if s > 0 else (e - l[k] >= K)
        dn = (e - l[k] >= K) if s > 0 else (h[k] - e >= K)
        if up and dn:
            return None
        if up:
            return 1
        if dn:
            return 0
    return None


def main():
    from scipy.stats import binomtest
    import backtest.his_tape as TP
    x = TP.entries()
    nqd = pickle.loads((DATA / "nq_bbo1s.pkl").read_bytes())
    agree = {k: [] for k in RULES}
    for key, s in nqd.items():
        a, b = pd.Timestamp(key[0]), pd.Timestamp(key[1])
        s = s[~s.index.duplicated(keep="last")].sort_index()
        cl = x[(x.utc >= a) & (x.utc <= b)]
        for r in cl.itertuples():
            T = pd.Timestamp(r.utc)
            before = s[s.index <= T - pd.Timedelta(seconds=1)]
            if len(before) < 61:
                continue
            p = float(before.iloc[-1])
            prev = float(s[s.index <= T - pd.Timedelta(seconds=61)].iloc[-1])
            c = calls(p, crossed_100(np.nan, np.nan, p, prev))
            for k, v in c.items():
                agree[k].append(int(v == r.s))
    L = [f"backtest/his_round_magnet.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC", "",
         "A. HIS SIDE vs THE ROUND-NUMBER RULES (CME NQ mid the second before his click)"]
    ps = {k: (binomtest(sum(v), len(v), 0.5).pvalue if v else 1.0) for k, v in agree.items()}
    order = sorted(ps, key=ps.get)
    holm, run = {}, 0.0
    for i, k in enumerate(order):
        run = max(run, min(1.0, ps[k] * (len(order) - i)))
        holm[k] = run
    for k in RULES:
        v = agree[k]
        L.append(f"   {k:<16} calls {len(v):>3}  his side agrees {sum(v):>3} ({(np.mean(v) * 100 if v else 0):5.1f}%)  p {ps[k]:.3f}  Holm {holm[k]:.3f}")
    days = nq_days()
    keys = sorted(days)
    cut = keys[int(len(keys) * 0.6)]
    res = {(k, h): [] for k in RULES + ["control"] for h in ("tune", "hold")}
    for D in keys:
        o, h, l, c = days[D]
        half = "tune" if D < cut else "hold"
        for m in range(31, 375):
            if np.isnan(c[m]) or np.isnan(c[m - 1]):
                continue
            cr = crossed_100(l[m], h[m], c[m], c[m - 1])
            cs = calls(c[m], cr)
            for k, v in cs.items():
                w = bar_race(o, h, l, m, v)
                if w is not None:
                    res[(k, half)].append(w)
            if cs:
                w = bar_race(o, h, l, m, int(RNG.choice([-1, 1])))
                if w is not None:
                    res[("control", half)].append(w)
    L += ["", f"B. THE RULES ON CME NQ 1-MINUTE BARS {keys[0]} .. {keys[-1]} (tune < {cut} <= holdout), +-7 race 10 min, enter next open"]
    for k in RULES + ["control"]:
        t_, h_ = res[(k, "tune")], res[(k, "hold")]
        L.append(f"   {k:<16} tune {np.mean(t_) * 100:5.1f}% (n {len(t_):>7})   holdout {np.mean(h_) * 100:5.1f}% (n {len(h_):>7})")
    r1 = all((not v) or 0.35 <= np.mean(v) <= 0.65 for v in agree.values()) and all(v >= 0.05 for v in holm.values())
    ctl = np.mean(res[("control", "tune")] + res[("control", "hold")])
    wr = {k: np.mean(res[(k, "tune")] + res[(k, "hold")]) for k in RULES}
    r2 = all(0.47 <= wr[k] <= 0.53 and abs(wr[k] - ctl) <= 0.02 for k in RULES[:2])
    r3 = wr[RULES[2]] < 0.54
    L += ["", "PREDICTIONS",
          f"  R1 his side 35-65%, none Holm < 0.05 -> {'RIGHT' if r1 else 'WRONG'}",
          f"  R2 magnets 47-53%, within 2 points of control ({wr[RULES[0]] * 100:.1f}%, {wr[RULES[1]] * 100:.1f}% vs {ctl * 100:.1f}%) -> "
          f"{'RIGHT' if r2 else 'WRONG'}",
          f"  R3 cascade under 54% ({wr[RULES[2]] * 100:.1f}%) -> {'RIGHT' if r3 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
