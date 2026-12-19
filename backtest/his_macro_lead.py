"""BONDS, THE DOLLAR, THE YEN, OIL, GOLD - IN THE SECONDS BEFORE HIS CLICK (2026-11-27)

THE USER (2026-11-27): "keep looking, try something else". s106 (his_post_click_lead.py) showed bonds / FX / gold / oil stay flat AFTER his
click; his_crossmarket.py (Exness gold, USDJPY) and his_crossfut.py / his_loopholes.py (ES only) looked before it. Never tested: the CME
macro futures BEFORE his click - a NASDAQ trader watching rates would buy when bonds rally (yields fall) and sell when they drop. Each market
is signed so that + means GOOD for NASDAQ:
  ZN, ZB (10-year / 30-year Treasury futures)  bond price up = yields down = +       6E (euro)  up = dollar down = +
  6J (yen)  up = risk-off = -       CL (crude)  up = +  (risk appetite)       GC (gold)  up = -  (haven)       RTY, ES  up = +
FEATURE  the signed move over the last 5 / 15 / 30 / 60 / 120 / 300 s before T-1 s (bbo-1s mids, cross_bbo1s.pkl, his 31 windows), in
  units of that market's own 1-second move sd in the window, times his side: > 0 = the market leaned his way.
MEASURES  A: share of his clicks where it leaned his way, and the rank of his value among 40 same-sitting control moments (random side,
  >= 60 s from any click); Holm over all market x look-back cells.  B: each market x look-back as a rule (trade NQ the way the market leans,
  |move| >= 1 sd) at every 15th second of the windows, the +-7 race on NQ, 10 minutes.

REGISTERED BEFORE THE FIRST RUN (2026-11-27)
  K1  No cell survives Holm at 0.05 for his side; ranks 0.40-0.60. (85%)
  K2  Every rule wins 46-55% of NQ races. (85%)
  K3  ZN / ZB lean his way at most 60% of his clicks at every look-back. (80%)

RESULT (2026-11-27, logs/his_macro_lead.txt) - NOTHING SURVIVES HOLM (48 cells, every Holm 1.00); K2 right, K1 wrong only on ranks
  (RTY 15 s rank 0.40, just under the band), K3 WRONG: the 10-year and 30-year bond futures had moved his way over the 5 minutes before
  22 of 31 / 18 of 26 clicks (71% / 69%, raw p 0.029 / 0.076, ranks 0.59 / 0.57). As a rule the same reading - trade NQ the way bonds
  leaned over 5 minutes - wins 49.6% (ZN, 2,496 races) and 48.6% (ZB) in the same windows. So the bond lean is the best of 48 cells at
  his clicks and carries no direction for the market: chance or a habit of his, not a usable side. Every other market 34-67% his way,
  rules 48-54%.

    python -m backtest.his_macro_lead
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.his_fair_value import on_grid, race  # noqa: E402

DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_macro_lead.txt"
SIGN = {"ZN.v.0": 1, "ZB.v.0": 1, "6E.v.0": 1, "6J.v.0": -1, "CL.v.0": 1, "GC.v.0": -1, "RTY.v.0": 1, "ES.v.0": 1}
LOOK = (5, 15, 30, 60, 120, 300)
RNG = np.random.default_rng(1130)


def main():
    from scipy.stats import binomtest
    import backtest.his_tape as TP
    x = TP.entries()
    nqd = pickle.loads((DATA / "nq_bbo1s.pkl").read_bytes())
    cr = pickle.loads((DATA / "cross_bbo1s.pkl").read_bytes())
    his = {(m, k): [] for m in SIGN for k in LOOK}
    rank = {(m, k): [] for m in SIGN for k in LOOK}
    rule = {(m, k): [] for m in SIGN for k in LOOK}
    for key, s in nqd.items():
        a, b = pd.Timestamp(key[0]), pd.Timestamp(key[1])
        grid = pd.date_range(a, b, freq="1s")
        nq = on_grid(s, grid)
        cl = x[(x.utc >= a) & (x.utc <= b)]
        ci = [(int((pd.Timestamp(r.utc) - a).total_seconds()), int(r.s)) for r in cl.itertuples()]
        if not ci:
            continue
        cand = [i for i in range(320, len(grid) - 610) if min(abs(i - c) for c, _ in ci) >= 60]
        ctl = RNG.choice(cand, size=min(40 * len(ci), len(cand)), replace=False) if cand else []
        for m, sg in SIGN.items():
            v = cr.get((m, key[0]))
            if v is None:
                continue
            p = on_grid(v, grid)
            d1 = np.diff(p)
            sd = np.nanstd(d1[np.isfinite(d1) & (d1 != 0)]) if np.isfinite(d1).sum() > 100 else np.nan
            if not np.isfinite(sd) or sd == 0:
                continue
            for k in LOOK:
                def lean(i):
                    j = i - 1
                    if j - k < 0:
                        return np.nan
                    return sg * (p[j] - p[j - k]) / sd
                cv = np.array([lean(i) * RNG.choice([-1, 1]) for i in ctl], float)
                cv = cv[np.isfinite(cv)]
                for i, side in ci:
                    hv = lean(i) * side
                    if np.isfinite(hv):
                        his[(m, k)].append(hv)
                        if len(cv):
                            rank[(m, k)].append((np.sum(cv < hv) + 0.5 * np.sum(cv == hv)) / len(cv))
                for i in range(320, len(grid) - 1, 15):
                    if min(abs(i - c) for c, _ in ci) < 60:
                        continue
                    lv = lean(i)
                    if np.isfinite(lv) and abs(lv) >= 1.0:
                        w = race(nq, i, int(np.sign(lv)))
                        if w is not None:
                            rule[(m, k)].append(w)
    rows = []
    for c in his:
        v = np.array(his[c])
        nz = v[v != 0]
        k_his = int((nz > 0).sum())
        p = binomtest(k_his, len(nz), 0.5).pvalue if len(nz) else 1.0
        rows.append(dict(market=c[0].split(".")[0], look=c[1], n=len(nz), his_way=k_his / len(nz) if len(nz) else np.nan, p=p,
                         rank=np.mean(rank[c]) if rank[c] else np.nan, rule=np.mean(rule[c]) if rule[c] else np.nan, nrule=len(rule[c])))
    R = pd.DataFrame(rows).sort_values("p").reset_index(drop=True)
    run, holm = 0.0, []
    for i, p in enumerate(R.p):
        run = max(run, min(1.0, p * (len(R) - i)))
        holm.append(run)
    R["holm"] = holm
    R = R.sort_values(["market", "look"]).reset_index(drop=True)
    L = [f"backtest/his_macro_lead.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; + = the market leaned HIS way before T-1 s", "",
         f"   {'market':<6}{'look s':>7}{'n':>5}{'his way':>9}{'p':>7}{'Holm':>7}{'rank':>7}{'rule races':>12}{'n':>7}"]
    for r in R.itertuples():
        L.append(f"   {r.market:<6}{r.look:>7}{r.n:>5}{r.his_way * 100:>8.0f}%{r.p:>7.3f}{r.holm:>7.3f}{r.rank:>7.2f}{r.rule * 100:>11.1f}%{r.nrule:>7}")
    k1 = (R.holm >= 0.05).all() and R["rank"].between(0.40, 0.60).all()
    k2 = R.rule.dropna().between(0.46, 0.55).all()
    k3 = (R[R.market.isin(["ZN", "ZB"])].his_way <= 0.60).all()
    L += ["", "PREDICTIONS", f"  K1 no Holm < 0.05, ranks 0.40-0.60 -> {'RIGHT' if k1 else 'WRONG'}",
          f"  K2 every rule 46-55% -> {'RIGHT' if k2 else 'WRONG'}", f"  K3 bonds lean his way <= 60% -> {'RIGHT' if k3 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
