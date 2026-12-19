"""HIS OVERRIDE MOMENTS: when the 3-clue setup was on and he took the OTHER side, what was different? (2026-12-14)

THE USER (2026-12-14): "study his override moments across all his trades" (after s203: on 14 Dec he took the setup when it worked and
went against it twice exactly when it failed).
DATA   the s202 setup moments (every 15 s of 2026, 04:00-16:00 New York; his_confirmation_moments.parquet) with the s203 extras (extension
       since the setup appeared, last 5 minutes; his_confirmation_ext.parquet) and 4-hour-chart readings (his_confirmation_4h.parquet).
CLASS  each of his 2026 clicks: WITH (a setup moment in the 30 s before the click and he took its side), OVERRIDE (a setup was on and he
       took the opposite side), NONE (no setup on).
QUESTIONS
  Q1 how often does each class happen, how often did HE win, and how often did the SETUP win at those moments?
  Q2 what differs between his WITH and OVERRIDE moments (every reading, Mann-Whitney)?
  Q3 the test that matters: a model learned from his WITH vs OVERRIDE choices, applied to all 146k setup moments (each half of the year
     read with the model trained on his clicks only): do the moments that look like his overrides LOSE for the setup?
REGISTERED (2026-12-14, before the run)
  O1 the setup lost at most of his override moments (his overrides were right)                          (75%)
  O2 no reading separates WITH from OVERRIDE after Holm                                                (75%)
  O3 at all moments, 'override-like' setups win 45-55%, like the rest - his override is not in the data (80%)
RESULT (2026-12-14, logs/his_override.txt) - O1, O2, O3 RIGHT.
  70 clicks: WITH the setup 20 (he won 90%; the setup won at those moments 85%), OVERRIDE 6 (he won 6 of 6; the setup lost 4 of 6),
  NONE 44 (86%). He follows the setup at its good moments and fades it at bad ones - but the same setup wins 50% at all moments.
  His overrides came on extended pushes AT the 4-hour extreme: push 10.2 vs 3.8 points, NASDAQ lead 3.0 vs 0.9 bp (p 0.033, Holm 0.63),
  room to the 4h extreme 4.7 vs 140 points, last 5 minutes +49 vs +8, 4h trend +66 vs -1. As a rule that exhaustion fails: setups at the
  4h extreme after a 30+ point 5-minute run with a strong push win 48.7-50.6% on both halves (fading them ~50%). A model of
  'override-likeness' learned from his 26 clicks puts its top 1% / 5% at 48.3-51.5%; fading the top 5% wins 51.0%.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_override.txt"
FE = ["push", "lead", "pace", "room4", "trend4", "daytrend", "candle", "range60", "tests", "spx_conf", "ext", "m5",
      "c4col", "p4col", "vsprev", "prevplace", "mod", "secm", "isbreak"]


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
    from scipy.stats import mannwhitneyu, binomtest
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from backtest.his_decompose import trades
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    A = pd.read_parquet(DATA / "his_confirmation_moments.parquet")
    A = A.merge(pd.read_parquet(DATA / "his_confirmation_ext.parquet")[["day", "k", "ext", "m5"]], on=["day", "k"])
    A = A.merge(pd.read_parquet(DATA / "his_confirmation_4h.parquet"), on=["day", "k"])
    A["isbreak"] = (A.kind == "break").astype(float)
    A = A.sort_values(["day", "k"]).reset_index(drop=True)
    X = trades()
    X["utc"] = pd.to_datetime(X.utc)
    X = X[X.utc >= "2026-01-01"].sort_values("utc").reset_index(drop=True)
    ny = X.utc.dt.tz_localize("UTC").dt.tz_convert("America/New_York")
    X["day"] = ny.dt.strftime("%Y-%m-%d")
    X["k"] = (ny - ny.dt.normalize()).dt.total_seconds().astype(int)
    import MetaTrader5 as mt5
    from backtest.his_china import path
    from backtest.his_level_behaviour import grid, race
    assert mt5.initialize()
    rows = []
    try:
        for x in X.itertuples():
            D = A[(A.day == x.day) & (A.k <= x.k) & (A.k >= x.k - 30)]
            P = path(mt5, "USTECm", pd.Timestamp(x.utc), 60, 700)
            won = np.nan
            if P is not None:
                s, g, _ = grid(*P)
                won = float(race(s, g, 0) == x.s)
            if len(D) == 0:
                rows.append(dict(cls="NONE", his_won=won))
                continue
            r = D.iloc[-1].to_dict()
            r.update(cls="WITH" if r["side"] == x.s else "OVERRIDE", his_won=won, setup_won=r["win"])
            rows.append(r)
    finally:
        mt5.shutdown()
    C = pd.DataFrame(rows)
    pr(f"backtest/his_override.py - {len(C)} of his 2026 NASDAQ clicks vs the 3-clue level setup in the 30 s before each click")
    pr(f"\n  Q1 {'class':<10}{'clicks':>7}{'he won the race':>18}{'the setup won there':>22}")
    for c in ("WITH", "OVERRIDE", "NONE"):
        G = C[C.cls == c]
        sw = f"{G.setup_won.mean():.0%}" if c != "NONE" and len(G) else "-"
        pr(f"     {c:<10}{len(G):>7}{G.his_won.mean():>17.0%}{sw:>22}")
    O = C[C.cls == "OVERRIDE"]
    if len(O):
        k = int((O.setup_won == 0).sum())
        pr(f"     at his {len(O)} overrides the setup LOST {k} times ({k / len(O):.0%}; p vs a coin {binomtest(k, len(O)).pvalue:.2f})")
    W = C[C.cls.isin(["WITH", "OVERRIDE"])].copy()
    W["ov"] = (W.cls == "OVERRIDE").astype(int)
    pr(f"\n  Q2 readings at his WITH vs OVERRIDE moments (median)")
    ps = []
    for f in FE:
        a, b = W.loc[W.ov == 0, f].astype(float), W.loc[W.ov == 1, f].astype(float)
        p = mannwhitneyu(a, b).pvalue if min(len(a), len(b)) >= 3 else np.nan
        ps.append(p)
        pr(f"     {f:<10} with {a.median():8.2f}   override {b.median():8.2f}   p {p:.3f}")
    hp = holm(np.nan_to_num(ps, nan=1.0))
    o = np.argsort(ps)[:3]
    pr(f"     smallest: " + ", ".join(f"{FE[i]} p {ps[i]:.3f} (Holm {hp[i]:.2f})" for i in o))
    # Q3: learn 'override-likeness' from his clicks, apply to every setup moment
    sc = StandardScaler().fit(W[FE].astype(float))
    m = LogisticRegression(C=0.3, max_iter=3000).fit(sc.transform(W[FE].astype(float)), W.ov)
    p = m.predict_proba(sc.transform(A[FE].astype(float)))[:, 1]
    A["ovl"] = p
    A["half"] = np.where(pd.to_datetime(A.day) < "2026-07-01", "Jan-Jun", "Jul-Dec")
    pr(f"\n  Q3 every 2026 setup moment scored by how much it looks like his OVERRIDES (model learned from his {len(W)} clicks)")
    pr(f"     {'override-likeness':<24}{'Jan-Jun: setup wins':>24}{'Jul-Dec: setup wins':>24}")
    q = np.quantile(A.ovl, [0.5, 0.8, 0.95, 0.99])
    for lo, hi, nm in ((0, q[0], "least like (bottom half)"), (q[0], q[1], "50-80%"), (q[1], q[2], "80-95%"), (q[2], q[3], "95-99%"),
                       (q[3], 1.01, "most like (top 1%)")):
        s = (A.ovl >= lo) & (A.ovl < hi)
        pr(f"     {nm:<24}" + "".join(f"{A.win[s & (A.half == h)].mean():>15.1%} of {(s & (A.half == h)).sum():<7,}" for h in ("Jan-Jun", "Jul-Dec")))
    top = A.ovl >= q[2]
    fade = 1 - A.win[top]
    pr(f"     fading the setup at the top 5% override-like moments wins {fade.mean():.1%} (break-even 65%)")
    pr("\n  PREDICTIONS")
    if len(O):
        pr(f"   O1 setup lost at most overrides -> {'RIGHT' if k / len(O) > 0.5 else 'WRONG'} ({k} of {len(O)})")
    pr(f"   O2 nothing separates WITH / OVERRIDE after Holm -> {'RIGHT' if hp.min() >= 0.05 else 'WRONG'} (smallest {hp.min():.2f})")
    t5 = A.win[top]
    pr(f"   O3 override-like setups win 45-55% -> {'RIGHT' if 0.45 <= t5.mean() <= 0.55 else 'WRONG'} ({t5.mean():.1%})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
