"""s175 - VOLUME at his clicks vs the moments he skipped, real CME NQ volume on 1 / 5 / 15-minute candles (2026-12-12)

THE USER (2026-12-12): "compare volume at his clicks vs skipped too". Volume was tested in pieces before (s86 day / 15-min buy-sell volume:
ordinary; s168 CME activity over the last 10 s: ordinary; s147-149 tick pace). This is the full taken-vs-skipped check with REAL futures
volume (Databento NQ 1-minute bars, front contract = the day's most traded; to 2026-10-29, so clicks and days after that are left out).
FEATURES on the LAST CLOSED candle of each timeframe (tf = 1, 5, 15 min):
  rvol    log(volume of the last candle / mean volume of the 20 before)
  vtrend  log(mean volume of the last 3 candles / mean of the 20 before)
  svol    volume on candles that closed the side's way minus the other way, last 3 candles, / their total (lined up to the side)
  fvol    (5 / 15 min only) volume so far in the forming candle / the 20-candle average per minute x minutes elapsed (log)
CLICKS / CONTROLS / RACE  as s173 / s174 (same sittings 2-20 min away, same second of the minute; +-7 race on the Exness tick mid).
TESTS
  A  each click's rank among its own sitting's controls (his side); Wilcoxon vs 0.5, Holm over 11.
  B / C  thirds (from all days). For rvol / vtrend / fvol the side is the direction of the last closed 1-minute candle (his style: with
    the fresh push), so a cell reads 'a 1-minute push on high / low volume'; for svol the side is the side volume favours. Skipped =
    the same sittings' moments; all days = every 37-s moment of the Exness tick days to 2026-10-29 (his sittings out), both halves.
REGISTERED (2026-12-12, before the run)
  V1 no volume feature separates his clicks from the same sittings' moments at Holm p < 0.05                       (75%)
  V2 every skipped third (n >= 30) wins 45-55%                                                                       (80%)
  V3 every all-days third wins 47-53% on both halves                                                                 (85%)
RESULT (2026-12-12, logs/his_volume_taken.txt) - NO VOLUME SIGNAL. V1, V3 right; V2 wrong on one pair of cells.
  A: 11 volume readings on 54 clicks (to 2026-10-29) vs 1,961 same-sitting moments: smallest Holm 0.16. Leans: volume building in the
  forming 5 / 15-min candle (rank 0.60 / 0.61) and over the last three 1-min candles (0.60) - he clicks as trading picks up; the last
  5-min candle's volume a little lower (0.43). B: his clicks win 86-100% in every third; skipped 44.5-55.5%. The one cell outside
  45-55%: in his sittings, moments where the last three 15-min candles' volume favoured the OTHER side won 55.5% (1,361; the mirror
  44.5%) - on all days the same cell is 50.5 / 51.0%, so a feature of his sittings, not a rule. C: 208 days to 2026-10-29 (293,018
  moment-sides): every third 48.8-51.0% on both halves, including a 1-min push on high / low volume.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.nq_noise import load_nq
from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid
from backtest.his_chart_compare import pull
from backtest.his_momentum_taken import holm
from backtest.his_candle_patterns import race

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_volume_taken.txt"
TFS = (1, 5, 15)
END = pd.Timestamp("2026-10-29 23:00", tz="UTC")


class Vol:
    def __init__(self):
        d = load_nq()
        d = d[d.ts_event >= "2025-12-01"].copy()
        d["date"] = d.ts_event.dt.date
        top = d.groupby(["date", "instrument_id"]).volume.sum().reset_index().sort_values("volume").groupby("date").tail(1)
        d = d.merge(top[["date", "instrument_id"]], on=["date", "instrument_id"])
        d["t"] = d.ts_event.astype("int64") // 10**9
        self.m = d[["t", "open", "close", "volume"]].sort_values("t", kind="stable").reset_index(drop=True)
        self.T = {}
        for tf in TFS:
            k = self.m.t // (tf * 60) * tf * 60
            b = self.m.groupby(k).agg(o=("open", "first"), c=("close", "last"), v=("volume", "sum")).reset_index()
            b.columns = ["k", "o", "c", "v"]
            self.T[tf] = b
        self.mt = self.m.t.to_numpy()
        self.mv = self.m.volume.to_numpy().astype(float)

    def at(self, ts, s):
        f = {}
        for tf, B in self.T.items():
            k = B.k.to_numpy()
            i = np.searchsorted(k, ts - tf * 60, "right") - 1
            if i < 24:
                return None
            v, o, c = B.v.to_numpy()[i - 22:i + 1].astype(float), B.o.to_numpy()[i - 2:i + 1], B.c.to_numpy()[i - 2:i + 1]
            if ts - k[i] > tf * 60 * 3:      # stale (gap)
                return None
            base = v[:20].mean()
            if base <= 0:
                return None
            f[f"rvol_{tf}m"] = np.log(v[-1] / base + 1e-9)
            f[f"vtrend_{tf}m"] = np.log(v[-3:].mean() / base + 1e-9)
            sg = s * np.sign(c - o)
            f[f"svol_{tf}m"] = (v[-3:] * sg).sum() / v[-3:].sum() if v[-3:].sum() > 0 else 0.0
            if tf > 1:
                b0 = ts // (tf * 60) * tf * 60
                j0, j1 = np.searchsorted(self.mt, b0, "left"), np.searchsorted(self.mt, ts - 60, "right")
                el = (ts - b0) // 60
                f[f"fvol_{tf}m"] = np.log((self.mv[j0:j1].sum() + 1) / (base / tf * el + 1)) if el >= 1 else np.nan
            if tf == 1:
                f["push"] = float(s * np.sign(c[-1] - o[-1]))
        return f


def main():
    import MetaTrader5 as mt5
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    V = Vol()
    X = trades().sort_values("utc", kind="stable").reset_index(drop=True)
    X = X[X.utc < END.tz_localize(None)]
    assert mt5.initialize(), mt5.last_error()
    his, ctl_his, ctl_any = [], [], []
    try:
        for d, G in X.groupby(X.utc.dt.date):
            cl = [(pd.Timestamp(r.utc), int(r.s)) for r in G.itertuples()]
            for ci, (utc, s) in enumerate(cl):
                p = pull(mt5, utc, pre=1400, post=2000)
                if p is None:
                    continue
                sec, g = p
                z = int(np.searchsorted(sec, 0))
                t0 = int(utc.timestamp())
                f = V.at(t0, s)
                if f is None:
                    continue
                f.update(race=race(g, z, s), click=f"{d}_{ci}")
                his.append(f)
                for k in list(range(-20, -1)) + list(range(2, 21)):
                    tc = utc + pd.Timedelta(seconds=60 * k)
                    if min(abs((tc - u).total_seconds()) for u, _ in cl) < 60:
                        continue
                    fh = V.at(t0 + 60 * k, s)
                    if fh is not None:
                        fh["click"] = f"{d}_{ci}"
                        ctl_his.append(fh)
                    for ss in (1, -1):
                        fa = V.at(t0 + 60 * k, ss)
                        if fa is not None:
                            fa.update(race=race(g, z + 60 * k, ss), key=(t0 + 60 * k, ss))
                            ctl_any.append(fa)
    finally:
        mt5.shutdown()
    H, CH = pd.DataFrame(his), pd.DataFrame(ctl_his)
    CA = pd.DataFrame(ctl_any).drop_duplicates(subset=["key"])
    cols = [c for c in H.columns if c.split("_")[0] in ("rvol", "vtrend", "svol", "fvol")]
    pr(f"backtest/his_volume_taken.py - his clicks with CME volume {len(H)} (to 2026-10-29; race won {H.race.mean() * 100:.0f}%), "
       f"controls for his side {len(CH)}, skipped moments (both sides) {len(CA)}")
    res = []
    for c in cols:
        rk = []
        for r in H.itertuples():
            v = getattr(r, c)
            cc = CH[CH.click == r.click][c].dropna().to_numpy()
            if np.isfinite(v) and len(cc) >= 5:
                rk.append(((cc < v).sum() + 0.5 * (cc == v).sum()) / len(cc))
        rk = np.array(rk)
        p = stats.wilcoxon(rk - 0.5).pvalue if len(rk) >= 10 else 1.0
        res.append((c, rk.mean(), len(rk), p, np.nanmedian(H[c]), np.nanmedian(CH[c])))
    hb = holm(np.array([r[3] for r in res]))
    pr("\nA  RANK of his click among the same sitting's moments (> 0.5 = higher at his click; svol lined up to his side); sorted by p")
    for (c, m, n, p, mh, mc), h in sorted(zip(res, hb), key=lambda x: x[0][3]):
        pr(f"  {c:<10} rank {m:.2f} (n {n})  p {p:.3f}  Holm {h:.3f}   median his {mh:+.2f}  others {mc:+.2f}")
    TK = ticks()
    import backtest.his_rule_search as R
    Mm, _ = pd.read_pickle(R.CACHE)
    key = {str(d)[:10]: d for d in TK}
    days = sorted(d for d in Mm.day.unique() if d in key and d <= "2026-10-29")
    half = set(days[: len(days) // 2])
    rows = []
    for day, G in Mm.groupby("day"):
        if day not in days:
            continue
        g = grid(TK[key[day]][0], TK[key[day]][1])
        o = int(pd.Timestamp(day + " 09:30", tz="America/New_York").tz_convert("UTC").timestamp())
        for t in G.t.to_numpy():
            t = int(t)
            for ss in (1, -1):
                f = V.at(o + t, ss)
                if f is None:
                    continue
                r_ = race(g, t, ss)
                if r_ == r_:
                    f.update(race=r_, h1=day in half, side=ss)
                    rows.append(f)
    AD = pd.DataFrame(rows)
    pr(f"\nB / C  RACE WIN by third (thirds from all days, {len(AD)} moment-sides on {len(days)} days). rvol / vtrend / fvol: side = the "
       f"last 1-min candle's direction (a push on high / low volume); svol: side = the side volume favours")
    pr(f"  {'feature':<10} {'third':<6} {'his n':>5} {'his':>5} {'skipped n':>9} {'skipped':>8} {'all 1st':>8} {'all 2nd':>8}")
    ok2 = ok3 = True
    for c in cols:
        lo, hi = AD[c].quantile([1 / 3, 2 / 3])
        aligned = c.startswith("svol")
        for lab, sel in (("top", lambda Z: Z[c] >= hi), ("bottom", lambda Z: Z[c] <= lo)):
            if aligned:
                f_ = lambda Z: Z[sel(Z)]
            else:
                f_ = lambda Z: Z[sel(Z) & (Z.push == 1)]   # push = s x sign(last 1-min candle): with the push
            hs, sk, A = f_(H).race.dropna(), f_(CA).race.dropna(), f_(AD)
            a1, a2 = A[A.h1].race.mean(), A[~A.h1].race.mean()
            if len(sk) >= 30:
                ok2 &= 0.45 <= sk.mean() <= 0.55
            ok3 &= 0.47 <= a1 <= 0.53 and 0.47 <= a2 <= 0.53
            pr(f"  {c:<10} {lab:<6} {len(hs):5d} {hs.mean() * 100 if len(hs) else float('nan'):4.0f}% {len(sk):9d} "
               f"{sk.mean() * 100:7.1f}% {a1 * 100:7.1f}% {a2 * 100:7.1f}%")
    pr("\n  PREDICTIONS")
    pr(f"   V1 no volume feature at Holm < 0.05 -> {'RIGHT' if (hb >= 0.05).all() else 'WRONG'}")
    pr(f"   V2 skipped thirds 45-55% -> {'RIGHT' if ok2 else 'WRONG'}")
    pr(f"   V3 all-days thirds 47-53% both halves -> {'RIGHT' if ok3 else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
