"""Calm markets only: is the next swing readable when NASDAQ is calm, and what is different at his calm clicks? (s229, 2026-12-19)

s228: his edge is strongest in calm markets (96% when the median 90-s move over the past 30 min is <= 7.0 points). If he
reads something in orderly price action, calm moments are where it should show; earlier tests pooled calm and wild.
Data: push_atlas 1-s USTECm grids (mid, spread, tick up / down counts), 2026, moments every 20 s, 04:30-16:10 NY.
Calm = X <= 7.0 (X = median |90-s move| over the past 30 min, causal). Race = +-X first passage from k + 2 s (600 s).
A) Market: HistGradientBoosting on 32 price features + 8 tick-flow / spread features, cross-fitted by alternating months,
   calm moments only (and all moments for comparison): AUC, surest 1% / 5%.
B) His calm clicks vs calm same-sitting moments: each feature aligned to his side, rank of his value (0.5 = ordinary),
   Holm across features; and the calm model's agreement with his side.
PREDICTIONS (before the run): calm AUC 0.50-0.52 (all 0.50-0.51); surest 1% under 56%; no feature survives Holm at his
calm clicks; the model agrees with his side ~50%.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.his_kmeans import feats, align, directional  # noqa: E402
from backtest.his_smt_metals import racex  # noqa: E402
from backtest.cross_market_reveal import model, auc, surest  # noqa: E402

ATLAS = ROOT / "strategy_analysis" / "data" / "push_atlas"
LOG = ROOT / "logs" / "his_calm_compare.txt"
N = 12 * 3600 + 1200
CALM = 7.0


def extra(z, ks):
    up, dn = z["nq_up"].astype(float), z["nq_dn"].astype(float)
    spr = pd.Series(z["nq_spr"].astype(float)).ffill().bfill().to_numpy()
    cu, cd = np.r_[0, np.cumsum(up)], np.r_[0, np.cumsum(dn)]
    E = {}
    for h in (5, 10, 30, 60, 300):
        u, d = cu[ks + 1] - cu[ks + 1 - h], cd[ks + 1] - cd[ks + 1 - h]
        E[f"flow{h}"] = (u - d) / np.maximum(u + d, 1)
    sm = pd.Series(spr).rolling(600, min_periods=60).mean().to_numpy()
    E["spr_now"] = spr[ks] / np.maximum(sm[ks], 1e-9)
    bc, ac = np.r_[0, np.cumsum(z["nq_bidch"])], np.r_[0, np.cumsum(z["nq_askch"])]
    b, a = bc[ks + 1] - bc[ks + 1 - 30], ac[ks + 1] - ac[ks + 1 - 30]
    E["quote_asym30"] = (b - a) / np.maximum(a + b, 1)
    return pd.DataFrame(E)


def day_frame(z, ks):
    m = pd.Series(z["nq_mid"]).ffill().bfill().to_numpy()
    F = pd.concat([feats(m, z["nq_cnt"], ks), extra(z, ks)], axis=1)
    return m, F


DIRN_EXTRA = ["flow5", "flow10", "flow30", "flow60", "flow300", "quote_asym30"]


def main():
    from backtest.his_decompose import trades
    T = trades()
    byday = {}
    for r in T.itertuples():
        byday.setdefault(str(pd.Timestamp(r.d).date()), []).append((int(np.floor(5.5 * 3600 + r.t)) - 1, int(r.s)))
    rows, his = [], []
    for f in sorted(ATLAS.glob("*.npz")):
        z = np.load(f)
        if np.isnan(z["nq_mid"]).mean() > 0.2:
            continue
        ks = np.arange(1800, N - 700, 20)
        m, F = day_frame(z, ks)
        F["y"] = racex(m, ks, np.ones(len(ks)), F.volX.to_numpy())
        F["day"], F["k"] = f.stem, ks
        rows.append(F)
        for k, s in byday.get(f.stem, []):
            if not (1800 <= k < N - 700):
                continue
            sit = np.arange(k - 1200, k + 1201, 15)
            sit = sit[(np.abs(sit - k) >= 60) & (sit >= 1800) & (sit < N - 700)]
            kk = np.r_[k, sit]
            _, G = day_frame(z, kk)
            G = G.reset_index(drop=True)
            Ga = align(G, np.full(len(kk), s))
            for c in DIRN_EXTRA:
                Ga[c] = G[c] * s
            his.append(dict(day=f.stem, k=k, s=s, X=G.volX[0], G=G, Ga=Ga))
    D = pd.concat(rows, ignore_index=True).replace([np.inf, -np.inf], np.nan)
    D = D[np.isfinite(D.y)]
    D["fold"] = pd.to_datetime(D.day).dt.month % 2
    featc = [c for c in D.columns if c not in ("y", "day", "k", "fold", "volX")]
    L = [f"backtest/his_calm_compare.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC", "",
         f"A) NEXT-SWING DIRECTION, cross-fitted by alternating months ({len(featc)} features; race +-X)"]
    calm_models = {}
    for lab, sel in (("ALL moments", D.volX > 0), ("CALM moments (X <= 7.0)", D.volX <= CALM),
                     ("very calm (X <= 5.0)", D.volX <= 5.0)):
        q = D[sel]
        p = np.full(len(q), np.nan)
        a = []
        for fo in (0, 1):
            tr, te = (q.fold != fo).to_numpy(), (q.fold == fo).to_numpy()
            mdl = model().fit(q.loc[tr, featc], q.loc[tr, "y"])
            p[te] = mdl.predict_proba(q.loc[te, featc])[:, 1]
            a.append(auc(q.y[te], p[te]))
            if lab.startswith("CALM"):
                calm_models[fo] = mdl
        s1, n1 = surest(q.y.to_numpy(), p)
        s5, _ = surest(q.y.to_numpy(), p, 0.05)
        L.append(f"  {lab:26s} n {len(q):7,d} | AUC {a[0]:.3f} / {a[1]:.3f} | surest 1% {s1 * 100:5.1f}% ({n1}) | "
                 f"surest 5% {s5 * 100:5.1f}%")
        print(L[-1], flush=True)
    calm = [h for h in his if h["X"] <= CALM]
    L += ["", f"B) HIS CALM CLICKS ({len(calm)} of {len(his)}) vs calm same-sitting moments: rank of his side-aligned value "
          "(0.5 = ordinary), two-sided p, Holm"]
    allc = featc
    res = []
    for c in allc:
        rk = []
        for h in calm:
            v = h["Ga"][c].to_numpy() if c in h["Ga"] else h["G"][c].to_numpy()
            ctl = v[1:][h["G"].volX.to_numpy()[1:] <= CALM]
            ctl = ctl[np.isfinite(ctl)]
            if len(ctl) < 10 or not np.isfinite(v[0]):
                continue
            rk.append((np.sum(ctl < v[0]) + 0.5 * np.sum(ctl == v[0])) / len(ctl))
        if len(rk) < 8:
            continue
        rk = np.array(rk)
        z = (rk.mean() - 0.5) / (np.sqrt(1 / 12) / np.sqrt(len(rk)))
        from math import erf, sqrt
        pv = 2 * (1 - 0.5 * (1 + erf(abs(z) / sqrt(2))))
        res.append((c, rk.mean(), pv, len(rk)))
    res.sort(key=lambda r: r[2])
    mpv = len(res)
    for i, (c, mr, pv, n) in enumerate(res):
        holm = min(1.0, max(pv * (mpv - j) for j, (_, _, pj, _) in enumerate(res[:i + 1])))
        if i < 10:
            L.append(f"  {c:14s} rank {mr:.3f}  p {pv:.4f}  Holm {holm:.3f}  (n {n})")
    agree = []
    for h in calm:
        fo = pd.Timestamp(h["day"]).month % 2
        p = calm_models[fo].predict_proba(h["G"][featc].iloc[[0]])[0, 1]
        agree.append(float((p > 0.5) == (h["s"] > 0)))
    L.append(f"  calm model (trained on the other months) agrees with his side {np.mean(agree) * 100:.0f}% ({len(agree)})")
    LOG.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
