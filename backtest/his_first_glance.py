"""s182 - THE FIRST GLANCE: his first click of each sitting vs what the chart showed at the minute close just before it (2026-12-13)

THE IDEA (s181 discussion): 22 of 31 sittings are a single trade - he opens the app, looks, clicks within a minute or two. If his decision is
a glance at the closed 1-minute chart, the glance picture at the minute close before his FIRST click should (a) look unusual for that
time of day and (b) carry his side.
SITTINGS  his clicks (trades(), corrected clocks) grouped per day; a gap of >= 30 min starts a new sitting. FIRST = the first click of each.
GLANCE PICTURE  at the last 1-minute close before the click, closed-candle information only (s178 chart details without the live seconds,
  s174 indicators, s173 closed-candle patterns): 4h trend / place / room, day move, 1-min push and last candle, 15 / 60-min move,
  27 indicators, 33 closed-candle patterns. Lined up to the side.
TESTS
  A  each first click's glance (his side) ranked among the SAME NEW YORK CLOCK MINUTE on every other Exness tick day (his days out),
     both sides; Wilcoxon, Holm over the numbers. (Clicks before 10:15 or after 19:15 New York have no control grid and are left out.)
  B  his SIDE from the glance: L2 logistic on 6 plain readings (4h trend, place, day, 1-min push, 15-min, 60-min), leave-one-sitting-out,
     first clicks; against 1,000 shuffled-side fits.
  C  single-trade sittings vs multi-trade sittings: race win of the first click, and the glance readings compared (Mann-Whitney).
REGISTERED (2026-12-13, before the run)
  FG1 no glance reading separates his first clicks from the same clock minute on other days at Holm p < 0.05          (75%)
  FG2 the leave-one-out side accuracy is inside the shuffled 95% range                                                (80%)
  FG3 single-trade and multi-trade sittings' first clicks both win >= 80% of the races                                (70%)
RESULT (2026-12-13, logs/his_first_glance.txt) - THE FIRST GLANCE CARRIES NOTHING. FG1, FG2, FG3 right.
  37 sittings (22 single-trade); 34 first clicks with a picture, won 88%; median 30 s after the minute close.
  A (23 first clicks inside 10:15-19:15 New York): vs the same clock minute on ~180 other days, no reading separates (best: 15-min EMA
  cross and the day's move a little his way, ranks 0.60-0.61, Holm 1.00); closed-candle patterns 0 of 33 at p < 0.05 (5-min outside bar
  11.8% vs 4.9%, p 0.08). B: his side from the glance (6 plain readings, leave-one-sitting-out) 62% right - below simply always
  calling his majority side (71%) and inside shuffled sides (median 65%, p 0.84). C: single-trade sittings won 94% (19), multi-trade
  sittings' first clicks 80% (15); single sittings sit a little nearer the 4h edge ahead and on quieter candles (room 97 vs 185 points,
  rank 0.31, Holm 0.61).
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
from backtest.his_candle_patterns import patterns, race
from backtest.his_box_taken import Chart2, align
from backtest.his_goldmine import IndFast, ICOLS
from backtest.his_momentum_taken import holm

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_first_glance.txt"
CH = ["trend4h", "place", "room", "day", "mom3", "body", "rng1", "m15", "m60"]
PC = [n + f"_{tf}m" for tf in (1, 5, 15) for n in ("up", "engulf", "hammer", "star_ag", "inside", "outside", "doji", "three", "brk",
                                                    "mstar", "maru")]
SIX = ["trend4h", "place", "day", "mom3", "m15", "m60"]


def glance(C, I, ts_close, g, c, off, s):
    f = C.feats(ts_close, g, c)
    if f is None:
        return None
    a = {k: v for k, v in align(f, s).items() if k in CH}
    pt = patterns(g, c, s, off)
    it = I.at(ts_close, s)
    if pt is None or it is None:
        return None
    a.update({k: float(pt[k]) for k in PC})
    a.update(it)
    return a


def logit_loo(Xm, y, groups, lam=1.0):
    from sklearn.linear_model import LogisticRegression
    pred = np.zeros(len(y))
    for gname in np.unique(groups):
        tr, te = groups != gname, groups == gname
        if len(np.unique(y[tr])) < 2:
            pred[te] = y[tr].mean() > 0.5
            continue
        m = LogisticRegression(C=lam).fit(Xm[tr], y[tr])
        pred[te] = m.predict(Xm[te])
    return (pred == y).mean()


def main():
    import MetaTrader5 as mt5
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    C, I = Chart2(), IndFast()
    X = trades().sort_values("utc", kind="stable").reset_index(drop=True)
    X["day"] = X.utc.dt.date
    X["sit"] = 0
    k = 0
    for d, G in X.groupby("day"):
        prev = None
        for i in G.index:
            if prev is None or (X.at[i, "utc"] - prev).total_seconds() >= 1800:
                k += 1
            X.at[i, "sit"] = k
            prev = X.at[i, "utc"]
    nsit = X.groupby("sit").size()
    F = X.groupby("sit").head(1).copy()
    F["n_in"] = F.sit.map(nsit)
    assert mt5.initialize(), mt5.last_error()
    rows = []
    try:
        for r in F.itertuples():
            utc = pd.Timestamp(r.utc)
            p = pull(mt5, utc, pre=4000, post=1500)
            if p is None:
                continue
            sec, g = p
            z = int(np.searchsorted(sec, 0))
            t0 = int(utc.timestamp())
            tcl = t0 // 60 * 60
            cz = z - (t0 - tcl)
            f = glance(C, I, tcl, g, cz, t0 - z, int(r.s))
            if f is None:
                continue
            ny = utc.tz_localize("UTC").tz_convert("America/New_York")
            f.update(s=int(r.s), win=race(g, z, int(r.s)), n_in=int(r.n_in), sit=int(r.sit), nyclock=ny.hour * 3600 + ny.minute * 60,
                     delay=t0 - tcl, dday=str(r.day))
            rows.append(f)
    finally:
        mt5.shutdown()
    H = pd.DataFrame(rows)
    pr(f"backtest/his_first_glance.py - sittings {len(nsit)} (single-trade {int((nsit == 1).sum())}); first clicks with a glance "
       f"picture {len(H)}; they won {H.win.mean() * 100:.0f}% of the races; median delay after the minute close {H.delay.median():.0f} s")
    # A: same clock minute on other days
    TK = ticks()
    key = {str(d)[:10]: d for d in TK}
    his_days = set(H.dday)
    cols = CH + ICOLS
    ctl = {i: [] for i in range(len(H))}
    for day, v in TK.items():
        ds = str(day)[:10]
        if ds in his_days:
            continue
        g = grid(v[0], v[1])
        o = int(pd.Timestamp(ds + " 09:30", tz="America/New_York").tz_convert("UTC").timestamp())
        for i, r in enumerate(H.itertuples()):
            c = r.nyclock - (9 * 3600 + 1800)
            if c < 2760 or c > 35000:
                continue
            for ss in (1, -1):
                f = glance(C, I, o + c, g, c, o, ss)
                if f is not None:
                    ctl[i].append(f)
    res = []
    for cname in cols:
        rk = []
        for i, r in enumerate(H.itertuples()):
            cc = np.array([f[cname] for f in ctl[i]], float)
            cc = cc[np.isfinite(cc)]
            v = getattr(r, cname)
            if len(cc) >= 20 and np.isfinite(v):
                rk.append(((cc < v).sum() + 0.5 * (cc == v).sum()) / len(cc))
        rk = np.array(rk)
        p = stats.wilcoxon(rk - 0.5).pvalue if len(rk) >= 10 else 1.0
        res.append((cname, rk.mean() if len(rk) else np.nan, len(rk), p))
    hb = holm(np.array([x[3] for x in res]))
    pr("\nA  GLANCE PICTURE vs the same New York clock minute on other days (his side; > 0.5 = more his way at his first glance)")
    for (cname, m, n, p), h in sorted(zip(res, hb), key=lambda x: x[0][3])[:10]:
        pr(f"  {cname:<10} rank {m:.2f} (n {n})  p {p:.3f}  Holm {h:.3f}")
    pat = []
    for cname in PC:
        hv = H[cname].mean()
        cv = np.mean([np.mean([f[cname] for f in ctl[i]]) for i in range(len(H)) if ctl[i]])
        pat.append((cname, hv, cv, stats.binomtest(int(H[cname].sum()), len(H), min(max(cv, 1e-6), 1 - 1e-6)).pvalue))
    pat.sort(key=lambda x: x[3])
    pr("  closed-candle patterns (share at his first glances vs the same minute on other days), 5 smallest p of 33:")
    for cname, hv, cv, p in pat[:5]:
        pr(f"    {cname:<11} {hv * 100:5.1f}% vs {cv * 100:5.1f}%  p {p:.3f}")
    # B: side from the glance
    G6 = H[SIX].to_numpy(float) * H.s.to_numpy()[:, None]     # back to absolute (unaligned) readings
    G6 = (G6 - np.nanmean(G6, 0)) / np.nanstd(G6, 0)
    G6 = np.nan_to_num(G6)
    y = (H.s.to_numpy() > 0).astype(int)
    grp = H.sit.to_numpy()
    acc = logit_loo(G6, y, grp)
    rng = np.random.default_rng(182)
    null = np.array([logit_loo(G6, rng.permutation(y), grp) for _ in range(1000)])
    pr(f"\nB  HIS SIDE FROM THE GLANCE (6 plain readings, leave-one-sitting-out logistic, {len(y)} first clicks): {acc * 100:.0f}% right; "
       f"shuffled sides median {np.median(null) * 100:.0f}%, 95th pct {np.quantile(null, 0.95) * 100:.0f}%; p {(null >= acc).mean():.3f} "
       f"(always-the-majority-side {max(y.mean(), 1 - y.mean()) * 100:.0f}%)")
    # C: single vs multi
    S1, SM = H[H.n_in == 1], H[H.n_in > 1]
    pr(f"\nC  SINGLE-TRADE sittings' clicks: {len(S1)}, won {S1.win.mean() * 100:.0f}% | MULTI-TRADE sittings' first clicks: {len(SM)}, won "
       f"{SM.win.mean() * 100:.0f}%")
    rr = []
    for cname in CH + ["delay"]:
        a, b = S1[cname].dropna(), SM[cname].dropna()
        if len(a) >= 5 and len(b) >= 5:
            u = stats.mannwhitneyu(a, b)
            rr.append((cname, u.statistic / (len(a) * len(b)), u.pvalue, a.median(), b.median()))
    hc = holm(np.array([x[2] for x in rr]))
    for (cname, rk, p, ma, mb), h in sorted(zip(rr, hc), key=lambda x: x[0][2])[:5]:
        pr(f"  {cname:<8} rank {rk:.2f} p {p:.3f} Holm {h:.2f}  median single {ma:+.2f}  multi {mb:+.2f}")
    pr("\n  PREDICTIONS")
    pr(f"   FG1 no glance reading at Holm < 0.05 -> {'RIGHT' if (hb >= 0.05).all() else 'WRONG'}")
    pr(f"   FG2 side accuracy inside the shuffled 95% range -> {'RIGHT' if acc <= np.quantile(null, 0.95) else 'WRONG'}")
    pr(f"   FG3 single and multi first clicks both >= 80% -> {'RIGHT' if S1.win.mean() >= 0.8 and SM.win.mean() >= 0.8 else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
