"""s181 - THE GOLD-MINE SEARCH WITH VOLUME AND NEWS TIMING ADDED (2026-12-13)

THE USER (2026-12-13): "combine volume and news timing into the search too". s180's search (exact pruned tree, combinations up to 5,
LEARN = first 60% of his sittings by date, CHECK = the rest, 100 shuffled-pick searches, gold check on the market) with two families added:
  VOLUME (s175, real CME NQ 1-min volume; lined up to the candidate's side where it has a side): rvol / vtrend / svol on 1, 5, 15-min
    candles, fvol on 5 / 15-min (11)
  NEWS TIMING (s176, ForexFactory USD calendar): minutes since the last High-impact USD release and to the next one (capped at a day),
    whether the day has a High release, business day of the month, days since the latest BIG release, and the side vs that release's
    60-min NASDAQ reaction (+1 with it / -1 against) (6)
DATA LIMITS  the calendar ends 2026-09-30 and the volume 2026-10-29, so his sittings and the market days are cut at 2026-09-30.
CONDITIONS  the 186 of s179 + thirds of the 17 new numbers (the yes/no and +-1 ones as their own values).
REGISTERED (2026-12-13, before the run)
  V1 the top 20's CHECK pick share is inside the null's 95% range                                                 (85%)
  V2 none of the top 20 wins >= 55% as a market rule on both halves                                                (90%)
  V3 no gold mine                                                                                                   (97%)
RESULT (2026-12-13, logs/his_goldmine_vn.txt; 125 s) - NO GOLD MINE. V1, V2, V3 right.
  To 2026-09-30: 3,224 candidates, 43 sittings (25 LEARN picks, 18 CHECK); 235 conditions; 389,854 rules up to 5 scored. Volume and news
  conditions entered 17 of the top 20 (volume building in the forming 5-min candle, hours since the last release, 'no release day',
  a release soon): they fit the learn picks best (26-33% of firings, base 1.3%) - and on his later sittings the top 20 caught him 1.5%
  (base 1.40%; 16 of 20 caught none). 100 shuffled-pick searches: median 0.8%, 95th pct 6.4% (p 0.37). Market: 38.3-54.4%, none >= 55%
  on both halves. Adding volume and news gave the search more ways to fit 25 trades, not a key.
  Check: the cache rebuild (now with timestamps) reproduced s179's log line for line.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

import backtest.mt5_1m as M1
from backtest.his_goldmine import CACHE, NUM, PCOLS, pack
from backtest.his_goldmine45 import search, fire
from backtest.his_volume_taken import Vol
from backtest.his_news_month import BIG

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_goldmine_vn.txt"
END = "2026-09-30"
VCOLS = [f"{n}_{tf}m" for tf in (1, 5, 15) for n in ("rvol", "vtrend", "svol")] + ["fvol_5m", "fvol_15m"]
NCOLS = ["n_since", "n_to", "n_dayhigh", "n_bdom", "n_bigage", "n_bigside"]


def add_volume_news(Z, V, hi_ts, big_ts, big_react, bdom):
    rows = []
    for ts, s in zip(Z.ts.to_numpy(), Z.side.to_numpy()):
        f = V.at(int(ts), int(s)) or {}
        r = {c: f.get(c, np.nan) for c in VCOLS}
        i = np.searchsorted(hi_ts, ts, "right") - 1
        r["n_since"] = min((ts - hi_ts[i]) / 60, 1440) if i >= 0 else 1440
        r["n_to"] = min((hi_ts[i + 1] - ts) / 60, 1440) if i + 1 < len(hi_ts) else 1440
        day = pd.Timestamp(int(ts), unit="s", tz="UTC").tz_convert("America/New_York").date()
        r["n_dayhigh"] = float(i >= 0 and pd.Timestamp(int(hi_ts[i]), unit="s", tz="UTC").tz_convert("America/New_York").date() == day)
        r["n_bdom"] = bdom.get(day, np.nan)
        j = np.searchsorted(big_ts, ts, "right") - 1
        r["n_bigage"] = (ts - big_ts[j]) / 86400 if j >= 0 else np.nan
        r["n_bigside"] = s * big_react[j] if j >= 0 else np.nan
        rows.append(r)
    return pd.concat([Z.reset_index(drop=True), pd.DataFrame(rows)], axis=1)


def conds(D, A):
    names, MD, MA = [], [], []
    for c in NUM + VCOLS + ["n_since", "n_to", "n_bdom", "n_bigage"]:
        lo, hi = np.nanquantile(D[c], [1 / 3, 2 / 3])
        for lab, f in (("low", lambda x: x <= lo), ("mid", lambda x: (x > lo) & (x < hi)), ("high", lambda x: x >= hi)):
            names.append(f"{c} {lab}")
            MD.append(f(D[c].to_numpy()))
            MA.append(f(A[c].to_numpy()))
    for c in PCOLS:
        names.append(f"{c} yes")
        MD.append(D[c].to_numpy() > 0.5)
        MA.append(A[c].to_numpy() > 0.5)
    for c, v, lab in (("n_dayhigh", 1, "release day"), ("n_dayhigh", 0, "no release day"), ("n_bigside", 1, "with big-release move"),
                      ("n_bigside", -1, "against big-release move")):
        names.append(lab)
        MD.append(D[c].to_numpy() == v)
        MA.append(A[c].to_numpy() == v)
    return names, np.array(MD), np.array(MA)


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    t_ = time.time()
    D, A = pd.read_pickle(CACHE)
    D = D[D.date <= END].reset_index(drop=True)
    A = A[A.dday <= END].reset_index(drop=True)
    cal = pd.read_csv(ROOT / "strategy_analysis/data/ff_calendar.csv", parse_dates=["utc"], keep_default_na=False)
    usd = cal[cal.currency == "USD"]
    hi = usd[usd.impact.str.lower() == "high"].sort_values("utc")
    hi_ts = (hi.utc.astype("int64") // 10**9).to_numpy() if hi.utc.dtype.kind == "M" else hi.utc.map(lambda x: int(x.timestamp())).to_numpy()
    hi_ts = np.array([int(pd.Timestamp(x).timestamp()) for x in hi.utc])
    big = usd[usd.name.isin(BIG)].sort_values("utc").drop_duplicates("utc")
    big_ts = np.array([int(pd.Timestamp(x).timestamp()) for x in big.utc])
    b = M1.load("USTECm")
    bt, bc = b.t.to_numpy() // 1000, b.c.to_numpy()
    pxb = lambda ts: bc[max(np.searchsorted(bt, ts, "left") - 1, 0)]
    pxa = lambda ts: bc[max(np.searchsorted(bt, ts, "right") - 1, 0)]
    big_react = np.array([np.sign(pxa(t + 3600) - pxb(t)) for t in big_ts])
    bd = pd.Series(pd.bdate_range("2025-12-01", "2026-12-31"))
    bdom = dict(zip(bd.dt.date, bd.groupby(bd.dt.to_period("M")).cumcount() + 1))
    V = Vol()
    D = add_volume_news(D, V, hi_ts, big_ts, big_react, bdom)
    A = add_volume_news(A, V, hi_ts, big_ts, big_react, bdom)
    D = D[D.sit.isin(D[(D.pos == 1)].sit)].reset_index(drop=True)
    names, MD, MA = conds(D, A)
    P = pack(MD)
    sits = D.drop_duplicates("sit").sort_values("date", kind="stable").sit.to_list()
    learn = set(sits[: int(len(sits) * 0.6)])
    isL = D.sit.isin(learn).to_numpy()
    pos = D.pos.to_numpy() == 1
    top, nodes = search(P, pos, isL)
    lab = lambda r: " & ".join(names[x] for x in r if x >= 0)

    def chk(rules, pm):
        p = f = 0
        for r in rules:
            m = fire(MD, r)
            p += int((m & pm & ~isL).sum())
            f += int((m & ~isL).sum())
        return p / max(f, 1)

    real = chk(top, pos)
    pr(f"backtest/his_goldmine_vn.py - to {END}: {len(D)} candidates, {len(sits)} sittings (picks LEARN {int((pos & isL).sum())}, CHECK "
       f"{int((pos & ~isL).sum())}); {len(names)} conditions (volume + news added), combinations up to 5; rules with >= 5 LEARN picks "
       f"scored: {nodes:,}; market moment-sides {len(A):,}")
    pr("\nTOP 20 (picked on LEARN)")
    for r in top:
        m = fire(MD, r)
        lp, lf = int((m & pos & isL).sum()), int((m & isL).sum())
        cp, cf = int((m & pos & ~isL).sum()), int((m & ~isL).sum())
        pr(f"  {lab(r)[:112]:<112} LEARN {lp:2d}/{lf:<4d}{lp / lf * 100:4.0f}%  CHECK {cp:2d}/{cf:<4d}{cp / max(cf, 1) * 100:4.0f}%")
    pr(f"  top-20 pooled CHECK pick share {real * 100:.1f}% (base {pos[~isL].mean() * 100:.2f}%)")
    vn = [i for i, n in enumerate(names) if n.split(" ")[0] in VCOLS + NCOLS or n in ("release day", "no release day",
                                                                                         "with big-release move", "against big-release move")]
    used = sum(any(x in vn for x in r if x >= 0) for r in top)
    pr(f"  rules in the top 20 that use a volume or news condition: {used}")
    rng = np.random.default_rng(181)
    sid = D.sit.to_numpy()
    groups = [np.flatnonzero(sid == s_) for s_ in sits]
    nullv = []
    for it in range(100):
        pm = np.zeros(len(D), bool)
        for gi in groups:
            pm[rng.choice(gi)] = True
        tn, _ = search(P, pm, isL)
        nullv.append(chk(tn, pm))
    nullv = np.array(nullv)
    p_null = (nullv >= real).mean()
    pr(f"\nNULL (100 shuffled-pick searches): top-20 CHECK share median {np.median(nullv) * 100:.1f}%, 95th pct "
       f"{np.quantile(nullv, 0.95) * 100:.1f}%; real {real * 100:.1f}% -> p {p_null:.2f}")
    h1 = set(sorted(A.dday.unique())[: A.dday.nunique() // 2])
    A1 = A.dday.isin(h1).to_numpy()
    rc = A.race.to_numpy()
    pr("\nGOLD CHECK - the top 20 as market rules (Exness days to 2026-09-30, his sittings out): first / second half")
    best55 = gold = False
    for r in top:
        m = fire(MA, r)
        w1, w2 = rc[m & A1], rc[m & ~A1]
        if len(w1) >= 30 and len(w2) >= 30:
            best55 |= w1.mean() >= 0.55 and w2.mean() >= 0.55
            gold |= w1.mean() >= 0.60 and w2.mean() >= 0.60 and p_null < 0.05
        pr(f"  {lab(r)[:112]:<112} n {len(w1):5d}/{len(w2):<5d} {w1.mean() * 100 if len(w1) else float('nan'):5.1f}% / "
           f"{w2.mean() * 100 if len(w2) else float('nan'):5.1f}%")
    pr(f"\n  ({time.time() - t_:.0f} s)")
    pr("  PREDICTIONS")
    pr(f"   V1 CHECK inside the null's 95% range -> {'RIGHT' if real <= np.quantile(nullv, 0.95) else 'WRONG'}")
    pr(f"   V2 none of the top 20 >= 55% on both halves -> {'RIGHT' if not best55 else 'WRONG'}")
    pr(f"   V3 no gold mine -> {'RIGHT' if not gold else 'WRONG - GOLD MINE'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
