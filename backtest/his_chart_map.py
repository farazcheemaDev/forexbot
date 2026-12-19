"""s177 - THE CHART MAP: the simple chart-reader's view in 48 boxes, his clicks vs every moment on all days (2026-12-12)

THE USER (2026-12-12): "I still believe it is something simple involving only the charts, especially the 4-hour and 1-minute, their patterns,
support and resistance and the momentum of the day." -> "build and run the chart map".
FIVE PLAIN READINGS (Exness USTECm 1-minute bars, closed candles only, at the moment):
  4H TREND   last closed 4-hour candle's close above / below the 4-hour EMA20                                            up / down
  4H PLACE   price (last 1-min close) inside the 4-hour range of the last 6 closed 4-hour candles (a day): bottom quarter
             = near support, top quarter = near resistance (beyond the range counts as the nearer edge)          sup / mid / res
  DAY        price vs the futures day's open (18:00 New York the evening before)                                         up / down
  1M MOMENTUM the last three closed 1-minute candles' net move                                                            up / down
  1M CANDLE  the last closed 1-minute candle WITH that 3-candle move (push) or against it (pullback)              push / pull
  = 2 x 3 x 2 x 2 x 2 = 48 boxes, all in absolute terms (up = price up).
HIS CLICKS  trades() (61, corrected clocks): box, side, +-7 race on the tick mid (MT5).
ALL DAYS  every 37-s moment of the Exness tick days (10:00-19:18 New York): BUY race (+7 before -7 within 600 s), first / second half.
A BOX LIGHTS UP if the market's BUY race win is >= 55% or <= 45% on BOTH halves with >= 300 moments in each.
REGISTERED (2026-12-12, before the run)
  C1 no box lights up                                                                                               (85%)
  C2 his clicks spread over >= 15 boxes                                                                             (60%)
  C3 in every box holding >= 3 of his clicks he wins >= 80% while the market's win for HIS side there is 45-55%    (70%)
RESULT (2026-12-12, logs/his_chart_map.txt / .png) - NO BOX LIGHTS UP (C1 right). 59 clicks (91% won), 161,481 moments on 221 days.
  His clicks sit in 27 of the 48 boxes (C2 right): all 4h trends, all places, both day directions, push and pullback. In the 14 boxes
  holding >= 3 of his clicks the market's win for his side is 50-51% in every one; he won 100% in 12 and 67% in 2 (C3 wrong only on
  those two 2-of-3 boxes). The big boxes (thousands of moments) are all 45-53%. A few darker boxes are rare contradictory states with
  100-280 moments from 9-27 days each (e.g. 4h up + near the 4h support + day up + 1m up push: 62% buy wins, 9 days; 4h down + near
  support + day up + 1m up pullback: 41%, 27 days) - under the 300-a-half bar, the size chance gives across 48 boxes, and he has no
  clicks in any of them (scratch check of the day counts).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

import backtest.mt5_1m as M1
from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid
from backtest.his_chart_compare import pull
from backtest.his_candle_patterns import race

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_chart_map.txt"
PNG = ROOT / "logs" / "his_chart_map.png"


class Chart:
    def __init__(self):
        b = M1.load("USTECm")[["t", "o", "h", "l", "c"]].copy()
        b["t"] = b.t // 1000
        self.t, self.o, self.c = b.t.to_numpy(), b.o.to_numpy(), b.c.to_numpy()
        k = b.t // 14400 * 14400
        f = b.groupby(k).agg(h=("h", "max"), l=("l", "min"), c=("c", "last")).reset_index()
        self.ft = f.t.to_numpy() if "t" in f else f.iloc[:, 0].to_numpy()
        self.fh, self.fl, self.fc = f.h.to_numpy(), f.l.to_numpy(), f.c.to_numpy()
        self.fe = pd.Series(self.fc).ewm(span=20, adjust=False).mean().to_numpy()

    def box(self, ts):
        i = np.searchsorted(self.t, ts - 60, "right") - 1          # last closed 1-min candle
        if i < 4 or ts - self.t[i] > 300:
            return None
        px = self.c[i]
        j = np.searchsorted(self.ft, ts - 14400, "right") - 1      # last closed 4-hour candle
        if j < 25:
            return None
        trend = "up" if self.fc[j] > self.fe[j] else "dn"
        hi, lo = self.fh[j - 5:j + 1].max(), self.fl[j - 5:j + 1].min()
        p = (px - lo) / (hi - lo) if hi > lo else 0.5
        place = "sup" if p < 0.25 else ("res" if p > 0.75 else "mid")
        ny = pd.Timestamp(ts, unit="s", tz="UTC").tz_convert("America/New_York")
        d0 = ny.normalize() + pd.Timedelta(hours=18)
        if ny < d0:
            d0 -= pd.Timedelta(days=1)
        k = np.searchsorted(self.t, int(d0.timestamp()), "left")
        if k >= len(self.t) or self.t[k] - int(d0.timestamp()) > 3 * 86400:
            return None
        day = "up" if px > self.o[k] else "dn"
        mom = "up" if self.c[i] - self.c[i - 3] > 0 else "dn"
        cdir = np.sign(self.c[i] - self.o[i])
        cand = "push" if cdir == (1 if mom == "up" else -1) else "pull"
        return (trend, place, day, mom, cand)


BOXES = [(a, b, c, d, e) for a in ("up", "dn") for b in ("sup", "mid", "res") for c in ("up", "dn") for d in ("up", "dn")
         for e in ("push", "pull")]


def main():
    import MetaTrader5 as mt5
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    C = Chart()
    X = trades().sort_values("utc", kind="stable").reset_index(drop=True)
    assert mt5.initialize(), mt5.last_error()
    his = []
    try:
        for r in X.itertuples():
            utc = pd.Timestamp(r.utc)
            p = pull(mt5, utc, pre=60, post=900)
            if p is None:
                continue
            sec, g = p
            bx = C.box(int(utc.timestamp()))
            if bx is None:
                continue
            his.append(dict(box=bx, s=int(r.s), win=race(g, int(np.searchsorted(sec, 0)), int(r.s))))
    finally:
        mt5.shutdown()
    H = pd.DataFrame(his)
    TK = ticks()
    import backtest.his_rule_search as R
    Mm, _ = pd.read_pickle(R.CACHE)
    key = {str(d)[:10]: d for d in TK}
    days = sorted(d for d in Mm.day.unique() if d in key)
    half = set(days[: len(days) // 2])
    rows = []
    for day, G in Mm.groupby("day"):
        if day not in key:
            continue
        g = grid(TK[key[day]][0], TK[key[day]][1])
        o = int(pd.Timestamp(day + " 09:30", tz="America/New_York").tz_convert("UTC").timestamp())
        for t in G.t.to_numpy():
            t = int(t)
            w = race(g, t, 1)
            if w != w:
                continue
            bx = C.box(o + t)
            if bx is not None:
                rows.append((bx, w, day in half))
    A = pd.DataFrame(rows, columns=["box", "buy", "h1"])
    pr(f"backtest/his_chart_map.py - his clicks placed in a box: {len(H)} (won {H.win.mean() * 100:.0f}%); all-days moments: {len(A)} on "
       f"{len(days)} days (buy race base {A.buy.mean() * 100:.1f}%)")
    pr("\nTHE 48 BOXES  (4h trend | 4h place | day | 1m momentum | last 1m candle)")
    pr(f"  {'box':<28} {'his buys':>8} {'his sells':>9} {'his won':>8} {'market n':>9} {'buy wins 1st':>12} {'2nd':>6}  note")
    lit, grid_rows, his_boxes, c3 = [], [], 0, True
    for bx in BOXES:
        hb = H[H.box == bx]
        Ab = A[A.box == bx]
        a1, a2 = Ab[Ab.h1].buy, Ab[~Ab.h1].buy
        m1, m2 = a1.mean(), a2.mean()
        light = len(a1) >= 300 and len(a2) >= 300 and ((m1 >= 0.55 and m2 >= 0.55) or (m1 <= 0.45 and m2 <= 0.45))
        note = "LIT" if light else ""
        if light:
            lit.append(bx)
        nb, ns = int((hb.s > 0).sum()), int((hb.s < 0).sum())
        if len(hb):
            his_boxes += 1
        if len(hb) >= 3:
            mbuy = Ab.buy.mean()
            mh = np.mean([mbuy if s > 0 else 1 - mbuy for s in hb.s])
            note += f" market for his side {mh * 100:.0f}%"
            c3 &= hb.win.mean() >= 0.8 and 0.45 <= mh <= 0.55
        grid_rows.append((bx, nb, ns, (m1 + m2) / 2))
        pr(f"  {' | '.join(bx):<28} {nb:8d} {ns:9d} {hb.win.mean() * 100 if len(hb) else float('nan'):7.0f}% {len(Ab):9d} "
           f"{m1 * 100:11.1f}% {m2 * 100:5.1f}%  {note}")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rlab = [(a, b) for a in ("up", "dn") for b in ("res", "mid", "sup")]
    clab = [(c, d, e) for c in ("up", "dn") for d in ("up", "dn") for e in ("push", "pull")]
    Z = np.full((6, 8), np.nan)
    T = [["" for _ in range(8)] for _ in range(6)]
    for bx, nb, ns, m in grid_rows:
        i, j = rlab.index((bx[0], bx[1])), clab.index((bx[2], bx[3], bx[4]))
        Z[i, j] = m * 100
        T[i][j] = f"{m * 100:.0f}%\n{nb}B {ns}S" if nb + ns else f"{m * 100:.0f}%"
    fig, ax = plt.subplots(figsize=(13, 6.5))
    im = ax.imshow(Z, cmap="RdBu", vmin=40, vmax=60)
    for i in range(6):
        for j in range(8):
            ax.text(j, i, T[i][j], ha="center", va="center", fontsize=8, fontweight="bold" if "B" in T[i][j] else "normal")
    ax.set_yticks(range(6), [f"4h {'UP' if a == 'up' else 'DOWN'} | near {dict(res='resistance', mid='middle', sup='support')[b]}"
                            for a, b in rlab], fontsize=8)
    ax.set_xticks(range(8), [f"day {'UP' if c == 'up' else 'DN'}\n1m {'UP' if d == 'up' else 'DN'}\n{e}" for c, d, e in clab], fontsize=8)
    fig.colorbar(im, ax=ax, label="market: % of moments where a BUY won the +-7 race (all 221 days)")
    ax.set_title("The chart map: every box is a simple chart-reader's view. Colour = how often buying won there on all days; "
                 "bold = his clicks (B buys, S sells)", fontsize=9)
    fig.tight_layout()
    fig.savefig(PNG, dpi=120)
    pr("\n  PREDICTIONS")
    pr(f"   C1 no box lights up -> {'RIGHT' if not lit else 'WRONG (' + ', '.join(' | '.join(b) for b in lit) + ')'}")
    pr(f"   C2 his clicks spread over >= 15 boxes -> {'RIGHT' if his_boxes >= 15 else 'WRONG'} ({his_boxes} boxes)")
    pr(f"   C3 boxes with >= 3 clicks: he >= 80%, market for his side 45-55% -> {'RIGHT' if c3 else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
