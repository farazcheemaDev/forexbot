"""HIS THREE SURVIVING LEANS, TOGETHER: NASDAQ ahead of the S&P (60 s) + the 5-minute pullback + a calm last minute (2026-12-16)

THE USER (2026-12-16): "don't buy anything, look for clues for his side". The leans with the most support (s208, s209):
  LEAD   NASDAQ moved more than the S&P over the last 60 s, his way (forward 16/24, pooled 46/69 = 67%; s159, s208)
  PULL   he trades against the 5-minute stretch: price under its 5-minute EMA50 / RSI14 low before his buys, over before his sells
         (rank 0.42, p 0.006 on 61 and on 70 clicks; s209)
  CALM   a calmer last minute than look-alike moments (s173 group, s209: push60 rank 0.24 inside one group)
Never tested together. If his side comes from combining them, the combination should agree with him well above any one of them AND win
the +-7 race as a rule.
DATA   Exness USTECm + US500m ticks (MT5), every 30 s of every 2026 trading day 04:00-16:00 New York, and his 70 clicks. The grid is
       read AS OF each second (the state at second k = the last tick at or before k; races enter at the mid 2 s later), avoiding the
       floored-grid convention s204b flagged.
FEATURES  lead = NASDAQ % move - S&P % move over 60 s (bp); stretch = (price - 5-min EMA50) / 5-min ATR-ish (points / the 5-min range
       average); rsi5 = RSI14 on 5-minute closes - 50; calm = |60-s move| / the hour's median |60-s move|.
RULES  L: trade NASDAQ's way of the lead; P: fade the 5-minute stretch; L+P: only when both point the same way; L+P+C: and the last
       minute calm (below its median); M: a logistic model of all four fitted on HIS 70 sides (leave one sitting out for agreement), then
       trading every moment.
READ   agreement with his side at his clicks; the +-7 race at every moment, Jan-Jun and Jul-Dec separately (break-even 65%).
REGISTERED (2026-12-16, before the run)
  T1 L agrees with him 60-70%, P 55-65%, L+P (where it fires) 65-80% (70%)
  T2 every rule wins 47-53% on both halves; L+P+C included (80%)
  T3 M agrees with him <= 65% leaving a sitting out and wins 47-53% (75%)
RESULT (2026-12-16, logs/his_three_leans.txt) - T1, T2, T3 RIGHT. 70 clicks (race 86%), 350,293 moments.
  Agreement with his side: lead 60% (p 0.12), pullback 57%, both 66% of 38 (p 0.07), both + a calm minute 76% of 17 (p 0.049) - the leans
  stack in the way he trades. As rules every one wins 49.7-50.5% on both halves; a model fitted on his 70 sides agrees 41% leaving a
  sitting out (the base-rate trap of s3; no skill) and wins 50.2 / 50.3% (its surest 5% 50.5%). The combination describes more of his
  choices; it calls none of the market.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_three_leans.txt"
CACHE = ROOT / "strategy_analysis" / "data" / "his_three_leans.parquet"


def asof_grid(mt5, sym, a, n):
    tk = mt5.copy_ticks_range(sym, a.tz_convert("UTC").to_pydatetime(), (a + pd.Timedelta(seconds=n)).tz_convert("UTC").to_pydatetime(),
                              mt5.COPY_TICKS_ALL)
    if tk is None or len(tk) < 1000:
        return None
    ok = (tk["bid"] > 0) & (tk["ask"] > 0)
    tk = tk[ok]
    t = (tk["time_msc"].astype(np.int64) - a.tz_convert("UTC").value // 10**6) / 1000.0
    m = (tk["bid"] + tk["ask"]) / 2
    sec = np.arange(n, dtype=float)
    i = np.searchsorted(t, sec, "right") - 1                      # last tick AT OR BEFORE the second
    g = np.where(i >= 0, m[np.clip(i, 0, None)], np.nan)
    return pd.Series(g).bfill().to_numpy()


def feats(g, sp, ks):
    lead = ((g[ks] - g[ks - 60]) / g[ks] - (sp[ks] - sp[ks - 60]) / sp[ks]) * 1e4
    c5 = g[np.arange(299, len(g), 300)]                             # 5-minute closes
    ema = pd.Series(c5).ewm(span=50, adjust=False).mean().to_numpy()
    d = np.diff(np.r_[c5[0], c5])
    up, dn = pd.Series(np.clip(d, 0, None)).ewm(alpha=1 / 14, adjust=False).mean().to_numpy(), \
        pd.Series(np.clip(-d, 0, None)).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
    rsi = 100 - 100 / (1 + up / np.maximum(dn, 1e-9))
    rng5 = pd.Series(np.abs(d)).rolling(20, min_periods=5).mean().to_numpy()
    j = ks // 300 - 1                                               # last CLOSED 5-minute bar
    ok = j >= 20
    stretch = np.where(ok, (g[ks] - ema[np.clip(j, 0, None)]) / np.maximum(rng5[np.clip(j, 0, None)], 0.5), np.nan)
    rsi5 = np.where(ok, rsi[np.clip(j, 0, None)] - 50, np.nan)
    m60 = np.abs(g[ks] - g[ks - 60])
    a60 = np.abs(np.diff(g[::60]))
    med = pd.Series(a60).rolling(60, min_periods=10).median().to_numpy()
    calm = m60 / np.maximum(med[np.clip(ks // 60 - 1, 0, len(med) - 1)], 0.25)
    return lead, stretch, rsi5, calm


def race(g, k, side):
    e = g[k + 2]
    seg = side * (g[k + 3:k + 603] - e)
    up, dn = np.flatnonzero(seg >= 7), np.flatnonzero(seg <= -7)
    if not len(up) and not len(dn):
        return np.nan
    return float(len(up) > 0 and (not len(dn) or up[0] < dn[0]))


def build(mt5):
    rows = []
    for i, d in enumerate(pd.bdate_range("2026-01-02", "2026-12-14")):
        a = pd.Timestamp(d).tz_localize("America/New_York")
        n = 16 * 3600 + 900
        g = asof_grid(mt5, "USTECm", a, n)
        sp = asof_grid(mt5, "US500m", a, n)
        if g is None or sp is None:
            continue
        ks = np.arange(4 * 3600, n - 605, 30)
        lead, st, rs, calm = feats(g, sp, ks)
        e = g[ks + 2]
        up = np.array([race(g, k, 1) for k in ks])
        rows.append(pd.DataFrame(dict(day=str(d.date()), k=ks, lead=lead, stretch=st, rsi5=rs, calm=calm, up=up)))
        if i % 25 == 0:
            print(f"  {d.date()}", flush=True)
    A = pd.concat(rows, ignore_index=True)
    A.to_parquet(CACHE)
    return A


def main():
    import MetaTrader5 as mt5
    from scipy.stats import binomtest
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from backtest.his_decompose import trades
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    assert mt5.initialize()
    try:
        A = pd.read_parquet(CACHE) if CACHE.exists() else build(mt5)
        X = trades()
        X["utc"] = pd.to_datetime(X.utc)
        X = X[X.utc >= "2026-01-01"].sort_values("utc").reset_index(drop=True)
        ny = X.utc.dt.tz_localize("UTC").dt.tz_convert("America/New_York")
        X["day"] = ny.dt.strftime("%Y-%m-%d")
        X["k"] = (ny - ny.dt.normalize()).dt.total_seconds().astype(int)
        hs = []
        for day, G in X.groupby("day"):
            a = pd.Timestamp(day).tz_localize("America/New_York")
            n = 16 * 3600 + 900 if G.k.max() < 16 * 3600 else int(G.k.max()) + 1200
            g = asof_grid(mt5, "USTECm", a, n)
            sp = asof_grid(mt5, "US500m", a, n)
            if g is None or sp is None:
                continue
            ks = G.k.to_numpy()
            lead, st, rs, calm = feats(g, sp, ks)
            for j, x in enumerate(G.itertuples()):
                hs.append(dict(day=day, s=x.s, lead=lead[j], stretch=st[j], rsi5=rs[j], calm=calm[j], won=race(g, ks[j], x.s)))
    finally:
        mt5.shutdown()
    H = pd.DataFrame(hs).dropna(subset=["lead", "stretch"])
    H["sit"] = (H.day != H.day.shift()).cumsum()
    A = A.dropna(subset=["lead", "stretch", "up"])
    A["half"] = np.where(pd.to_datetime(A.day) < "2026-07-01", "Jan-Jun", "Jul-Dec")
    pr(f"backtest/his_three_leans.py - {len(H)} of his clicks; {len(A):,} moments of 2026 (every 30 s, 04:00-16:00 New York)")
    cmed = A.calm.median()

    def sides(Z):
        L = np.sign(Z.lead)
        P = -np.sign(Z.stretch)
        LP = np.where(L == P, L, 0)
        LPC = np.where((L == P) & (Z.calm < cmed), L, 0)
        return {"L  NASDAQ ahead of the S&P (60 s)": L, "P  fade the 5-minute stretch": P, "L+P both agree": LP, "L+P+C and a calm minute": LPC}
    SH, SA = sides(H), sides(A)
    pr(f"\n  {'rule':<36}{'agrees with HIS side':>24}{'race Jan-Jun':>18}{'race Jul-Dec':>18}")
    res = {}
    for nm in SH:
        h, a_ = SH[nm], SA[nm]
        hk = h != 0
        ag = (h[hk] == H.s[hk]).mean()
        w = {}
        for half in ("Jan-Jun", "Jul-Dec"):
            m = (A.half == half).to_numpy() & (a_ != 0)
            w[half] = np.where(a_[m] > 0, A.up[m], 1 - A.up[m]).mean()
        res[nm] = (ag, w)
        pr(f"  {nm:<36}{ag:>10.0%} of {hk.sum():<3} (p {binomtest(int((h[hk] == H.s[hk]).sum()), int(hk.sum())).pvalue:.3f})"
           f"{w['Jan-Jun']:>10.1%}{'':>8}{w['Jul-Dec']:>10.1%}")
    F = ["lead", "stretch", "rsi5", "calm"]
    y = (H.s > 0).astype(int).to_numpy()
    pred = np.zeros(len(H))
    for g_ in H.sit.unique():
        te = (H.sit == g_).to_numpy()
        sc = StandardScaler().fit(H.loc[~te, F])
        mdl = LogisticRegression(C=0.5, max_iter=2000).fit(sc.transform(H.loc[~te, F]), y[~te])
        pred[te] = mdl.predict(sc.transform(H.loc[te, F]))
    agm = (pred == y).mean()
    sc = StandardScaler().fit(H[F])
    mdl = LogisticRegression(C=0.5, max_iter=2000).fit(sc.transform(H[F]), y)
    p = mdl.predict_proba(sc.transform(A[F]))[:, 1]
    wm = {h: np.where(p[(A.half == h).to_numpy()] >= 0.5, A.up[A.half == h], 1 - A.up[A.half == h]).mean() for h in ("Jan-Jun", "Jul-Dec")}
    top = np.abs(p - 0.5) >= np.quantile(np.abs(p - 0.5), 0.95)
    wt = np.where(p[top] >= 0.5, A.up[top], 1 - A.up[top]).mean()
    pr(f"  {'M  model learned from his 70 sides':<36}{agm:>10.0%} (one sitting out){wm['Jan-Jun']:>10.1%}{'':>8}{wm['Jul-Dec']:>10.1%}"
       f"   (its surest 5%: {wt:.1%})")
    pr(f"     weights (+ = buy): " + ", ".join(f"{f} {c:+.2f}" for f, c in zip(F, mdl.coef_[0])))
    pr(f"  his own race wins at these clicks: {H.won.mean():.0%}")
    pr("\n  PREDICTIONS")
    L, P_, LP = res["L  NASDAQ ahead of the S&P (60 s)"][0], res["P  fade the 5-minute stretch"][0], res["L+P both agree"][0]
    pr(f"   T1 L 60-70%, P 55-65%, L+P 65-80% -> {'RIGHT' if 0.6 <= L <= 0.7 and 0.55 <= P_ <= 0.65 and 0.65 <= LP <= 0.8 else 'WRONG'} "
       f"({L:.0%}, {P_:.0%}, {LP:.0%})")
    ws = [v for r in res.values() for v in r[1].values()]
    pr(f"   T2 every rule 47-53% both halves -> {'RIGHT' if all(0.47 <= w <= 0.53 for w in ws) else 'WRONG'} ({min(ws):.1%} .. {max(ws):.1%})")
    pr(f"   T3 M <= 65% and 47-53% -> {'RIGHT' if agm <= 0.65 and all(0.47 <= v <= 0.53 for v in wm.values()) else 'WRONG'} "
       f"({agm:.0%}; {wm['Jan-Jun']:.1%} / {wm['Jul-Dec']:.1%})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
