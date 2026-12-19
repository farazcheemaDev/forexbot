"""s173 - CANDLE PATTERNS at his clicks, redone: 60 corrected clicks, 1 / 5 / 15-minute candles, taken vs skipped (2026-12-12)

THE USER (2026-12-12): "does candles have something to do, like candle patterns?" s31 (his_1m.py, 2026-09-26) tested 13 1-minute patterns
on 24 clean entries with the OLD clock (fixed UTC+5: his January-March clicks an hour off, s35) and nothing survived Holm (inside bar
2.09x, p 0.044). Never redone on the corrected clicks, never on 5- / 15-minute candles. This redoes it.
CANDLES  from the Exness mid as of each second; boundaries at whole 1 / 5 / 15 minutes (UTC = New York boundaries). C1 = the last closed
  candle, C2, C3 the ones before; F = the candle forming at the moment. Everything lined up to the side s (sell = the chart upside down).
PATTERNS (13 per timeframe, 39 in all; 'up' = the side's way)
  up      C1 closes up                         engulf  C1 up, C2 down, C1's body covers C2's
  hammer  wick against s >= 60% of C1's range, close in the s half        star_ag  wick toward s >= 60%, close in the other half
  inside  C1's range inside C2's               outside C1 up and its range covers C2's
  doji    |body| <= 10% of the range           three   C1, C2, C3 all up
  brk     C1 closes beyond C2's s-side extreme  mstar   C3 down (body >= 50% range), C2 body <= 30%, C1 up closing past C3's middle
  maru    C1 up, body >= 80% of range          f_ag    F against s so far (dip inside the forming candle)
  f_up    F up by >= 30% of C1's range
CLICKS / CONTROLS  trades() (61 NASDAQ clicks, corrected clocks), ticks from MT5 around each; controls = the same sittings' moments 2-20 min
  away, same second of the minute, >= 60 s from any click.
TESTS
  A ENRICHMENT  share of his clicks showing the pattern for HIS side vs the controls for HIS side (as s31); binomial p against the
    control share, Holm over the patterns with >= 3 of his clicks.
  B TAKEN vs SKIPPED  the same sittings' moments where the pattern fires (side = the pattern's side): the +-7 race (600 s, mid) vs his.
  C ALL DAYS  each pattern as a rule on every 37-s moment of the Exness tick days (10:00-19:18 New York; his sittings out), first and second
    half of the days: race win.
REGISTERED (2026-12-12, before the run)
  P1 no pattern is enriched at his clicks at Holm p < 0.05                                                         (75%)
  P2 for every pattern with >= 30 skipped moments, the skipped moments win 45-55% of the races                      (80%)
  P3 every pattern as a rule wins 47-53% on both halves of the days                                                (85%)
RESULT (2026-12-12, logs/his_candle_patterns.txt) - NO CANDLE PATTERN. P1, P3 right; P2 wrong only on the low side and on small cells
  (skipped 1-min outside bars 42.7% of 220, 1-min morning stars 41.9% of 93; on all days both ~49-50%).
  A: 39 patterns on 60 corrected clicks vs 2,184 same-sitting moments for his side: smallest Holm 0.24. Top: three 1-min candles his way
  in a row 23% of his clicks vs 11% (x2.05, raw p 0.007; s31 had x2.01 on 24); three 5-min candles his way LESS often (5% vs 16%, p 0.014)
  = he joins a fresh 1-minute push, not an old 5-minute run. B: in every pattern his clicks win 80-100%; the same pattern in the same
  sittings when he did not click wins 42-55% (most 47-53%). C: every pattern as a rule on 221 days (302,206 moment-sides): 47.4-51.6% on
  both halves of the days (three 1-min candles 48.9 / 49.1%).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid
from backtest.his_chart_compare import pull
from backtest.his_momentum_taken import holm

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_candle_patterns.txt"
TFS = (60, 300, 900)
NAMES = ["up", "engulf", "hammer", "star_ag", "inside", "outside", "doji", "three", "brk", "mstar", "maru", "f_ag", "f_up"]


def ohlc(x, a, b):
    seg = x[a:b + 1]
    return x[a], np.max(seg), np.min(seg), x[b]


def patterns(g, c, s, off):
    """dict name_tf -> bool for side s at index c; off = absolute second of index 0 (mod 900 is what matters)."""
    out = {}
    if c - 3 * 900 - 1 < 0:
        return None
    x = s * g
    for tf in TFS:
        b = c - ((off + c) % tf)
        if b - 3 * tf < 0 or not np.isfinite(x[b - 3 * tf:c + 1]).all():
            return None
        C1 = ohlc(x, b - tf, b)
        C2 = ohlc(x, b - 2 * tf, b - tf)
        C3 = ohlc(x, b - 3 * tf, b - 2 * tf)
        o, h, l, cl = C1
        rng = h - l
        body = cl - o
        k = f"_{tf // 60}m"
        if rng <= 0:
            for n in NAMES:
                out[n + k] = False
            continue
        lo_w = min(o, cl) - l
        hi_w = h - max(o, cl)
        out["up" + k] = body > 0
        out["engulf" + k] = body > 0 and C2[3] < C2[0] and cl >= C2[0] and o <= C2[3]
        out["hammer" + k] = lo_w >= 0.6 * rng and cl >= l + rng / 2
        out["star_ag" + k] = hi_w >= 0.6 * rng and cl <= l + rng / 2
        out["inside" + k] = h <= C2[1] and l >= C2[2]
        out["outside" + k] = body > 0 and h >= C2[1] and l <= C2[2]
        out["doji" + k] = abs(body) <= 0.1 * rng
        out["three" + k] = body > 0 and C2[3] > C2[0] and C3[3] > C3[0]
        out["brk" + k] = cl > C2[1]
        r3 = C3[1] - C3[2]
        out["mstar" + k] = (r3 > 0 and C3[0] - C3[3] >= 0.5 * r3 and abs(C2[3] - C2[0]) <= 0.3 * max(C2[1] - C2[2], 1e-9)
                            and body > 0 and cl > (C3[0] + C3[3]) / 2)
        out["maru" + k] = body > 0 and body >= 0.8 * rng
        out["f_ag" + k] = x[c] < x[b]
        out["f_up" + k] = x[c] - x[b] >= 0.3 * rng
    return out


def race(g, c, s):
    seg = s * (g[c + 1:c + 601] - g[c])
    if len(seg) < 600 or not np.isfinite(seg).all():
        return np.nan
    up, dn = np.flatnonzero(seg >= 7), np.flatnonzero(seg <= -7)
    if not len(up) and not len(dn):
        return np.nan
    return float(len(up) > 0 and (not len(dn) or up[0] < dn[0]))


def main():
    import MetaTrader5 as mt5
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    X = trades().sort_values("utc", kind="stable").reset_index(drop=True)
    assert mt5.initialize(), mt5.last_error()
    his, ctl_his, ctl_any = [], [], []
    try:
        for d, G in X.groupby(X.utc.dt.date):
            cl = [(pd.Timestamp(r.utc), int(r.s)) for r in G.itertuples()]
            for utc, s in cl:
                p = pull(mt5, utc, pre=5000, post=2000)
                if p is None:
                    continue
                sec, g = p
                z = int(np.searchsorted(sec, 0))
                off = int(utc.timestamp()) - z
                f = patterns(g, z, s, off)
                if f is not None:
                    f["race"] = race(g, z, s)
                    his.append(f)
                for k in list(range(-20, -1)) + list(range(2, 21)):
                    c = z + 60 * k
                    tc = utc + pd.Timedelta(seconds=60 * k)
                    if min(abs((tc - u).total_seconds()) for u, _ in cl) < 60:
                        continue
                    fh = patterns(g, c, s, off)
                    if fh is not None:
                        ctl_his.append(fh)
                    for ss in (1, -1):
                        fa = patterns(g, c, ss, off)
                        if fa is not None:
                            fa["race"] = race(g, c, ss)
                            fa["key"] = (str(d), int(tc.timestamp()), ss)
                            ctl_any.append(fa)
    finally:
        mt5.shutdown()
    H = pd.DataFrame(his)
    CH = pd.DataFrame(ctl_his)
    CA = pd.DataFrame(ctl_any).drop_duplicates(subset=["key"])
    cols = [n + f"_{tf // 60}m" for tf in TFS for n in NAMES]
    pr(f"backtest/his_candle_patterns.py - his clicks with candles {len(H)} (race won {H.race.mean() * 100:.0f}%); controls for his side "
       f"{len(CH)}; skipped moments (both sides) {len(CA)}")
    # A
    res = []
    for c in cols:
        k, n, q = int(H[c].sum()), len(H), CH[c].mean()
        p = stats.binomtest(k, n, q).pvalue if 0 < q < 1 else 1.0
        res.append((c, k, n, q, p))
    elig = [i for i, r in enumerate(res) if r[1] >= 3]
    hb = np.ones(len(res))
    hb[elig] = holm(np.array([res[i][4] for i in elig]))
    pr("\nA  ENRICHMENT - share of his clicks with the pattern for HIS side vs the same sittings' moments (his side); sorted by p")
    pr(f"  {'pattern':<12} {'his':>7} {'his %':>6} {'others %':>9} {'ratio':>6} {'p':>7} {'Holm':>6}")
    for i in sorted(range(len(res)), key=lambda i: res[i][4])[:15]:
        c, k, n, q, p = res[i]
        pr(f"  {c:<12} {k:3d}/{n:<3d} {k / n * 100:6.1f} {q * 100:9.1f} {k / n / q if q else np.nan:6.2f} {p:7.3f} "
           f"{hb[i] if i in elig else float('nan'):6.3f}")
    # B + C
    TK = ticks()
    import backtest.his_rule_search as R
    M, _ = pd.read_pickle(R.CACHE)
    key = {str(d)[:10]: d for d in TK}
    days = sorted(d for d in M.day.unique() if d in key)
    half = set(days[: len(days) // 2])
    rows = []
    for day, G in M.groupby("day"):
        if day not in key:
            continue
        g = grid(TK[key[day]][0], TK[key[day]][1])
        for t in G.t.to_numpy():
            t = int(t)
            for ss in (1, -1):
                f = patterns(g, t, ss, 0)
                if f is None:
                    continue
                r = race(g, t, ss)
                if r == r:
                    f["race"] = r
                    f["h1"] = day in half
                    rows.append(f)
    AD = pd.DataFrame(rows)
    pr(f"\nB / C  RACE WIN when the pattern fires (side = the pattern's side). All days: {len(AD)} moment-sides, base "
       f"{AD.race.mean() * 100:.1f}%")
    pr(f"  {'pattern':<12} {'his n':>5} {'his win':>8} {'skipped n':>9} {'skipped':>8} {'all days n':>10} {'1st half':>8} {'2nd half':>8}")
    ok2, ok3 = True, True
    for c in cols:
        hs = H[H[c].astype(bool)].race.dropna()
        sk = CA[CA[c].astype(bool)].race.dropna()
        A = AD[AD[c].astype(bool)]
        a1, a2 = A[A.h1].race.mean(), A[~A.h1].race.mean()
        if len(sk) >= 30:
            ok2 &= 0.45 <= sk.mean() <= 0.55
        if len(A) >= 200:
            ok3 &= 0.47 <= a1 <= 0.53 and 0.47 <= a2 <= 0.53
        pr(f"  {c:<12} {len(hs):5d} {hs.mean() * 100 if len(hs) else float('nan'):7.0f}% {len(sk):9d} {sk.mean() * 100:7.1f}% "
           f"{len(A):10d} {a1 * 100:7.1f}% {a2 * 100:7.1f}%")
    pr("\n  PREDICTIONS")
    pr(f"   P1 no pattern enriched at Holm < 0.05 -> {'RIGHT' if (hb[elig] >= 0.05).all() else 'WRONG'}")
    pr(f"   P2 skipped pattern moments win 45-55% (n >= 30) -> {'RIGHT' if ok2 else 'WRONG'}")
    pr(f"   P3 every pattern as a rule 47-53% on both halves -> {'RIGHT' if ok3 else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
