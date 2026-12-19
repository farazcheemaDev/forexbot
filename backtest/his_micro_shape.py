"""HIS TRADES SECOND BY SECOND: the push-then-pullback shape s113 showed, drawn and tested (2026-11-27)

THE USER (2026-11-27): "I want his sides ... study the charts of his trades, find a pattern". s113 (his_subsecond.py) showed, on average, a
small move his way 3-15 s before his click (+0.7 points at T-3 on CME), a pullback to about zero at T-0.5, then the slow drift his way. The
picture book (s104) was drawn at 1 minute; nobody has looked at his trades second by second. This file:
  1. draws all his tick-day NASDAQ entries on a 1-second Exness mid, 60 s before to 60 s after (logs/his_micro_shape/page_NN.png),
     price signed his way (up = his way), so the shapes can be compared by eye;
  2. measures the shape at every click against same-sitting control moments:  push = his-way move from T-15 to T-3,
     pull = his-way move from T-3 to T (negative = a pullback);
  3. tests it as a SIDE rule at every 1-minute close + 14 s in 10:00-15:45 New York on the tick days (seen and fresh): if the 12-s push
     before T-3 is at least X points and the last 3 s pulled back by at least 0.25, trade the push's direction; the +-7 race (10 min).

REGISTERED BEFORE THE FIRST RUN (2026-11-27)
  U1  At his clicks the push his way (T-15 -> T-3) is positive on average but the share of clicks with push >= +0.5 is under 60%. (60%)
  U2  The rule wins 46-55% of +-7 races at every threshold on both day sets. (85%)
  U3  Where the rule fires at his clicks it agrees with his side under 70% of the time. (70%)

RESULT (2026-11-27, logs/his_micro_shape.txt, logs/his_micro_shape/page_01..06.png) - SECOND BY SECOND, NO SHAPE CARRIES HIS SIDE.
  U1-U3 right. Push his way T-15 -> T-3: mean +1.01 but median -0.10, 41% of clicks >= +0.5 and 41% <= -0.5 (control 46%); the last 3 s
  pull back against him in 57% of clicks (control 44% - his known micro-pullback lean); the push-then-pullback shape at 22% of his clicks
  vs 21% of same-sitting moments. As a rule: 49.3-49.5% of +-7 races on 181 seen days, 51.2-51.7% on 44 fresh days. Read by eye (the six
  pages): the minute before his clicks holds every shape - continuation after a 20-40-point run his way (#20, #22, #23, #26, #40), fades
  of a 20-40-point run against him (#19, #24, #27, #29, #36, #37), flat tape (#4, #38, #39) - and the same shape gets opposite sides.

    python -m backtest.his_micro_shape
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.his_level_memory import TICKS  # noqa: E402
from backtest.his_race_curve import race2  # noqa: E402

FRESH = ROOT / "strategy_analysis" / "data" / "fresh" / "ustec_tick_days_fresh.pkl"
OUT = ROOT / "logs" / "his_micro_shape"
LOG = ROOT / "logs" / "his_micro_shape.txt"
TH = [0.5, 1.0, 2.0, 3.0]
RNG = np.random.default_rng(1128)


def asof(ts, mid, t):
    i = np.searchsorted(ts, t, "right") - 1
    return mid[i] if i >= 0 else np.nan


def shape(ts, mid, t, s):
    a, b, c = asof(ts, mid, t - 15), asof(ts, mid, t - 3), asof(ts, mid, t)
    return s * (b - a), s * (c - b)


def draw(x, cache):
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [r for r in x.itertuples() if cache.get(pd.Timestamp(r.d)) is not None]
    per = 8
    for p0 in range(0, len(rows), per):
        fig, axes = plt.subplots(4, 2, figsize=(14, 13))
        for ax, r in zip(axes.ravel(), rows[p0:p0 + per]):
            ts, mid = cache[pd.Timestamp(r.d)][0], cache[pd.Timestamp(r.d)][1]
            grid = np.arange(r.t - 60, r.t + 61, 1.0)
            y = np.array([r.s * (asof(ts, mid, g) - asof(ts, mid, r.t)) for g in grid])
            ax.plot(grid - r.t, y, color="#1f5fa8", lw=1.2)
            ax.axvline(0, color="#c0392b", lw=1)
            ax.axhline(0, color="grey", lw=0.6)
            ax.axhline(7, color="#27ae60", lw=0.6, ls="--")
            ax.axhline(-7, color="#c0392b", lw=0.6, ls="--")
            ax.set_title(f"#{r.Index + 1}  {pd.Timestamp(r.utc):%Y-%m-%d %H:%M:%S} UTC  {'BUY' if r.s > 0 else 'SELL'}", fontsize=9)
            ax.set_xlim(-60, 60)
            ax.tick_params(labelsize=7)
        for ax in axes.ravel()[len(rows[p0:p0 + per]):]:
            ax.axis("off")
        fig.suptitle("his entries, 1-second Exness mid, points HIS WAY (up = his way), click at 0; dashed = +-7", fontsize=11)
        fig.tight_layout()
        fig.savefig(OUT / f"page_{p0 // per + 1:02d}.png", dpi=80)
        plt.close(fig)


def main():
    import backtest.his_tape as TP
    x = TP.entries()
    cache = {pd.Timestamp(k).normalize(): v for k, v in pickle.loads(TICKS.read_bytes()).items() if v is not None}
    draw(x, cache)
    L = [f"backtest/his_micro_shape.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; pages in logs/his_micro_shape/", ""]
    his, ctl = [], []
    clicks = x.groupby("d").t.apply(list).to_dict()
    for r in x.itertuples():
        dd = cache.get(pd.Timestamp(r.d))
        if dd is None:
            continue
        ts, mid = dd[0], dd[1]
        his.append(shape(ts, mid, float(r.t), r.s) + (r.s, r.d, float(r.t)))
        oth = np.array(clicks[r.d], float)
        cand = [c for c in np.arange(r.t - 1200, r.t + 1201, 1.0) if np.min(np.abs(oth - c)) >= 60 and 20 < c < ts[-1] - 20]
        for c in RNG.choice(cand, size=min(40, len(cand)), replace=False):
            s = int(RNG.choice([-1, 1]))
            ctl.append(shape(ts, mid, float(c), s))
    H = np.array([h[:2] for h in his])
    C = np.array(ctl)
    L.append(f"A. THE SHAPE at his {len(H)} clicks vs {len(C)} same-sitting moments (random side): points his way")
    L.append(f"   push T-15 -> T-3: his mean {np.nanmean(H[:, 0]):+.2f}, median {np.nanmedian(H[:, 0]):+.2f}, share >= +0.5 {np.mean(H[:, 0] >= 0.5) * 100:.0f}%,"
             f" <= -0.5 {np.mean(H[:, 0] <= -0.5) * 100:.0f}%  | control share >= +0.5 {np.mean(C[:, 0] >= 0.5) * 100:.0f}%")
    L.append(f"   pull T-3 -> T:    his mean {np.nanmean(H[:, 1]):+.2f}, median {np.nanmedian(H[:, 1]):+.2f}, share <= -0.25 {np.mean(H[:, 1] <= -0.25) * 100:.0f}%"
             f"  | control {np.mean(C[:, 1] <= -0.25) * 100:.0f}%")
    both = (H[:, 0] >= 0.5) & (H[:, 1] <= -0.25)
    L.append(f"   push >= +0.5 AND pull <= -0.25 (the s113 shape): his {both.sum()} of {len(H)} ({both.mean() * 100:.0f}%), control "
             f"{np.mean((C[:, 0] >= 0.5) & (C[:, 1] <= -0.25)) * 100:.0f}%")
    # B: rule on all minute moments
    L += ["", "B. THE RULE (push of X points in T-15 -> T-3, pullback >= 0.25 in T-3 -> T, trade the push) at every minute close + 14 s,"
          " +-7 race 10 min"]
    res = {}
    for tag, path in (("seen", TICKS), ("fresh", FRESH)):
        days = {pd.Timestamp(k).normalize(): v for k, v in pickle.loads(Path(path).read_bytes()).items() if v is not None}
        out = {th: [] for th in TH}
        for D, dd in sorted(days.items()):
            ts, mid = dd[0], dd[1]
            for t in np.arange(30 * 60 + 14, 375 * 60 + 14, 60.0):
                p = asof(ts, mid, t - 3) - asof(ts, mid, t - 15)
                q = asof(ts, mid, t) - asof(ts, mid, t - 3)
                if not np.isfinite(p) or not np.isfinite(q) or p == 0:
                    continue
                s = 1 if p > 0 else -1
                if s * q > -0.25:
                    continue
                w = None
                for th in TH:
                    if abs(p) >= th:
                        if w is None:
                            w = race2(ts, mid, t, s, 600, 7, 7)
                        if w is not None:
                            out[th].append(w)
        res[tag] = out
        L.append(f"   {tag} ({len(days)} days): " + "  ".join(f"X {th:g}: {np.mean(v) * 100:5.1f}% (n {len(v)})" for th, v in out.items() if v))
    # C: agreement at his clicks
    agree = []
    for (p, q, s, d, t) in his:
        # p and q are signed his way; the rule's side is sign(raw push) = s * sign(p), so it agrees with him when p > 0
        if abs(p) >= 0.5 and np.sign(p) * q <= -0.25:
            agree.append(int(p > 0))
    L.append("")
    L.append(f"C. at his clicks the rule (X 0.5) fires {len(agree)} times and agrees with his side {sum(agree)} "
             f"({(np.mean(agree) * 100 if agree else 0):.0f}%)")
    u1 = np.nanmean(H[:, 0]) > 0 and np.mean(H[:, 0] >= 0.5) < 0.60
    u2 = all(0.46 <= np.mean(v) <= 0.55 for t in res for v in res[t].values() if len(v) >= 30)
    u3 = (np.mean(agree) if agree else 0) < 0.70
    L += ["", "PREDICTIONS",
          f"  U1 push his way positive on average, share >= +0.5 under 60% -> {'RIGHT' if u1 else 'WRONG'}",
          f"  U2 rule 46-55% at every threshold, both day sets -> {'RIGHT' if u2 else 'WRONG'}",
          f"  U3 rule agrees with his side under 70% where it fires -> {'RIGHT' if u3 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
