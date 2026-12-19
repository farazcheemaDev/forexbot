"""A FIXED SIDE PATTERN AT FIXED CLOCK TIMES, EVERY DAY, CARING ABOUT NOTHING ELSE (2026-12-14)

THE USER (2026-12-14), after s186: "on every day if we follow the same pattern buy buy sell sell ... without caring about anything and
aligning them with the best seconds of NASDAQ or the clock".
DATA     Exness USTECm ticks, 225 days 2026-01-02 .. 11-20 (his_decompose.ticks: the CASH session 09:30-17:00 New York, mid + real
         spread); a 1-second mid grid per day. (Today's sitting was pre-market; the tick cache holds the cash session only.)
SITTING  8 trades, one every 90 s (his cadence today: 9 clicks in 14 min), starting at a clock time T0 (every 5 minutes, 09:35 .. 15:30
         New York = 72 starts) and a second of the minute o (0, 5, .., 55 = 12 offsets).
PATTERNS BBSS, SSBB, BSBS, SBSB, BBBB, SSSS (repeated over the 8 trades) and HIS: today's own sequence S B B S S B B S S at his own
         spacing (0, 229, 248, 423, 482, 526, 680, 753, 828 s from the first click).
TRADE    a +-7 bracket on the mid from the second's last tick, at most 600 s (else marked at 600 s), minus the real spread at entry.
SPLIT    learn = the first 60% of days, check = the last 40%. The 'best clock' = the (pattern, start, offset) with the best learn mean;
         read once on check. Also: the top 20 learn configs on check, and every pattern averaged over all clocks.
REGISTERED (2026-12-14, before the run)
  P1 the learn-best config nets <= 0 a trade on check (after the spread)                                                    (85%)
  P2 every pattern averaged over all clocks is within +-0.3 points of 0 a trade BEFORE the spread                             (80%)
  P3 under 60% of the top 20 learn configs are positive on check after the spread                                           (80%)
RESULT (2026-12-14, logs/his_pattern_clock.txt; 42 s) - P1, P2, P3 all RIGHT. 225 days, 6,048 configs.
  Every pattern, his own sequence at his own spacing included, averages -0.06 .. +0.06 points a trade BEFORE costs (a coin) and
  -1.5 .. -2.3 after the spread (median 2.16 points in the cash session); 0 of 6,048 configs net-positive on either half. The 'best clock'
  (SBSB at 15:25:40) learn -1.46 -> check -1.52; top 20 learn configs 0 of 20 positive on check; learn vs check rank correlation +0.014:
  which clock and second 'worked' before says nothing about later. A side chosen without reading the market makes the spread's loss.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

from backtest.his_decompose import ticks

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_pattern_clock.txt"
SPAN = 23400 + 900
STARTS = np.arange(5 * 60, 6 * 3600 + 1, 300)                 # 09:35 .. 15:30
OFFS = np.arange(0, 60, 5)
PATS = {"BBSS": [1, 1, -1, -1], "SSBB": [-1, -1, 1, 1], "BSBS": [1, -1], "SBSB": [-1, 1], "BBBB": [1], "SSSS": [-1]}
HIS_SIDES = [-1, 1, 1, -1, -1, 1, 1, -1, -1]
HIS_GAPS = [0, 229, 248, 423, 482, 526, 680, 753, 828]


@njit(cache=True)
def long_out(g, k, w):
    n = len(g)
    out = np.full(n, np.nan)
    for t in range(n - w):
        p0 = g[t]
        if p0 != p0:
            continue
        r = np.nan
        for j in range(t + 1, t + w + 1):
            d = g[j] - p0
            if d >= k:
                r = k
                break
            if d <= -k:
                r = -k
                break
        if r != r:
            r = g[t + w] - p0
        out[t] = r
    return out


def day_arrays(v):
    ts, mid, spr = v[:3]
    sec = np.arange(SPAN)
    i = np.searchsorted(ts, sec, "right") - 1
    ok = i >= 0
    g = np.where(ok, mid[np.clip(i, 0, None)], np.nan)
    sp = np.where(ok, spr[np.clip(i, 0, None)], np.nan)
    g[sec > ts[-1]] = np.nan
    return long_out(g, 7.0, 600), sp


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    C = ticks()
    days = sorted(C)
    L, SP = [], []
    for d in days:
        a, s = day_arrays(C[d])
        L.append(a)
        SP.append(s)
    L, SP = np.array(L), np.array(SP)
    nd = len(days)
    cut = int(nd * 0.6)
    pr(f"backtest/his_pattern_clock.py - {nd} days {days[0]:%Y-%m-%d} .. {days[-1]:%Y-%m-%d} (learn {cut} to {days[cut - 1]:%Y-%m-%d}, "
       f"check {nd - cut}); 8 trades every 90 s; median spread {np.nanmedian(SP[:, :23400]):.2f} points")
    rows = []
    for pn, pat in PATS.items():
        sides = np.array([pat[k % len(pat)] for k in range(8)])
        for T0 in STARTS:
            for o in OFFS:
                t = (T0 - T0 % 60) + o + 90 * np.arange(8)
                gross = (L[:, t] * sides).mean(1)
                net = (L[:, t] * sides - SP[:, t]).mean(1)
                rows.append(dict(pat=pn, T0=int(T0), o=int(o), gl=np.nanmean(gross[:cut]), nl=np.nanmean(net[:cut]),
                                 gc=np.nanmean(gross[cut:]), nc=np.nanmean(net[cut:])))
    # his own sequence at his own spacing, at every start
    hs = np.array(HIS_SIDES)
    for T0 in STARTS:
        for o in OFFS:
            t = (T0 - T0 % 60) + o + np.array(HIS_GAPS)
            gross = (L[:, t] * hs).mean(1)
            net = (L[:, t] * hs - SP[:, t]).mean(1)
            rows.append(dict(pat="HIS", T0=int(T0), o=int(o), gl=np.nanmean(gross[:cut]), nl=np.nanmean(net[:cut]),
                             gc=np.nanmean(gross[cut:]), nc=np.nanmean(net[cut:])))
    R = pd.DataFrame(rows)
    ny = lambda s: f"{9 + (30 * 60 + s) // 3600:02d}:{((30 * 60 + s) % 3600) // 60:02d}"  # noqa: E731
    pr(f"\n  {len(R):,} configs (7 patterns x {len(STARTS)} start times x {len(OFFS)} seconds-of-minute)")
    pr("\n  EVERY PATTERN, averaged over all clocks (points a trade; gross / after the spread)")
    for pn, g in R.groupby("pat", sort=False):
        pr(f"   {pn:<5} learn {g.gl.mean():+.2f} / {g.nl.mean():+.2f}    check {g.gc.mean():+.2f} / {g.nc.mean():+.2f}    "
           f"configs net-positive: learn {(g.nl > 0).mean() * 100:.0f}%, check {(g.nc > 0).mean() * 100:.0f}%")
    R = R.sort_values("nl", ascending=False).reset_index(drop=True)
    b = R.iloc[0]
    pr(f"\n  THE 'BEST CLOCK' (best learn net): {b.pat} starting {ny(b.T0)}:{b.o:02d} New York -> learn {b.nl:+.2f}, CHECK {b.nc:+.2f} "
       f"points a trade after the spread (gross {b.gc:+.2f})")
    top = R.head(20)
    pr("\n  TOP 20 learn configs:")
    for r in top.itertuples():
        pr(f"   {r.pat:<5} {ny(r.T0)}:{r.o:02d}   learn {r.nl:+6.2f}   check {r.nc:+6.2f}")
    pr(f"   positive on check: {(top.nc > 0).sum()} of 20; their mean check {top.nc.mean():+.2f}")
    rk = np.corrcoef(R.nl.rank(), R.nc.rank())[0, 1]
    pr(f"\n  learn vs check rank correlation over all configs {rk:+.3f} (0 = the clock that worked before says nothing about later)")
    hb = R[R.pat == "HIS"].iloc[0]
    pr(f"  HIS own sequence, best learn clock {ny(hb.T0)}:{hb.o:02d}: learn {hb.nl:+.2f}, check {hb.nc:+.2f}")
    pr("\n  PREDICTIONS")
    pr(f"   P1 learn-best nets <= 0 on check -> {'RIGHT' if b.nc <= 0 else 'WRONG'} ({b.nc:+.2f})")
    gm = R.groupby("pat").apply(lambda g: (g.gl.mean() + g.gc.mean()) / 2, include_groups=False)
    pr(f"   P2 every pattern within +-0.3 gross -> {'RIGHT' if (gm.abs() <= 0.3).all() else 'WRONG'} (" +
       ", ".join(f"{k} {v:+.2f}" for k, v in gm.items()) + ")")
    pr(f"   P3 under 12 of the top 20 positive on check -> {'RIGHT' if (top.nc > 0).sum() < 12 else 'WRONG'} ({(top.nc > 0).sum()})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
