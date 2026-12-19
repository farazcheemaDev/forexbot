"""s? (crypto) - THE FAST COMBINATION ENGINE ON CRYPTO: every 1-, 2- and 3-way combination of 62 conditions on the PIT top-40 perps (2026-12-13)

THE USER (2026-12-13): "the engine to check combinations - can we use it now to check combinations on crypto as well, less capital" ->
"yes build and run it". Earlier crypto combination work (candle_scan, rsi_ratio, indicator_model, all_sources_model, combo_meta / combo_wide,
sweep_confluence) found nothing tradable; this is the exhaustive conjunction search the NASDAQ engine (nq_tactics16.py) ran, on crypto.
UNIVERSE  Binance USDT perps, point-in-time top 40 by the prior month's volume (pair_lab.universe(), dead coins in; hourly bars with the
  >7-day halt cut). Decisions every 4 hours (00, 04, ... UTC) on a closed hourly bar, for coin-months in the top 40.
TRADE (both sides at every decision)  in at the next hour's open; stop 2 x ATR(14, 1h) (checked first, gaps fill at the open), target 2R
  (4 ATR), out at the close 24 hours later; 12bp round trip and funding (funding_cum) charged. P = net result in R (risk units); sized at a
  fixed risk per trade, Bitget's $5 minimum fits from ~$50 at 1% risk.
CONDITIONS (all read at the decision bar; directional ones lined up to the trade's side; cut into thirds on the TRAIN rows)
  directional (16): 1h / 4h / 24h / 7-day return, place in the 24h and 7-day range, RSI14 (1h) and RSI56 (~4h), EMA20-EMA50 / ATR,
    close vs EMA200, BTC's 24h and 7-day return, breadth (share of the top 40 up over 24h / 7 days), the coin's 24h return minus BTC's,
    funding (the side's carry: -side x the last rate)
  plain (4): ATR% (volatility), last hour's volume / its 24h median, 24h volume / its 30-day daily median, the 4-hour slot of the day
  + LONG / SHORT = 62 conditions; rules = all singles, pairs and triples = 39,773.
SPLIT  coins split in two halves by name (fixed hash): group A is used to learn; group B is never seen until the test. TRAIN 2020-2023 (A),
  VALIDATE 2024 (A), TEST 2025-01 on (A and B, read once).
STATS  per-trade mean net R, t clustered by ISO week (overlapping trades and the 40 coins share one market); a rule needs >= 300 TRAIN
  trades and >= 100 VALIDATE trades.
SELECTION  the 200 best rules by TRAIN t; among them the best VALIDATE t is the pick. PASS = the pick's TEST mean > 0 with t >= 2 on group A
  AND on group B. Also: how many of the top 200 are positive with t >= 2 on TEST (both groups), against random rules; and a shifted null
  (outcomes moved 60+ days against the conditions, 20 times) for the best TRAIN t.
REGISTERED (2026-12-13, before the run)
  K1 the pick does not pass (positive with t >= 2 on both coin groups in the test years)                           (92%)
  K2 the real best TRAIN t is inside the shifted null's range (below its maximum)                                 (60%)
  K3 the share of the top 200 that pass on TEST is within 2 points of random rules'                                (85%)
RESULT (2026-12-13, logs/crypto_tactics.txt; 898 s) - NO PASS. K1, K3 right; K2 wrong (the real best TRAIN t 3.82 is above the shifted
  null's max 3.35: there is a little real structure in 2020-2023 that does not last).
  359 coins (A 182 / B 177), 1,097,686 trade-sides. Baselines lose everywhere (longs -0.06..-0.11R, shorts -0.03..+0.01R per trade after
  12bp + funding). The top rules on 2020-23 are 'buy strength / volatile coins when BTC fell in the last 24h' (+0.07..+0.18R, t 3.2-3.8);
  the pick (RSI middle + BTC down 24h + high ATR%) TRAIN +0.086R t 3.3, VALIDATE +0.121R t 2.7, TEST 2025-26 +0.017R (t 0.5) on the
  learned coins and -0.044R (t -1.1) on the unseen ones. Of the top 200, 0.0% pass on TEST in both groups (random rules 0.0%).
"""
from __future__ import annotations

import sys
import time
import zlib
from itertools import combinations
from pathlib import Path

import numba as nb
import numpy as np
import pandas as pd

from backtest import pair_lab as pl
from backtest.capitulation_wide import PERPS, funding_cum
from backtest.sweep_confluence import last_rate

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "crypto_tactics.txt"
CACHE = ROOT / "strategy_analysis" / "data" / "crypto_tactics.npz"
FEE, HOLD, STOPK, RR = 0.0012, 24, 2.0, 2.0
DIR = ["r1", "r4", "r24", "r168", "pl24", "pl168", "rsi14", "rsi56", "emax", "e200", "btc24", "btc168", "br24", "br168", "rel24", "fund"]
PLAIN = ["atrp", "volr", "vold", "slot"]
TRAIN_END, VAL_END = np.datetime64("2024-01-01"), np.datetime64("2025-01-01")


def rsi(c, n):
    d = np.diff(c, prepend=c[0])
    up = pd.Series(np.clip(d, 0, None)).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
    dn = pd.Series(np.clip(-d, 0, None)).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
    return 100 - 100 / (1 + up / np.where(dn > 0, dn, 1e-12))


@nb.njit
def trades(o, h, l, c, atr, fc, idx, hold, stopk, rr, fee):
    n = len(c)
    out = np.full((len(idx), 2), np.nan)
    for q in range(len(idx)):
        i = idx[q]
        if i + hold + 1 >= n or not np.isfinite(atr[i]) or atr[i] <= 0:
            continue
        e = o[i + 1]
        sd = stopk * atr[i]
        sp = sd / e
        for si in range(2):
            side = 1.0 if si == 0 else -1.0
            stop = e - side * sd
            tgt = e + side * rr * sd
            x = np.nan
            jx = i + hold
            for j in range(i + 1, i + hold + 1):
                if (side > 0 and l[j] <= stop) or (side < 0 and h[j] >= stop):
                    x = min(o[j], stop) if side > 0 else max(o[j], stop)
                    jx = j
                    break
                if (side > 0 and h[j] >= tgt) or (side < 0 and l[j] <= tgt):
                    x = tgt
                    jx = j
                    break
            if x != x:
                x = c[i + hold]
            g = side * (x / e - 1) - side * (fc[jx] - fc[i + 1]) / e
            out[q, si] = (g - fee) / sp
    return out


def build():
    H = pl.hourly_all()
    el = pl.universe()
    btc = H["BTCUSDT"].set_index("time").close
    # breadth: share of eligible coins up over 24h / 168h at each hour
    closes = {s: h.set_index("time").close for s, h in H.items()}
    C = pd.DataFrame(closes)
    months = C.index.strftime("%Y-%m")
    E = pd.DataFrame({s: [m in el.get(s, set()) for m in months] for s in C.columns}, index=C.index)
    up24 = (C / C.shift(24) - 1 > 0).where(E & C.shift(24).notna())
    up168 = (C / C.shift(168) - 1 > 0).where(E & C.shift(168).notna())
    br24, br168 = up24.mean(1), up168.mean(1)
    b24, b168 = btc / btc.shift(24) - 1, btc / btc.shift(168) - 1
    rows = []
    for s, hh in H.items():
        t = hh.time.to_numpy("datetime64[ns]")
        o, h, l, c, q = (hh[k].to_numpy(float) for k in ("open", "high", "low", "close", "qvol"))
        ym = pd.DatetimeIndex(t).strftime("%Y-%m").to_numpy()
        elig = np.array([m in el[s] for m in ym]) if el.get(s) else np.zeros(len(t), bool)
        hr = pd.DatetimeIndex(t).hour.to_numpy()
        # decision bar i = the hour bar ending at a 4h boundary: bar with hour % 4 == 3 (closes at hh+1)
        ok = elig & (hr % 4 == 3)
        ok[:200] = False
        cont = np.zeros(len(t), bool)
        cont[168:] = (t[168:] - t[:-168]) == np.timedelta64(168, "h")
        ok &= cont
        idx = np.flatnonzero(ok)
        if not len(idx):
            continue
        pc_ = np.r_[c[0], c[:-1]]
        tr = np.maximum.reduce([h - l, np.abs(h - pc_), np.abs(l - pc_)])
        atr = pd.Series(tr).rolling(14).mean().to_numpy()
        fc = funding_cum(s, t, hh)
        P = trades(o, h, l, c, atr, fc, idx, HOLD, STOPK, RR, FEE)
        S = pd.Series
        ema = lambda x, n: S(x).ewm(span=n, adjust=False).mean().to_numpy()
        lag = lambda x, k: np.r_[np.full(k, np.nan), x[:-k]]
        r1, r4, r24, r168 = c / lag(c, 1) - 1, c / lag(c, 4) - 1, c / lag(c, 24) - 1, c / lag(c, 168) - 1
        h24, l24 = S(h).rolling(24).max().to_numpy(), S(l).rolling(24).min().to_numpy()
        h168, l168 = S(h).rolling(168).max().to_numpy(), S(l).rolling(168).min().to_numpy()
        qmed = S(q).rolling(24).median().shift(1).to_numpy()
        q24 = S(q).rolling(24).sum().to_numpy()
        q24med = S(q24).rolling(720).median().to_numpy()
        rate = last_rate(s, t)
        ti = pd.DatetimeIndex(t[idx])
        f = dict(r1=r1[idx], r4=r4[idx], r24=r24[idx], r168=r168[idx],
                 pl24=((c - l24) / np.where(h24 > l24, h24 - l24, np.nan) - 0.5)[idx],
                 pl168=((c - l168) / np.where(h168 > l168, h168 - l168, np.nan) - 0.5)[idx],
                 rsi14=(rsi(c, 14) - 50)[idx], rsi56=(rsi(c, 56) - 50)[idx], emax=((ema(c, 20) - ema(c, 50)) / atr)[idx],
                 e200=(c / ema(c, 200) - 1)[idx], btc24=b24.reindex(ti).to_numpy(), btc168=b168.reindex(ti).to_numpy(),
                 br24=br24.reindex(ti).to_numpy() - 0.5, br168=br168.reindex(ti).to_numpy() - 0.5,
                 rel24=r24[idx] - b24.reindex(ti).to_numpy(), fund=-rate[idx],
                 atrp=(atr / c)[idx], volr=(q / np.where(qmed > 0, qmed, np.nan))[idx],
                 vold=(q24 / np.where(q24med > 0, q24med, np.nan))[idx], slot=(hr[idx] // 4).astype(float))
        df = pd.DataFrame(f)
        df["t"] = t[idx] + np.timedelta64(1, "h")
        df["coin"] = s
        df["PL"], df["PS"] = P[:, 0], P[:, 1]
        rows.append(df)
    D = pd.concat(rows, ignore_index=True)
    D = D[np.isfinite(D.PL) & np.isfinite(D.PS)].sort_values("t", kind="stable").reset_index(drop=True)
    D.to_pickle(CACHE.with_suffix(".pkl"))
    return D


@nb.njit(parallel=True)
def eval_rules(R, cond, P, wk, use, s0, s1):
    nr = R.shape[0]
    out = np.full((nr, 3), np.nan)
    for r in nb.prange(nr):
        a, b, c3 = R[r, 0], R[r, 1], R[r, 2]
        n = 0
        sm = 0.0
        S2 = 0.0
        SN = 0.0
        N2 = 0.0
        G = 0
        cw = -1
        ws = 0.0
        wn = 0
        for i in range(s0, s1):
            if not use[i] or not cond[a, i] or (b >= 0 and not cond[b, i]) or (c3 >= 0 and not cond[c3, i]):
                continue
            if wk[i] != cw:
                if wn > 0:
                    S2 += ws * ws
                    SN += ws * wn
                    N2 += wn * wn
                    G += 1
                cw = wk[i]
                ws = 0.0
                wn = 0
            ws += P[i]
            wn += 1
            n += 1
            sm += P[i]
        if wn > 0:
            S2 += ws * ws
            SN += ws * wn
            N2 += wn * wn
            G += 1
        if n < 2 or G < 2:
            continue
        mu = sm / n
        v = (S2 - 2 * mu * SN + mu * mu * N2) * G / (G - 1) / (n * n)
        out[r, 0] = n
        out[r, 1] = mu
        out[r, 2] = mu / np.sqrt(v) if v > 1e-12 else np.nan
    return out


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    t_ = time.time()
    pk = CACHE.with_suffix(".pkl")
    D = pd.read_pickle(pk) if pk.exists() and "--rebuild" not in sys.argv else build()
    # stack long and short rows
    L = D.copy()
    L["side"], L["P"] = 1, D.PL
    S_ = D.copy()
    S_["side"], S_["P"] = -1, D.PS
    for c in DIR:
        S_[c] = -S_[c]
    X = pd.concat([L, S_], ignore_index=True).sort_values(["t", "side"], kind="stable").reset_index(drop=True)
    t = X.t.to_numpy("datetime64[ns]")
    grpA = np.array([zlib.crc32(c.encode()) % 2 == 0 for c in X.coin])
    tr = t < TRAIN_END
    va = (t >= TRAIN_END) & (t < VAL_END)
    te = t >= VAL_END
    names, CM = [], []
    trA = tr & grpA
    for c in DIR + PLAIN:
        v = X[c].to_numpy(float)
        lo, hi = np.nanquantile(v[trA], [1 / 3, 2 / 3])
        for lab, m in (("low", v <= lo), ("mid", (v > lo) & (v < hi)), ("high", v >= hi)):
            names.append(f"{c} {lab}")
            CM.append(m)
    names += ["LONG", "SHORT"]
    CM += [X.side.to_numpy() == 1, X.side.to_numpy() == -1]
    cond = np.array(CM, np.uint8)
    nc = len(names)
    R = np.array([(i, -1, -1) for i in range(nc)] + [(i, j, -1) for i, j in combinations(range(nc), 2)] +
                 [tuple(x) for x in combinations(range(nc), 3)], np.int64)
    P = X.P.to_numpy(float)
    wk = ((t.astype("datetime64[D]").astype(np.int64) + 3) // 7).astype(np.int64)
    i_tr1, i_va0, i_va1, i_te0 = int(np.searchsorted(t, TRAIN_END)), int(np.searchsorted(t, TRAIN_END)), int(np.searchsorted(t, VAL_END)), int(np.searchsorted(t, VAL_END))
    N = len(X)
    allu = np.ones(N, bool)
    pr(f"crypto_tactics.py - {X.coin.nunique()} coins (group A {X.coin[grpA].nunique()}, B {X.coin[~grpA].nunique()}), {N:,} trade-sides "
       f"({pd.Timestamp(t[0]).date()} .. {pd.Timestamp(t[-1]).date()}); {nc} conditions; {len(R):,} rules")
    base = {}
    for nm, m in (("TRAIN A", tr & grpA), ("VAL A", va & grpA), ("TEST A", te & grpA), ("TEST B", te & ~grpA)):
        for sd in (1, -1):
            mm = m & (X.side.to_numpy() == sd)
            base[(nm, sd)] = P[mm].mean()
        pr(f"  baseline {nm:<8} every decision: long {base[(nm, 1)]:+.3f}R  short {base[(nm, -1)]:+.3f}R per trade")
    uA, uB = grpA, ~grpA
    TR = eval_rules(R, cond, P, wk, uA, 0, i_tr1)
    VA = eval_rules(R, cond, P, wk, uA, i_va0, i_va1)
    TA = eval_rules(R, cond, P, wk, uA, i_te0, N)
    TB = eval_rules(R, cond, P, wk, uB, i_te0, N)
    okr = (TR[:, 0] >= 300) & (VA[:, 0] >= 100)
    sc = np.where(okr, TR[:, 2], -np.inf)
    top = np.argsort(-sc)[:200]
    lab = lambda r: " & ".join(names[x] for x in R[r] if x >= 0)
    pr(f"\nTOP 15 BY TRAIN t (group A, 2020-2023)  -> VALIDATE 2024 (A) -> TEST 2025-26 (A / B), mean net R per trade and t")
    for r in top[:15]:
        pr(f"  {lab(r)[:60]:<60} TR {TR[r, 1]:+.3f} t{TR[r, 2]:+5.1f} n{int(TR[r, 0]):6d} | VA {VA[r, 1]:+.3f} t{VA[r, 2]:+5.1f} | "
           f"TE-A {TA[r, 1]:+.3f} t{TA[r, 2]:+5.1f} n{int(TA[r, 0]) if TA[r, 0] == TA[r, 0] else 0:5d} | TE-B {TB[r, 1]:+.3f} t{TB[r, 2]:+5.1f}")
    pick = top[int(np.nanargmax(VA[top, 2]))]
    passed = (TA[pick, 1] > 0 and TA[pick, 2] >= 2) and (TB[pick, 1] > 0 and TB[pick, 2] >= 2)
    pr(f"\nPICK (best VALIDATE t among the top 200): {lab(pick)}")
    pr(f"  TRAIN {TR[pick, 1]:+.3f}R t {TR[pick, 2]:+.1f} n {int(TR[pick, 0])} | VALIDATE {VA[pick, 1]:+.3f}R t {VA[pick, 2]:+.1f} n "
       f"{int(VA[pick, 0])} | TEST A {TA[pick, 1]:+.3f}R t {TA[pick, 2]:+.1f} n {int(TA[pick, 0])} | TEST B {TB[pick, 1]:+.3f}R t "
       f"{TB[pick, 2]:+.1f} n {int(TB[pick, 0])}  -> {'PASS' if passed else 'NO PASS'}")
    pas = lambda ix: np.mean((TA[ix, 1] > 0) & (TA[ix, 2] >= 2) & (TB[ix, 1] > 0) & (TB[ix, 2] >= 2))
    rng = np.random.default_rng(1213)
    rnd = rng.choice(np.flatnonzero(okr), 5000, replace=False)
    pr(f"  share of the top 200 positive with t >= 2 on TEST in both groups: {pas(top) * 100:.1f}%; random eligible rules: "
       f"{pas(rnd) * 100:.1f}%")
    # shifted null on TRAIN
    best = []
    for k in range(20):
        sh = int(rng.integers(i_tr1 // 6, i_tr1 // 2))
        Pn = P.copy()
        Pn[:i_tr1] = np.roll(P[:i_tr1], sh)
        Tn = eval_rules(R, cond, Pn, wk, uA, 0, i_tr1)
        best.append(np.nanmax(np.where(Tn[:, 0] >= 300, Tn[:, 2], -np.inf)))
    pr(f"\nSHIFTED NULL (20 shifts of the outcomes): best TRAIN t median {np.median(best):.2f}, max {np.max(best):.2f}; real best "
       f"{sc[top[0]]:.2f}")
    pr(f"\n  ({time.time() - t_:.0f} s)")
    pr("  PREDICTIONS")
    pr(f"   K1 the pick does not pass -> {'RIGHT' if not passed else 'WRONG'}")
    pr(f"   K2 real best TRAIN t below the null max -> {'RIGHT' if sc[top[0]] < np.max(best) else 'WRONG'}")
    pr(f"   K3 top-200 test pass share within 2 points of random -> {'RIGHT' if abs(pas(top) - pas(rnd)) <= 0.02 else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
