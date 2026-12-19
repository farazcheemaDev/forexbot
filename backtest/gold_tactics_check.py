"""AUDIT of gold_tactics.py's one PASS: SWING 'rsi56 mid & atrp high & comp low' (2026-12-13)

THE CANDIDATE  hourly gold, both sides at every decision, 2-ATR stop / 2R / 24 h: TEST 2022-26 excess +0.080R (t 3.1), both halves +0.080,
  net +0.035R a side. It has NO side condition, so it fires for LONG AND SHORT at the same moment and both beat their baselines: a bet on a
  big move either way (volatility), not a direction call. The checks, fixed before running:
  1 by side, and the PAIR (long + short together = a straddle of brackets) per moment
  2 by year 2010-2026
  3 cost 3 / 6 / 10 / 15bp round trip (the real spread widens exactly when volatility is high)
  4 by New York hour bucket and weekday (is it the Sunday reopen / Monday gap?)
  5 a second vendor: Exness USTEC... no - Exness XAUUSDm 1-min bars from MT5 (2026, mid prices with the REAL spread at entry): the same
    rule and bracket, charged the actual spread
REGISTERED (2026-12-13, before the run)
  A1 the pick's edge is the both-sides (straddle) effect: long and short each positive on TEST                     (75%)
  A2 at 10bp round trip the TEST net is negative                                                                   (70%)
  A3 on Exness 2026 with the real spread the rule's net per trade is <= 0                                          (65%)
RESULT (2026-12-13, logs/gold_tactics_check.txt) - A CANDIDATE, SMALL AND REGIME-DEPENDENT; A1 wrong, A2 right, A3 wrong.
  The rule always fires for BOTH sides at once (RSI56 middle is symmetric), so it is a PAIR of opposite brackets = a volatility bet: after
  volatile but range-bound hours (high ATR%, a tight 24-h range vs ATR, no 56-hour trend) gold tends to travel >= 2 ATR one way. Which side
  pays flips (TRAIN longs, VALIDATE / TEST shorts); the PAIR is positive in all three: +0.029R / +0.079R / +0.070R per moment at 3bp a
  side (1,862 TEST moments, ~400 a year). By year the rule is positive in volatile years (2010, 2016, 2020-22, 2025-26) and about flat to
  negative in 2011-15, 2017-19, 2023-24. Break-even cost ~6bp a side (TEST +0.035R at 3bp, -0.005R at 6bp, -0.058R at 10bp). Exness
  XAUUSDm 2026 with the real spread at entry (median 0.6bp): +0.080R a side vs +0.031R for every decision. Not in the numbers: swap
  (Exness XAUUSDm long -476 points a lot a night = ~$0.48 an ounce, short 0) and slippage. Size: the minimum 0.01 lot is 1 oz, so one
  side risks ~$29 at a 0.73% stop - a few thousand dollars of account at 1-2% risk, not low capital.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

import backtest.mt5_1m as M1
from backtest.gold_tactics import CACHE, DIR, PLAIN, T1, T2, trades
from backtest.crypto_tactics import rsi

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "gold_tactics_check.txt"


def thirds(D, c):
    tr = D.t < T1
    return np.nanquantile(D.loc[tr, c], [1 / 3, 2 / 3])


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    D = pd.read_pickle(str(CACHE).format("SWING"))
    # long rows carry the raw (long-aligned) features; rsi56 mid is symmetric in thirds? recompute both sides' cut points as the engine did
    L = D.copy()
    S = D.copy()
    S["rsi56"] = -S["rsi56"]
    both = pd.concat([L.assign(side=1), S.assign(side=-1)])
    lo_r, hi_r = np.nanquantile(both.loc[both.t < T1, "rsi56"], [1 / 3, 2 / 3])
    lo_a, hi_a = np.nanquantile(both.loc[both.t < T1, "atrp"], [1 / 3, 2 / 3])
    lo_c, hi_c = np.nanquantile(both.loc[both.t < T1, "comp"], [1 / 3, 2 / 3])
    fireL = (L.rsi56 > lo_r) & (L.rsi56 < hi_r) & (L.atrp >= hi_a) & (L.comp <= lo_c)
    fireS = (-L.rsi56 > lo_r) & (-L.rsi56 < hi_r) & (L.atrp >= hi_a) & (L.comp <= lo_c)
    t = D.t
    te = t >= T2
    pr(f"gold_tactics_check.py - SWING pick 'rsi56 mid & atrp high & comp low'; cut points rsi56 {lo_r:+.1f}/{hi_r:+.1f}, ATR% >= {hi_a:.5f}, "
       f"comp <= {lo_c:.2f}")
    pr(f"  fires on TEST: long {int((fireL & te).sum())}, short {int((fireS & te).sum())}, both at once {int((fireL & fireS & te).sum())}")
    pr("\n1  BY SIDE and the PAIR (net R per trade at 3bp; baseline = every decision, same side, same period)")
    for nm, m in (("TRAIN", t < T1), ("VALIDATE", (t >= T1) & (t < T2)), ("TEST", te)):
        bl, bs = D.PL[m].mean(), D.PS[m].mean()
        ql, qs = D.PL[m & fireL].mean(), D.PS[m & fireS].mean()
        pair = (D.PL + D.PS)[m & fireL & fireS].mean()
        pr(f"  {nm:<9} long {ql:+.3f} (baseline {bl:+.3f})  short {qs:+.3f} (baseline {bs:+.3f})  pair per moment {pair:+.3f}R")
    pr("\n2  BY YEAR (net R per trade, long and short rows of the rule pooled)")
    yr = t.dt.year
    for y in sorted(yr.unique()):
        m = yr == y
        v = np.r_[D.PL[m & fireL].to_numpy(), D.PS[m & fireS].to_numpy()]
        b = np.r_[D.PL[m].to_numpy(), D.PS[m].to_numpy()]
        pr(f"  {y}: rule {v.mean() if len(v) else float('nan'):+.3f}R (n {len(v):4d})   every decision {b.mean():+.3f}R")
    pr("\n3  COST (TEST net R per trade of the rule; cost in R = cost / stop %)")
    sp = 2 * D.atrp
    for bp in (3, 6, 10, 15):
        adj = (bp - 3) / 1e4 / sp
        v = np.r_[(D.PL - adj)[te & fireL].to_numpy(), (D.PS - adj)[te & fireS].to_numpy()]
        pr(f"  {bp:2d}bp: {v.mean():+.3f}R")
    pr(f"  (median stop on the rule's TEST trades {np.median(sp[te & fireL]) * 100:.2f}% of price)")
    pr("\n4  WHEN (TEST, rule trades pooled): by New York 4-hour bucket and weekday")
    for c, labs in (("hb", ["00-04", "04-08", "08-12", "12-16", "16-20", "20-24"]), ("wday", ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])):
        for k in sorted(D.loc[te & (fireL | fireS), c].unique()):
            m = te & (D[c] == k)
            v = np.r_[D.PL[m & fireL].to_numpy(), D.PS[m & fireS].to_numpy()]
            pr(f"  {c} {labs[int(k)]}: {v.mean():+.3f}R (n {len(v)})")
    # 5 Exness 2026
    b = M1.load("XAUUSDm") if (ROOT / "strategy_analysis/data/mt5_1m").exists() else None
    pr("\n5  EXNESS XAUUSDm 2026 (MT5 1-min mid bars with the real spread at entry)")
    try:
        b = M1.load("XAUUSDm")
        b["k"] = b.t // 3600000 * 3600000
        g = b.groupby("k").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"), sp=("sp_o", "first")).reset_index()
        o, h, l, c = (g[k].to_numpy(float) for k in "ohlc")
        pc = np.r_[c[0], c[:-1]]
        atr = pd.Series(np.maximum.reduce([h - l, abs(h - pc), abs(l - pc)])).rolling(14).mean().to_numpy()
        P = trades(o, h, l, c, atr, 24, 0.0)
        spr = np.r_[g.sp.to_numpy()[1:], np.nan] / o           # spread (price units) at the next bar's open, as a fraction
        cost_r = spr / (2 * atr / o)
        r56 = rsi(c, 56) - 50
        atrp = atr / c
        rng24 = pd.Series(h).rolling(24).max().to_numpy() - pd.Series(l).rolling(24).min().to_numpy()
        comp = rng24 / atr
        fl = (r56 > lo_r) & (r56 < hi_r) & (atrp >= hi_a) & (comp <= lo_c)
        fs = (-r56 > lo_r) & (-r56 < hi_r) & (atrp >= hi_a) & (comp <= lo_c)
        ok = np.isfinite(P[:, 0]) & np.isfinite(cost_r)
        v = np.r_[(P[:, 0] - cost_r)[ok & fl], (P[:, 1] - cost_r)[ok & fs]]
        bl = np.r_[(P[:, 0] - cost_r)[ok], (P[:, 1] - cost_r)[ok]]
        pr(f"  {pd.to_datetime(g.k.iloc[0], unit='ms').date()} .. {pd.to_datetime(g.k.iloc[-1], unit='ms').date()}: rule {v.mean():+.3f}R a trade "
           f"(n {len(v)}), every decision {bl.mean():+.3f}R; median real spread at the rule's entries "
           f"{np.nanmedian(spr[ok & (fl | fs)]) * 1e4:.1f}bp vs all {np.nanmedian(spr[ok]) * 1e4:.1f}bp")
        A3 = v.mean() <= 0
    except Exception as e:
        pr(f"  not available: {type(e).__name__} {e}")
        A3 = None
    lte, ste = D.PL[te & fireL].mean(), D.PS[te & fireS].mean()
    adj10 = 7 / 1e4 / sp
    v10 = np.r_[(D.PL - adj10)[te & fireL].to_numpy(), (D.PS - adj10)[te & fireS].to_numpy()].mean()
    pr("\n  PREDICTIONS")
    pr(f"   A1 long and short each positive on TEST -> {'RIGHT' if lte > 0 and ste > 0 else 'WRONG'} (long {lte:+.3f}, short {ste:+.3f})")
    pr(f"   A2 TEST net negative at 10bp -> {'RIGHT' if v10 < 0 else 'WRONG'} ({v10:+.3f}R)")
    pr(f"   A3 Exness 2026 real-spread net <= 0 -> {'n/a' if A3 is None else ('RIGHT' if A3 else 'WRONG')}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
