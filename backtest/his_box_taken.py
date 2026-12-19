"""s178 - INSIDE THE SAME CHART-MAP BOX: his clicks vs the moments in the same box he did not take (2026-12-12)

THE USER (2026-12-12, after s177's 48-box map): "compare his trades inside the same box taken vs skipped".
BOX  as s177 (4h trend, place in the 4h range, day, 1m momentum, last 1m candle). For each click the controls share its box, judged
  for HIS side: (a) SITTING = the same sitting's moments 2-20 min away, same second of the minute, >= 60 s from any click; (b) ALL DAYS =
  every 37-s moment of the Exness tick days (his days out).
FINER FEATURES (lined up to his side; 1-min bars + the tick mid):
  trend4h  (4h close - EMA20) / 4h day-range      place  place in the 4h range - 0.5     room  distance to the 4h edge ahead (points)
  day      move since the futures day open / range mom3  last 3 closed 1-min candles     body  last 1-min candle's body
  rng1     last 1-min candle's range (points)     m15 / m60  15 / 60-min move             last40 / last3  the tick mid's last 40 / 3 s
  sec      second of the minute                    tod  New York minute of the day
TESTS  each click's rank among its box-mates (both control sets), mean rank, Wilcoxon, Holm over 13 per set; the box-mates' race win for
  his side vs his.
REGISTERED (2026-12-12, before the run)
  W1 no finer feature separates his clicks from their box-mates at Holm p < 0.05 in either control set                (75%)
  W2 his box-mates win 45-55% of the races for his side in both control sets                                          (85%)
RESULT (2026-12-12, logs/his_box_taken.txt) - W2 right; W1 'wrong' only on time of day, which is a sampling-window artifact.
  Race for his side: his clicks 91% (59); the same box in the same sitting 50.0% (544); the same box on other days 49.9% (296,493).
  Same box, same sitting: 12 finer features, smallest Holm 1.00 (his last 3 s / 40 s a little against him, rank 0.43 = the dip entry).
  Same box, other days: only time of day separates (rank 0.32, Holm < 0.001) - the controls are 10:00-19:18 New York moments while
  his clicks lean to the morning and include pre-market (his known hours, s41 / s67), a WHEN habit; every chart feature 0.45-0.55,
  Holm 1.00. Inside the same box, taken and skipped moments look the same on every finer chart detail.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import backtest.mt5_1m as M1
from backtest.his_chart_map import Chart
from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid
from backtest.his_chart_compare import pull
from backtest.his_candle_patterns import race
from backtest.his_momentum_taken import holm

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_box_taken.txt"
FE = ["trend4h", "place", "room", "day", "mom3", "body", "rng1", "m15", "m60", "last40", "last3", "sec", "tod"]


class Chart2(Chart):
    def __init__(self):
        super().__init__()
        b = M1.load("USTECm")
        self.h, self.l = b.h.to_numpy(), b.l.to_numpy()

    def feats(self, ts, g, c):
        """box + raw (unaligned, up = price up) features; g, c = tick mid grid and index of the moment."""
        bx = self.box(ts)
        if bx is None or c < 60 or not np.isfinite(g[[c, c - 3, c - 40]]).all():
            return None
        i = np.searchsorted(self.t, ts - 60, "right") - 1
        j = np.searchsorted(self.ft, ts - 14400, "right") - 1
        if i < 61:
            return None
        hi, lo = self.fh[j - 5:j + 1].max(), self.fl[j - 5:j + 1].min()
        rg = max(hi - lo, 1e-9)
        px = self.c[i]
        ny = pd.Timestamp(ts, unit="s", tz="UTC").tz_convert("America/New_York")
        d0 = ny.normalize() + pd.Timedelta(hours=18)
        if ny < d0:
            d0 -= pd.Timedelta(days=1)
        k = np.searchsorted(self.t, int(d0.timestamp()), "left")
        return dict(box=bx, trend4h=(self.fc[j] - self.fe[j]) / rg, place=(px - lo) / rg - 0.5, hi=hi, lo=lo, px=px,
                    day=(px - self.o[k]) / rg, mom3=self.c[i] - self.c[i - 3], body=self.c[i] - self.o[i], rng1=self.h[i] - self.l[i],
                    m15=self.c[i] - self.c[i - 15], m60=self.c[i] - self.c[i - 60], last40=g[c] - g[c - 40], last3=g[c] - g[c - 3],
                    sec=ts % 60, tod=ny.hour * 60 + ny.minute)


def align(f, s):
    a = {k: s * f[k] for k in ("trend4h", "place", "day", "mom3", "body", "m15", "m60", "last40", "last3")}
    a["room"] = (f["hi"] - f["px"]) if s > 0 else (f["px"] - f["lo"])
    a.update(rng1=f["rng1"], sec=f["sec"], tod=f["tod"])
    return a


def aligned_df(D, s):
    o = pd.DataFrame({k: s * D[k] for k in ("trend4h", "place", "day", "mom3", "body", "m15", "m60", "last40", "last3")})
    o["room"] = (D.hi - D.px) if s > 0 else (D.px - D.lo)
    o["rng1"], o["sec"], o["tod"] = D.rng1, D.sec, D.tod
    return o


def ranks(H, CD, col):
    """CD = DataFrame of controls; col = 'click' (same sitting) or 'box' (other days)."""
    groups = {k: v for k, v in CD.groupby(CD[col].astype(str))}
    rk = {fe: [] for fe in FE}
    for r in H:
        g = groups.get(str(r[col]))
        if g is None or len(g) < 5:
            continue
        a = aligned_df(g, r["s"])
        v = align(r, r["s"])
        for fe in FE:
            cc = a[fe].to_numpy()
            rk[fe].append(((cc < v[fe]).sum() + 0.5 * (cc == v[fe]).sum()) / len(cc))
    out = []
    for fe in FE:
        x = np.array(rk[fe])
        p = stats.wilcoxon(x - 0.5).pvalue if len(x) >= 10 else 1.0
        out.append((fe, x.mean() if len(x) else np.nan, len(x), p))
    return out


def main():
    import MetaTrader5 as mt5
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    C = Chart2()
    X = trades().sort_values("utc", kind="stable").reset_index(drop=True)
    assert mt5.initialize(), mt5.last_error()
    H, S = [], []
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
                f = C.feats(t0, g, z)
                if f is None:
                    continue
                f.update(s=s, win=race(g, z, s), click=f"{d}_{ci}", dday=str(d))
                H.append(f)
                for k in list(range(-20, -1)) + list(range(2, 21)):
                    tc = utc + pd.Timedelta(seconds=60 * k)
                    if min(abs((tc - u).total_seconds()) for u, _ in cl) < 60:
                        continue
                    fc = C.feats(t0 + 60 * k, g, z + 60 * k)
                    if fc is not None and fc["box"] == f["box"]:
                        fc.update(click=f"{d}_{ci}", win_his=race(g, z + 60 * k, s))
                        S.append(fc)
    finally:
        mt5.shutdown()
    his_days = {h["dday"] for h in H}
    TK = ticks()
    import backtest.his_rule_search as R
    Mm, _ = pd.read_pickle(R.CACHE)
    key = {str(d)[:10]: d for d in TK}
    need = {h["box"] for h in H}
    A = []
    for day, G in Mm.groupby("day"):
        if day not in key or day in his_days:
            continue
        g = grid(TK[key[day]][0], TK[key[day]][1])
        o = int(pd.Timestamp(day + " 09:30", tz="America/New_York").tz_convert("UTC").timestamp())
        for t in G.t.to_numpy():
            t = int(t)
            f = C.feats(o + t, g, t)
            if f is None or f["box"] not in need:
                continue
            f["wb"], f["ws"] = race(g, t, 1), race(g, t, -1)
            A.append(f)
    pr(f"backtest/his_box_taken.py - his clicks with a box {len(H)} (won {np.nanmean([h['win'] for h in H]) * 100:.0f}%); same-box "
       f"sitting moments {len(S)}; same-box moments on other days {len(A)}")
    sw = np.array([c["win_his"] for c in S], float)
    AD = pd.DataFrame(A)
    AD["bk"] = AD.box.astype(str)
    aw = []
    for h in H:
        g = AD[AD.bk == str(h["box"])]
        w = (g.wb if h["s"] > 0 else g.ws).dropna().to_numpy()
        aw.extend(w.tolist())
    pr(f"\nRACE for his side: his clicks {np.nanmean([h['win'] for h in H]) * 100:.0f}% | same box, same sitting "
       f"{np.nanmean(sw) * 100:.1f}% of {np.isfinite(sw).sum()} | same box, other days {np.mean(aw) * 100:.1f}% of {len(aw)}")
    ok1 = True
    for nm, CC, col in (("SAME BOX, SAME SITTING", pd.DataFrame(S), "click"), ("SAME BOX, OTHER DAYS", pd.DataFrame(A), "box")):
        res = ranks(H, CC, col)
        hb = holm(np.array([x[3] for x in res]))
        ok1 &= bool((hb >= 0.05).all())
        pr(f"\n{nm} - rank of his click among its box-mates (> 0.5 = larger at his click, his way)")
        for (fe, m, n, p), h in sorted(zip(res, hb), key=lambda x: x[0][3]):
            pr(f"  {fe:<8} rank {m:.2f} (n {n:2d})  p {p:.3f}  Holm {h:.3f}")
    pr("\n  PREDICTIONS")
    pr(f"   W1 no finer feature at Holm < 0.05 -> {'RIGHT' if ok1 else 'WRONG'}")
    pr(f"   W2 box-mates win 45-55% for his side (both sets) -> "
       f"{'RIGHT' if 0.45 <= np.nanmean(sw) <= 0.55 and 0.45 <= np.mean(aw) <= 0.55 else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
