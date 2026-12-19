"""s159 - The 60-second horizon: does QQQ / the mega-caps / VIX over the last minute call his side, or NQ's next minute? (2026-12-12)

THE QUEUE (item 8, 2026-12-10): his edge lives over ~60-90 s. s118 (his_macro_lead.py) read ES, RTY, bonds, the euro / yen, gold and oil
over 5-300 s BEFORE his click (nothing, Holm 1.00); s106 read QQQ / MEGA8 / VIX only AFTER his click. The pieces never read before his
click at the minute horizon: the US cash-equity side (QQQ, the 8 mega-caps' lit prints) and VIX - and the LEAD form: QQQ or MEGA8 having
moved MORE than NQ over the last minute, so NQ would catch up.
DATA  backtest/his_post_click_lead.old_windows() (nothing bought): NQ bbo-1s mid, QQQ and MEGA8 = equal-weight log index of NVDA MSFT AAPL
  AMZN GOOGL META AVGO TSLA from Nasdaq's lit prints (trade-reporting facilities left out), the front VIX future mid; as of each second.
  His 46 statement clicks in 31 windows.
LEAN  at T-1 s over the last k s (k = 15, 30, 60, 120): QQQ, MEGA8 (+1), VIX (-1: VIX up = NQ down), and REL-QQQ / REL-MEGA8 = the log
  return of QQQ / MEGA8 minus NQ's; each scaled by its own sd of 1-s moves in that window.
MEASURES  A his side: share of his clicks where the lean points his way (zero leans dropped), binomial p, Holm over the 20 cells; rank of
  his-way lean vs 40 random same-window seconds (>= 60 s from a click). B rule: every 15th window second, lean |z| >= 1 -> trade NQ that
  way, the +-7 race (600 s); and the rank IC of the lean with NQ's next 60 s, all window seconds.
REGISTERED (2026-12-12, before the run)
  Q1 no cell agrees with his side at Holm p < 0.05; ranks 0.40-0.60                                              (80%)
  Q2 every rule's race 46-55%                                                                                     (85%)
  Q3 the 60-s IC of every lean with NQ's next 60 s within +-0.05                                                   (80%)
RESULT (2026-12-12, logs/his_lead60.txt; 31 windows, 46 clicks) - NOTHING. No cell survives Holm (best: MEGA8 moved more than NQ over
  60 s points his way 30 of 45 = 67%, raw p 0.036, Holm 0.71; as a rule 51.6% of 2,875 races). Every rule 48.8-52.5% (Q2 right); ICs with
  NQ's next 60 s -0.029..+0.054. Q1 and Q3 'wrong' only on VIX, which barely ticks (9-15 clicks with a non-zero lean; the 120-s cell:
  18% his way on 11, rank 0.39, IC +0.054). Queue item 8 is closed: no public series' last minute calls his side or NQ's next minute.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_post_click_lead import old_windows
from backtest.his_fair_value import race

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_lead60.txt"
LOOK = (15, 30, 60, 120)
MK = ("QQQ", "MEGA8", "VIX", "REL-QQQ", "REL-MEGA8")
RNG = np.random.default_rng(159)


def series(X, m):
    nq = np.log(X["NQ"])
    if m in ("QQQ", "MEGA8"):
        return np.log(X[m]) if m in X else None
    if m == "VIX":
        return -np.log(X["VIX"]) if "VIX" in X else None
    b = m.split("-")[1]
    return (np.log(X[b]) - nq) if b in X else None


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    W = old_windows()
    his = {(m, k): [] for m in MK for k in LOOK}
    rank = {(m, k): [] for m in MK for k in LOOK}
    rule = {(m, k): [] for m in MK for k in LOOK}
    ic = {(m, k): ([], []) for m in MK for k in LOOK}
    nclk = 0
    for w in W:
        X, a = w["X"], w["a"]
        nq = X["NQ"]
        ci = [(int((pd.Timestamp(t) - a).total_seconds()), s) for t, s in w["clicks"]]
        ci = [(i, s) for i, s in ci if 130 <= i < len(nq) - 1]
        nclk += len(ci)
        cand = [i for i in range(130, len(nq) - 610) if all(abs(i - c) >= 60 for c, _ in ci)]
        ctl = RNG.choice(cand, size=min(40 * max(len(ci), 1), len(cand)), replace=False) if cand else np.array([], int)
        for m in MK:
            p = series(X, m)
            if p is None:
                continue
            d1 = np.diff(p)
            ok = np.isfinite(d1) & (d1 != 0)
            if ok.sum() < 100:
                continue
            sd = d1[ok].std()
            for k in LOOK:
                lean = lambda i: (p[i - 1] - p[i - 1 - k]) / sd if i - 1 - k >= 0 else np.nan
                cv = np.array([lean(i) * RNG.choice([-1, 1]) for i in ctl], float)
                cv = cv[np.isfinite(cv)]
                for i, s in ci:
                    hv = lean(i) * s
                    if np.isfinite(hv):
                        his[(m, k)].append(hv)
                        if len(cv):
                            rank[(m, k)].append((np.sum(cv < hv) + 0.5 * np.sum(cv == hv)) / len(cv))
                for i in range(130, len(nq) - 610, 15):
                    if any(abs(i - c) < 60 for c, _ in ci):
                        continue
                    lv = lean(i)
                    if not np.isfinite(lv):
                        continue
                    f = nq[i + 60] - nq[i] if np.isfinite(nq[i + 60]) and np.isfinite(nq[i]) else np.nan
                    if np.isfinite(f):
                        ic[(m, k)][0].append(lv)
                        ic[(m, k)][1].append(f)
                    if abs(lv) >= 1.0:
                        r = race(nq, i, int(np.sign(lv)))
                        if r is not None:
                            rule[(m, k)].append(r)
    rows = []
    for c in his:
        v = np.array(his[c])
        nz = v[v != 0]
        kh = int((nz > 0).sum())
        p = stats.binomtest(kh, len(nz), 0.5).pvalue if len(nz) else 1.0
        x, y = ic[c]
        rho = stats.spearmanr(x, y)[0] if len(x) > 50 else np.nan
        rows.append(dict(market=c[0], look=c[1], n=len(nz), his_way=kh / len(nz) if len(nz) else np.nan, p=p,
                         rank=np.mean(rank[c]) if rank[c] else np.nan, rule=np.mean(rule[c]) if rule[c] else np.nan,
                         nrule=len(rule[c]), ic=rho, nic=len(x)))
    R = pd.DataFrame(rows).sort_values("p").reset_index(drop=True)
    run, holm = 0.0, []
    for i, p in enumerate(R.p):
        run = max(run, min(1.0, p * (len(R) - i)))
        holm.append(run)
    R["holm"] = holm
    R = R.sort_values(["market", "look"]).reset_index(drop=True)
    pr(f"backtest/his_lead60.py - {len(W)} windows, {nclk} of his clicks; + = the lean pointed HIS way before T-1 s")
    pr(f"   {'market':<10}{'look s':>7}{'n':>5}{'his way':>9}{'p':>7}{'Holm':>7}{'rank':>7}{'rule race':>11}{'n':>7}{'IC 60s':>8}{'n':>8}")
    for r in R.itertuples():
        pr(f"   {r.market:<10}{r.look:>7}{r.n:>5}{r.his_way * 100:>8.0f}%{r.p:>7.3f}{r.holm:>7.3f}{r.rank:>7.2f}"
           f"{r.rule * 100:>10.1f}%{r.nrule:>7}{r.ic:>+8.3f}{r.nic:>8}")
    q1 = (R.holm >= 0.05).all() and R["rank"].between(0.40, 0.60).all()
    q2 = R.rule.between(0.46, 0.55).all()
    q3 = R.ic.abs().le(0.05).all()
    pr(f"\n  Q1 no Holm < 0.05, ranks 0.40-0.60 -> {'RIGHT' if q1 else 'WRONG'}")
    pr(f"  Q2 every rule 46-55% -> {'RIGHT' if q2 else 'WRONG'}")
    pr(f"  Q3 every 60-s IC within +-0.05 -> {'RIGHT' if q3 else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
