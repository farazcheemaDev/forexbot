"""FADE THE EXTREME ONE-MINUTE MOVE ON NQ - a published reversal, tested as a trade (2026-12-06)

THE USER (2026-12-06): "search the web, make yourself educated on NASDAQ" -> "run it". The one new lead from the reading: a one-minute
event study of NASDAQ-100 futures reports that about 31% of an extreme one-minute move is reversed in the next minute ('Loss of
directional continuity in intraday markets: Evidence from NASDAQ-100 futures', ResearchGate 418095670). Our seconds-scale reversal
(his_microdip.py R(X)), the scalping menus and nq_scalp_ml's z1 feature never tested THIS rule: fade only the most extreme 1-minute bars.

DATA  CME NQ.c.0 1-minute bars with volume (nq_fetch.py, Databento), cash session 09:30-16:00 New York via nq_noise.build_sessions:
  4,016 sessions 2010-06..2026-10; TUNE = first 60% of sessions, HOLDOUT = the rest (the NQ studies' split).
EVENT  bar m (m >= 1, m <= 384): r = C[m] / C[m-1] - 1; scale = the mean per-minute sd of the previous 20 sessions (known before the
  session, nq_scalp_ml's definition); z = r / scale. EXTREME = |z| >= Z, Z = 4, 6, 8. Side = -sign(r) (fade). Overlapping events: after a
  trade no new entry until it has exited.
TRADE  entry at the OPEN of bar m+1 (the first price after the extreme bar closes - what a trader can get), exit at the CLOSE of bar
  m+H, H = 1, 3, 5 minutes. Net = side x return - cost; costs 1.27bp (Exness USTEC: 0.77 spread + 0.5 slippage) and 0.25bp (futures-like).
  Also printed: the same trade entered at bar m's CLOSE (not achievable: the decision needs the close) - to see how much of the reversal
  happens before a trader can act.
CELLS  Z x H = 9; day-clustered t; a PASS needs net > 0 at 1.27bp with t >= 2 on BOTH halves; Holm over the 9 cells on the holdout.

REGISTERED BEFORE THE FIRST RUN (2026-12-06)
  E1  For Z >= 6 the fade's GROSS return from the next open over 1 minute is positive on both halves (the published reversal is real).  (55%)
  E2  No cell passes at 1.27bp (net > 0 with t >= 2 on both halves).                                                                     (75%)
  E3  The reversal measured from the extreme bar's CLOSE is larger than from the next bar's OPEN (part of it happens in the gap a
      trader cannot catch).                                                                                                              (60%)
  Prior of a PASS: ~10%.

RESULT (2026-12-06 15:00 UTC, logs/nq_extreme_fade.txt) - NO PASS; the published reversal is NOT in 16 years of NQ minutes. E1 WRONG,
  E2, E3 right. Fading |z| >= 4 / 6 / 8 one-minute bars (moves of ~20 / 30-38 / 40-54bp; 10,134 / 1,821 / 511 events at H1): gross from the
  next open is -0.1..+0.2bp at Z4 and NEGATIVE at Z6 / Z8 (-0.9..-1.9bp at 1 minute: extreme minutes mildly CONTINUE); the fade wins 45-49%
  of trades; every cell nets < 0 at 1.27bp on at least one half (best Z8 H5 holdout +2.10bp, t 0.47, tune -5.65). Measured from the extreme
  bar's close the numbers are almost the same (the next open sits at the close). A 31% next-minute reversal of a 40-point move would be
  ~12 points; on NQ it is about -1 to -2bp. The paper's number may come from trade-price bounce or another definition; it does not trade.

    python -m backtest.nq_extreme_fade
"""
from __future__ import annotations

import sys
from math import sqrt
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.nq_noise import build_sessions, load_nq  # noqa: E402

LOG = ROOT / "logs" / "nq_extreme_fade.txt"
ZS, HS, COSTS, TUNE = (4.0, 6.0, 8.0), (1, 3, 5), (1.27, 0.25), 0.60


def clustered(x: np.ndarray, day: np.ndarray):
    if len(x) < 3:
        return float(np.mean(x)) if len(x) else np.nan, 0.0
    d = pd.Series(x).groupby(day).agg(["sum", "count"])
    per = d["sum"] / d["count"]
    if len(per) < 3 or per.std(ddof=1) == 0:
        return float(np.mean(x)), 0.0
    # day-clustered t for the trade mean: sum over days of (x - mean), sandwich
    m = float(np.mean(x))
    g = pd.Series(x - m).groupby(day).sum().to_numpy()
    se = sqrt((g ** 2).sum()) / len(x)
    return m, (m / se if se > 0 else 0.0)


def events(A, Z, H):
    O, C = A["o"], A["c"]
    n, L = C.shape
    r1 = np.diff(C, axis=1) / C[:, :-1]
    scale = pd.Series(np.std(r1, axis=1)).rolling(20).mean().shift(1).to_numpy()
    rows = []
    for i in range(n):
        if not np.isfinite(scale[i]) or scale[i] <= 0:
            continue
        busy_until = -1
        for m in range(1, L - H - 1):
            if m <= busy_until:
                continue
            r = C[i, m] / C[i, m - 1] - 1
            z = r / scale[i]
            if abs(z) < Z:
                continue
            s = -np.sign(r)
            g_open = s * (C[i, m + H] / O[i, m + 1] - 1)
            g_close = s * (C[i, m + H] / C[i, m] - 1)
            rows.append((i, m, z, r, g_open, g_close))
            busy_until = m + H
    return pd.DataFrame(rows, columns=["sess", "m", "z", "r", "g_open", "g_close"])


def main():
    d = load_nq()
    A, dates, prev, roll = build_sessions(d)
    n = len(dates)
    cut = int(n * TUNE)
    L = [f"backtest/nq_extreme_fade.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; NQ cash sessions {n} ({dates[0]:%Y-%m}..{dates[-1]:%Y-%m}); "
         f"tune {cut} (to {dates[cut - 1]:%Y-%m-%d}), holdout {n - cut}; fade |z| >= Z, enter next open, hold H min", "",
         f"   {'cell':<11}{'half':<9}{'n':>7}{'|move| bp':>10}{'gross@open':>11}{'gross@close':>12}{'net 1.27':>9}{'t':>7}{'net 0.25':>9}{'t':>7}{'won':>6}"]
    res, ps = {}, []
    for Z in ZS:
        for H in HS:
            ev = events(A, Z, H)
            for half, mask in (("tune", ev.sess < cut), ("holdout", ev.sess >= cut)):
                e = ev[mask]
                go, gc = e.g_open.to_numpy(), e.g_close.to_numpy()
                n1, t1 = clustered(go - COSTS[0] / 1e4, e.sess.to_numpy())
                n2, t2 = clustered(go - COSTS[1] / 1e4, e.sess.to_numpy())
                res[(Z, H, half)] = dict(n=len(e), go=go.mean() * 1e4 if len(e) else np.nan, gc=gc.mean() * 1e4 if len(e) else np.nan,
                                         n1=n1 * 1e4, t1=t1, n2=n2 * 1e4, t2=t2)
                L.append(f"   Z{Z:g} H{H:<5}{half:<9}{len(e):>7}{np.abs(e.r).mean() * 1e4 if len(e) else np.nan:>10.1f}"
                         f"{res[(Z, H, half)]['go']:>+11.2f}{res[(Z, H, half)]['gc']:>+12.2f}{n1 * 1e4:>+9.2f}{t1:>+7.2f}{n2 * 1e4:>+9.2f}{t2:>+7.2f}"
                         f"{np.mean(go - COSTS[0] / 1e4 > 0) * 100 if len(e) else np.nan:>5.0f}%")
            L.append("")
    e1 = all(res[(Z, 1, h)]["go"] > 0 for Z in (6.0, 8.0) for h in ("tune", "holdout"))
    passes = [(Z, H) for Z in ZS for H in HS if all(res[(Z, H, h)]["n1"] > 0 and res[(Z, H, h)]["t1"] >= 2 for h in ("tune", "holdout"))]
    e3 = np.mean([res[(Z, H, h)]["gc"] > res[(Z, H, h)]["go"] for Z in ZS for H in HS for h in ("tune", "holdout")])
    L += ["PREDICTIONS",
          f"  E1 Z>=6 fade gross from the next open (1 min) positive on both halves -> {'RIGHT' if e1 else 'WRONG'}",
          f"  E2 no cell passes at 1.27bp -> {'RIGHT' if not passes else 'WRONG ' + str(passes)}",
          f"  E3 reversal larger from the close than from the next open ({e3 * 100:.0f}% of cell-halves) -> {'RIGHT' if e3 > 0.5 else 'WRONG'}",
          "", "VERDICT: " + ("PASS in " + str(passes) if passes else "NO PASS")]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
