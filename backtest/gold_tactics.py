"""GOLD - THE FAST COMBINATION ENGINE: every 1-, 2- and 3-way combination of 62 conditions, two horizons, 2010-2026 (2026-12-13)

THE USER (2026-12-13): "run all types of combination on gold as well, no stone unturned, using the fast engine". Same engine as
crypto_tactics.py (exhaustive conjunctions, week-clustered t, train / validate / test, shifted null). Earlier gold work: gold_focus (no edge
beyond gold rising), gold_fade_stretch (his fade: loses), inside_bar_break (no edge), gold_news_breakout / gold_news_ticks (NFP straddle a
weak lead).
DATA  HistData minute bars (bid, New York clock fixed for the daylight-saving gap weeks), XAUUSD 2010-2026; for cross-market conditions
  EURUSD, USDJPY and SPXUSD minutes on the same clock.
HORIZONS
  SWING     decisions every hour on a closed 1h bar; stop 2 x ATR(14, 1h), target 2R, out after 24 bars
  INTRADAY  decisions every 15 min on a closed 15-min bar; stop 2 x ATR(14, 15m), target 2R, out after 16 bars (4 h)
  Both sides at every decision; in at the next bar's open, stop checked first, gaps fill at the open; COST 3bp round trip (Exness
  XAUUSDm spread + slippage; swap NOT charged - assumes a swap-free account, unconfirmed). P = net R.
CONDITIONS (closed bars only; directional ones lined up to the side; thirds cut on TRAIN)
  directional (16): last-bar / 4-bar / 24-bar / 120-bar return, place in the 24- and 120-bar range, RSI14, RSI56, EMA20-EMA50 / ATR,
    close vs EMA200, the move since the 18:00 New York day open, EUR/USD's last-bar and 24-bar return (a weaker dollar = gold up),
    S&P's last-bar and 24-bar return, USD/JPY's 24-bar return
  plain (4): ATR%, the 24-bar range / ATR (compression), New York hour bucket (6 x 4 h), weekday
  + LONG / SHORT = 62; rules = 39,773 per horizon.
EXCESS  gold rose 2024-26, so every rule is judged on its EXCESS over taking the same side at every decision in the same period (P minus
  that side's mean in the split); selection and pass use the excess t.
SPLIT  TRAIN 2010-2018, VALIDATE 2019-2021, TEST 2022-2026 (read once; also its two halves 2022-23 and 2024-26).
SELECTION / PASS  top 200 by TRAIN excess t (>= 300 trades, >= 100 in VALIDATE), pick = best VALIDATE excess t; PASS = TEST excess > 0
  with t >= 2 AND net R > 0 AND the excess positive in both test halves. Random-rule pass share and a shifted null as in crypto_tactics.
REGISTERED (2026-12-13, before the run)
  GD1 neither horizon's pick passes                                                                                (90%)
  GD2 the top-200 test pass share is within 2 points of random rules' at both horizons                             (85%)
  GD3 every-decision baselines lose after 3bp at INTRADAY on both sides in every split                             (75%)
RESULT (2026-12-13, logs/gold_tactics.txt; 598 s) - GD1 WRONG (the SWING pick passed), GD2 wrong, GD3 right.
  SWING (195,696 trade-sides): pick 'rsi56 mid & atrp high & comp low' TRAIN excess +0.071R t 3.9, VALIDATE +0.107 t 3.9, TEST 2022-26
    +0.080 t 3.1 (both halves +0.080), net +0.035R a trade -> PASS; 19.5% of the top 200 pass on TEST vs 3.9% of random rules; the real best
    TRAIN t 5.31 beats the shifted null (max 4.52). The family is 'compression' (comp low = volatile hours inside a tight 24-h range).
    Audit: gold_tactics_check.py (a both-sides volatility pair, small, regime-dependent, break-even ~6bp).
  INTRADAY (785,718): every decision loses -0.11..-0.18R; high ATR% beats the baseline hugely (t 14-26) only because a wider stop makes the
    3bp cost smaller in R - every top rule is still net negative (-0.06..-0.08R); 0% of the top 200 pass.
"""
from __future__ import annotations

import sys
import time
from itertools import combinations
from pathlib import Path

import numba as nb
import numpy as np
import pandas as pd

from backtest.histdata_1m import load
from backtest.crypto_tactics import eval_rules, rsi

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "gold_tactics.txt"
CACHE = ROOT / "strategy_analysis" / "data" / "gold_tactics_{}.pkl"
COST = 0.0003
DIR = ["r1", "r4", "r24", "r120", "pl24", "pl120", "rsi14", "rsi56", "emax", "e200", "dayr", "eur1", "eur24", "spx1", "spx24", "jpy24"]
PLAIN = ["atrp", "comp", "hb", "wday"]
HZ = {"SWING": (60, 24), "INTRADAY": (15, 16)}
T1, T2, TM = np.datetime64("2019-01-01"), np.datetime64("2022-01-01"), np.datetime64("2024-01-01")


def bars(pair, mins):
    d = load(pair)
    d["k"] = d.t // (mins * 60000) * mins * 60000
    b = d.groupby("k").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"), n=("c", "size")).reset_index()
    b = b[b.n >= max(2, mins // 3)]
    b["time"] = pd.to_datetime(b.k, unit="ms")
    return b.reset_index(drop=True)


@nb.njit
def trades(o, h, l, c, atr, hold, cost):
    n = len(c)
    out = np.full((n, 2), np.nan)
    for i in range(250, n - hold - 1):
        if not np.isfinite(atr[i]) or atr[i] <= 0:
            continue
        e = o[i + 1]
        sd = 2.0 * atr[i]
        sp = sd / e
        for si in range(2):
            side = 1.0 if si == 0 else -1.0
            stop, tgt = e - side * sd, e + side * 2.0 * sd
            x = np.nan
            for j in range(i + 1, i + hold + 1):
                if (side > 0 and l[j] <= stop) or (side < 0 and h[j] >= stop):
                    x = min(o[j], stop) if side > 0 else max(o[j], stop)
                    break
                if (side > 0 and h[j] >= tgt) or (side < 0 and l[j] <= tgt):
                    x = tgt
                    break
            if x != x:
                x = c[i + hold]
            out[i, si] = (side * (x / e - 1) - cost) / sp
    return out


def build(name, mins, hold):
    g = bars("XAUUSD", mins)
    t = g.time.to_numpy("datetime64[ns]")
    o, h, l, c = (g[k].to_numpy(float) for k in "ohlc")
    pc = np.r_[c[0], c[:-1]]
    atr = pd.Series(np.maximum.reduce([h - l, abs(h - pc), abs(l - pc)])).rolling(14).mean().to_numpy()
    P = trades(o, h, l, c, atr, hold, COST)
    S = pd.Series
    lag = lambda x, k: np.r_[np.full(k, np.nan), x[:-k]]
    ema = lambda x, n: S(x).ewm(span=n, adjust=False).mean().to_numpy()
    f = dict(r1=c / lag(c, 1) - 1, r4=c / lag(c, 4) - 1, r24=c / lag(c, 24) - 1, r120=c / lag(c, 120) - 1)
    for w in (24, 120):
        hh, ll = S(h).rolling(w).max().to_numpy(), S(l).rolling(w).min().to_numpy()
        f[f"pl{w}"] = (c - ll) / np.where(hh > ll, hh - ll, np.nan) - 0.5
    f.update(rsi14=rsi(c, 14) - 50, rsi56=rsi(c, 56) - 50, emax=(ema(c, 20) - ema(c, 50)) / atr, e200=c / ema(c, 200) - 1)
    ny = pd.DatetimeIndex(t).tz_localize("UTC").tz_convert("America/New_York")
    endt = ny + pd.Timedelta(minutes=mins)                       # the bar's close time, New York
    dkey = (endt - pd.Timedelta(hours=18)).normalize()           # futures day (18:00 New York)
    first = S(o).groupby(np.asarray(dkey)).transform("first").to_numpy()
    f["dayr"] = c / first - 1
    for pair, nm in (("EURUSD", "eur"), ("SPXUSD", "spx"), ("USDJPY", "jpy")):
        x = bars(pair, mins).set_index("time").c.reindex(pd.DatetimeIndex(t)).ffill(limit=2).to_numpy()
        if nm != "jpy":
            f[f"{nm}1"] = x / lag(x, 1) - 1
        f[f"{nm}24"] = x / lag(x, 24) - 1
    rng24 = S(h).rolling(24).max().to_numpy() - S(l).rolling(24).min().to_numpy()
    f.update(atrp=atr / c, comp=rng24 / atr, hb=(endt.hour // 4).to_numpy().astype(float), wday=endt.weekday.to_numpy().astype(float))
    D = pd.DataFrame(f)
    D["t"] = t
    D["PL"], D["PS"] = P[:, 0], P[:, 1]
    D = D[np.isfinite(D.PL) & np.isfinite(D.PS)].reset_index(drop=True)
    D.to_pickle(str(CACHE).format(name))
    return D


def run(name, mins, hold, pr):
    pk = Path(str(CACHE).format(name))
    D = pd.read_pickle(pk) if pk.exists() and "--rebuild" not in sys.argv else build(name, mins, hold)
    L = D.copy()
    L["side"], L["P"] = 1, D.PL
    Sx = D.copy()
    Sx["side"], Sx["P"] = -1, D.PS
    for c in DIR:
        Sx[c] = -Sx[c]
    X = pd.concat([L, Sx], ignore_index=True).sort_values(["t", "side"], kind="stable").reset_index(drop=True)
    t = X.t.to_numpy("datetime64[ns]")
    side = X.side.to_numpy()
    P = X.P.to_numpy(float)
    split = np.where(t < T1, 0, np.where(t < T2, 1, 2))
    Pe = P.copy()
    base = {}
    for sp in (0, 1, 2):
        for sd in (1, -1):
            m = (split == sp) & (side == sd)
            base[(sp, sd)] = P[m].mean()
            Pe[m] = P[m] - P[m].mean()
    tr = split == 0
    names, CM = [], []
    for c in DIR + PLAIN:
        v = X[c].to_numpy(float)
        lo, hi = np.nanquantile(v[tr], [1 / 3, 2 / 3])
        for lab, m in (("low", v <= lo), ("mid", (v > lo) & (v < hi)), ("high", v >= hi)):
            names.append(f"{c} {lab}")
            CM.append(m)
    names += ["LONG", "SHORT"]
    CM += [side == 1, side == -1]
    cond = np.array(CM, np.uint8)
    nc = len(names)
    R = np.array([(i, -1, -1) for i in range(nc)] + [(i, j, -1) for i, j in combinations(range(nc), 2)] +
                 [tuple(x) for x in combinations(range(nc), 3)], np.int64)
    wk = ((t.astype("datetime64[D]").astype(np.int64) + 3) // 7).astype(np.int64)
    N = len(X)
    i1, i2, im = int(np.searchsorted(t, T1)), int(np.searchsorted(t, T2)), int(np.searchsorted(t, TM))
    u = np.ones(N, bool)
    pr(f"\n=== {name}: {mins}-min decisions, up to {hold} bars; {N:,} trade-sides {pd.Timestamp(t[0]).date()} .. {pd.Timestamp(t[-1]).date()}")
    for sp, lab in ((0, "TRAIN 2010-18"), (1, "VALIDATE 2019-21"), (2, "TEST 2022-26")):
        pr(f"  baseline {lab:<17} every decision: long {base[(sp, 1)]:+.3f}R  short {base[(sp, -1)]:+.3f}R per trade")
    TR = eval_rules(R, cond, Pe, wk, u, 0, i1)
    VA = eval_rules(R, cond, Pe, wk, u, i1, i2)
    TE = eval_rules(R, cond, Pe, wk, u, i2, N)
    TEa = eval_rules(R, cond, Pe, wk, u, i2, im)
    TEb = eval_rules(R, cond, Pe, wk, u, im, N)
    TEn = eval_rules(R, cond, P, wk, u, i2, N)
    okr = (TR[:, 0] >= 300) & (VA[:, 0] >= 100)
    sc = np.where(okr, TR[:, 2], -np.inf)
    top = np.argsort(-sc)[:200]
    lab = lambda r: " & ".join(names[x] for x in R[r] if x >= 0)
    pr("  TOP 10 by TRAIN excess t -> VALIDATE -> TEST (excess over the same side's baseline, R per trade; TEST net R)")
    for r in top[:10]:
        pr(f"    {lab(r)[:58]:<58} TR {TR[r, 1]:+.3f} t{TR[r, 2]:+5.1f} n{int(TR[r, 0]):6d} | VA {VA[r, 1]:+.3f} t{VA[r, 2]:+5.1f} | "
           f"TE {TE[r, 1]:+.3f} t{TE[r, 2]:+5.1f} net {TEn[r, 1]:+.3f}")
    pick = top[int(np.nanargmax(VA[top, 2]))]
    passed = TE[pick, 1] > 0 and TE[pick, 2] >= 2 and TEn[pick, 1] > 0 and TEa[pick, 1] > 0 and TEb[pick, 1] > 0
    pr(f"  PICK: {lab(pick)}")
    pr(f"    TRAIN {TR[pick, 1]:+.3f} t {TR[pick, 2]:+.1f} | VALIDATE {VA[pick, 1]:+.3f} t {VA[pick, 2]:+.1f} | TEST excess {TE[pick, 1]:+.3f} "
       f"t {TE[pick, 2]:+.1f} n {int(TE[pick, 0])} (2022-23 {TEa[pick, 1]:+.3f}, 2024-26 {TEb[pick, 1]:+.3f}), net {TEn[pick, 1]:+.3f}R "
       f"-> {'PASS' if passed else 'NO PASS'}")
    pas = lambda ix: np.mean((TE[ix, 1] > 0) & (TE[ix, 2] >= 2) & (TEn[ix, 1] > 0) & (TEa[ix, 1] > 0) & (TEb[ix, 1] > 0))
    rg = np.random.default_rng(1314)
    rnd = rg.choice(np.flatnonzero(okr), 5000, replace=False)
    sh_top, sh_rnd = pas(top), pas(rnd)
    pr(f"  top 200 passing on TEST: {sh_top * 100:.1f}%  vs random rules {sh_rnd * 100:.1f}%")
    best = []
    for k in range(20):
        Pn = Pe.copy()
        Pn[:i1] = np.roll(Pe[:i1], int(rg.integers(i1 // 6, i1 // 2)))
        Tn = eval_rules(R, cond, Pn, wk, u, 0, i1)
        best.append(np.nanmax(np.where(Tn[:, 0] >= 300, Tn[:, 2], -np.inf)))
    pr(f"  shifted null best TRAIN t: median {np.median(best):.2f}, max {np.max(best):.2f}; real {sc[top[0]]:.2f}")
    lose = all(base[(sp, sd)] < 0 for sp in (0, 1, 2) for sd in (1, -1))
    return passed, abs(sh_top - sh_rnd) <= 0.02, lose


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    t_ = time.time()
    pr("gold_tactics.py - XAUUSD (HistData minutes), 62 conditions, 39,773 rules per horizon, 3bp a round trip")
    res = {nm: run(nm, mins, hold, pr) for nm, (mins, hold) in HZ.items()}
    pr(f"\n  ({time.time() - t_:.0f} s)")
    pr("  PREDICTIONS")
    pr(f"   GD1 neither pick passes -> {'RIGHT' if not any(r[0] for r in res.values()) else 'WRONG'}")
    pr(f"   GD2 top-200 pass share within 2 points of random at both -> {'RIGHT' if all(r[1] for r in res.values()) else 'WRONG'}")
    pr(f"   GD3 intraday baselines lose on both sides in every split -> {'RIGHT' if res['INTRADAY'][2] else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
