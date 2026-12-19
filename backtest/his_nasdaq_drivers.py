"""EVERYTHING THAT MOVES NASDAQ, BEFORE HIS CLICKS, ON ONE TABLE (2026-12-14)

THE USER (2026-12-14): "whatever affects nasdaq and I want it checked". Earlier tests read these markets in pieces and on CME data that
ends 2026-10-29 (s32 mega-caps / dollar / bitcoin, s79 world indices, s118 macro futures, s159 lead form, s192 yuan, s193 dollar). This
puts every NASDAQ driver Exness quotes on one table, at ALL his 2026 clicks (to 2026-12-14), the same way as his_china.py.
MARKETS (Exness ticks, mid; 'his way' = the move that is good for NASDAQ before a buy, bad before a sell)
  stocks / indices up = good:   S&P 500, Dow, the 8 mega-caps (NVDA AAPL MSFT AMZN META GOOGL AVGO TSLA), DAX, Euro Stoxx, FTSE, Nikkei,
                                Hang Seng, ASX
  risk currencies:              Dollar Index DOWN, USD/JPY UP (weaker yen = risk-on), EUR/USD UP, AUD/USD UP, USD/CNH DOWN
  others:                       bitcoin UP, oil UP, gold DOWN (signs only set the 'his way' column; the test is two-sided)
  COMPOSITE                     the average of all of them, each move scaled by its own sd at the control moments
READ   each market's move over the last 10 / 30 / 60 / 120 / 300 s before the click, rank among same-sitting controls (+-2..20 min, same
       second of the minute, >= 60 s from any click), Wilcoxon on rank - 0.5, Holm over every market x window. As a rule: NASDAQ's side
       from that market's last-60 s move at the control moments, the +-7 race on USTECm.
REGISTERED (2026-12-14, before the run)
  N1 no market x window survives Holm (80%)      N2 every rule wins 45-55% (85%)      N3 the composite ranks 0.45-0.58 at every window (75%)
RESULT (2026-12-14, logs/his_nasdaq_drivers.txt) - N1, N2, N3 RIGHT. 70 clicks, 24 markets + a composite, 125 cells: no cell survives Holm
  (smallest raw p: Apple 300 s 0.045, oil 0.055, Amazon 0.063 - all Holm 1.00); ranks 0.43-0.58; 'moved his way' 22-64%; every rule
  47.8-52.0% of ~2,000-2,400 races (best Apple 52.0%); the composite 0.48-0.53. No NASDAQ driver moves first at his clicks.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from backtest.his_china import path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_nasdaq_drivers.txt"
WIN = [10, 30, 60, 120, 300]
MK = [("S&P 500", "US500m", 1), ("Dow", "US30m", 1), ("NVIDIA", "NVDAm", 1), ("Apple", "AAPLm", 1), ("Microsoft", "MSFTm", 1),
      ("Amazon", "AMZNm", 1), ("Meta", "METAm", 1), ("Google", "GOOGLm", 1), ("Broadcom", "AVGOm", 1), ("Tesla", "TSLAm", 1),
      ("DAX", "DE30m", 1), ("Euro Stoxx", "STOXX50m", 1), ("FTSE", "UK100m", 1), ("Nikkei", "JP225m", 1), ("Hang Seng", "HK50m", 1),
      ("ASX", "AUS200m", 1), ("Dollar Index", "DXYm", -1), ("USD/JPY", "USDJPYm", 1), ("EUR/USD", "EURUSDm", 1),
      ("AUD/USD", "AUDUSDm", 1), ("USD/CNH (yuan)", "USDCNHm", -1), ("Bitcoin", "BTCUSDm", 1), ("Oil", "USOILm", 1), ("Gold", "XAUUSDm", -1)]


def holm(ps):
    ps = np.asarray(ps, float)
    o = np.argsort(ps)
    hp = np.empty_like(ps)
    run = 0.0
    for k, i in enumerate(o):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        hp[i] = run
    return hp


def main():
    import MetaTrader5 as mt5
    from scipy.stats import wilcoxon
    from backtest.his_decompose import trades
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    X = trades()
    X["utc"] = pd.to_datetime(X.utc)
    X = X[X.utc >= "2026-01-01"].sort_values("utc").reset_index(drop=True)
    allu = X.utc.to_numpy()
    assert mt5.initialize(), mt5.last_error()
    R = {nm: {n: [] for n in WIN} for nm, _, _ in MK}     # per market, window: (his aligned move, control moves array)
    rule = {nm: [] for nm, _, _ in MK}
    comp = {n: [] for n in WIN}
    try:
        for x in X.itertuples():
            u = pd.Timestamp(x.utc)
            ctl = [k * 60 for k in range(-20, 21) if abs(k) >= 2]
            ctl = [c for c in ctl if np.min(np.abs((allu - np.datetime64(u + pd.Timedelta(seconds=c))) / np.timedelta64(1, "s"))) >= 60]
            N = path(mt5, "USTECm", u, 1300, 2000)
            race = {}
            if N is not None:
                tn, mn = N
                for c in ctl:
                    i = np.searchsorted(tn, c, "right") - 1
                    if i < 0:
                        continue
                    seg = mn[i + 1:np.searchsorted(tn, c + 600, "right")] - mn[i]
                    up, dn = np.flatnonzero(seg >= 7), np.flatnonzero(seg <= -7)
                    if len(up) or len(dn):
                        race[c] = 1 if (len(up) and (not len(dn) or up[0] < dn[0])) else -1
            zc = {n: [] for n in WIN}
            for nm, sym, sg in MK:
                P = path(mt5, sym, u, 1600, 1600)
                if P is None:
                    continue
                t, m = P

                def mv(c, n):
                    a = np.searchsorted(t, c - n, "right") - 1
                    b = np.searchsorted(t, c, "right") - 1
                    return np.nan if a < 0 or b < 0 or t[b] < c - n - 30 else m[b] - m[a]
                for n in WIN:
                    h = mv(0.0, n)
                    cs = np.array([mv(float(c), n) for c in ctl])
                    cs = cs[np.isfinite(cs)]
                    if not np.isfinite(h) or len(cs) < 10 or np.std(cs) == 0:
                        continue
                    R[nm][n].append((sg * x.s * h, cs))
                    sd = np.sqrt(np.mean(cs ** 2))
                    zc[n].append((sg * x.s * h / sd, sg * cs / sd))
                for c, w in race.items():
                    y = mv(float(c), 60)
                    if np.isfinite(y) and y != 0:
                        rule[nm].append(float(np.sign(sg * y) == w))
            for n in WIN:
                if len(zc[n]) >= 5:
                    his = np.mean([a for a, _ in zc[n]])
                    k = min(len(b) for _, b in zc[n])
                    cs = np.mean([b[:k] for _, b in zc[n]], 0)
                    comp[n].append((his, cs))
    finally:
        mt5.shutdown()

    def rank(his, cs):
        v = np.concatenate([-cs, cs])
        return ((v < his).sum() + 0.5 * (v == his).sum()) / len(v)
    pr(f"backtest/his_nasdaq_drivers.py - {len(X)} of his 2026 NASDAQ clicks (to {X.utc.max():%Y-%m-%d}); every NASDAQ driver Exness quotes")
    pr(f"  per market: clicks covered | moved his way before the click (10 / 30 / 60 / 120 / 300 s) | mean rank vs same-sitting moments "
       f"| rule from its last 60 s (+-7 race)")
    cells, names = [], []
    for nm, _, _ in MK:
        ag, rk = [], []
        for n in WIN:
            L = R[nm][n]
            if len(L) < 10:
                ag.append(np.nan); rk.append(np.nan)
                continue
            r = np.array([rank(h, c) for h, c in L])
            ag.append(np.mean([h > 0 for h, _ in L]))
            rk.append(r.mean())
            cells.append(wilcoxon(r - 0.5).pvalue)
            names.append(f"{nm} {n}s")
        nc = len(R[nm][60])
        pr(f"   {nm:<15} {nc:>3} | " + " ".join(f"{a:4.0%}" if np.isfinite(a) else "   -" for a in ag) + " | "
           + " ".join(f"{b:.2f}" if np.isfinite(b) else "  - " for b in rk)
           + f" | {np.mean(rule[nm]) if rule[nm] else np.nan:.1%} of {len(rule[nm]):,}")
    crk = []
    for n in WIN:
        r = np.array([rank(h, c) for h, c in comp[n]])
        crk.append(r.mean())
        cells.append(wilcoxon(r - 0.5).pvalue)
        names.append(f"COMPOSITE {n}s")
    pr(f"   {'COMPOSITE':<15} {len(comp[60]):>3} | " + " ".join(f"{np.mean([h > 0 for h, _ in comp[n]]):4.0%}" for n in WIN) + " | "
       + " ".join(f"{b:.2f}" for b in crk) + " |")
    hp = holm(cells)
    o = np.argsort(cells)[:5]
    pr(f"\n  {len(cells)} market x window cells; smallest raw p: " + ", ".join(f"{names[i]} {cells[i]:.3f} (Holm {hp[i]:.2f})" for i in o))
    rr = {nm: np.mean(v) for nm, v in rule.items() if v}
    best = max(rr, key=rr.get)
    pr(f"  rules: {min(rr.values()):.1%} .. {max(rr.values()):.1%} (best {best})")
    pr("\n  PREDICTIONS")
    pr(f"   N1 nothing survives Holm -> {'RIGHT' if hp.min() >= 0.05 else 'WRONG'} (smallest {hp.min():.2f})")
    pr(f"   N2 every rule 45-55% -> {'RIGHT' if all(0.45 <= v <= 0.55 for v in rr.values()) else 'WRONG'}")
    pr(f"   N3 composite ranks 0.45-0.58 -> {'RIGHT' if all(0.45 <= v <= 0.58 for v in crk) else 'WRONG'} ({', '.join(f'{v:.2f}' for v in crk)})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
