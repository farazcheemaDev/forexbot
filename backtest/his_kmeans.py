"""K-means on his clicks (s225, 2026-12-19; from the r/algotrading thread the user pasted).

His NASDAQ clicks (backtest.his_decompose.trades, ~70) described by the generic causal features of cross_market_reveal.py
(moves 1 s .. 30 min scaled by the recent 90-s move size, pace, range position, efficiency, time of day), computed on the
push_atlas 1-second USTECm grids and ALIGNED to his side (directional features x side, so a cluster is a setup relative to
the side he took). K-means (k 2..5, standardised), each cluster's own +-7 race record, then each cluster as a RULE on every
2026 day: at every 20-s moment and for each side, take that side when the side-aligned features sit within the cluster's
radius (75th percentile of its members' distances to the centroid); score the +-7 race (entry + 2 s, 600 s), by month half.

PREDICTIONS (before the run): clusters split mostly by time of day / volatility and by 'with the move' vs 'against it'
(the eye clusters: pullbacks vs fades); every cluster's own race 80-95% (that is his record); every cluster as a rule
49-52% on both halves; none >= 55% on both.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.cross_market_reveal import ATLAS, N, H, LAG, HS, roll_min_max  # noqa: E402

LOG = ROOT / "logs" / "his_kmeans.txt"
DIRN = None  # set in feats()


def feats(m, c, ks):
    m = pd.Series(m).ffill().bfill().to_numpy()
    d90 = np.r_[np.full(90, np.nan), np.abs(m[90:] - m[:-90])]
    X = np.array([np.nanmedian(d90[max(k - 1800, 0):k + 1:15]) for k in ks])
    F = {}
    for h in HS:
        F[f"mv{h}"] = (m[ks] - m[ks - h]) / X
    cs = np.r_[0, np.cumsum(c)]
    base = (cs[ks] - cs[ks - 1800]) / 1800 + 1e-9
    for h in (10, 30, 60, 300):
        F[f"pace{h}"] = (cs[ks] - cs[ks - h]) / h / base
    tvs = np.r_[0, np.cumsum(np.abs(np.r_[0, np.diff(m)]))]
    for w in (60, 300, 1800):
        lo, hi = roll_min_max(m, w)
        F[f"pos{w}"] = (m[ks] - lo[ks]) / np.maximum(hi[ks] - lo[ks], 1e-9) - 0.5
        F[f"rng{w}"] = (hi[ks] - lo[ks]) / X
        if w < 1800:
            F[f"eff{w}"] = (m[ks] - m[ks - w]) / np.maximum(tvs[ks] - tvs[ks - w], 1e-9)
    F["tod"] = ks / 3600.0
    F["volX"] = X
    return pd.DataFrame(F)


def directional(cols):
    return [c for c in cols if c.startswith(("mv", "pos", "eff"))]


def align(F, s):
    G = F.copy()
    d = directional(G.columns)
    G[d] = G[d].to_numpy() * np.asarray(s, float)[:, None]
    return G


def race(m, ks, s, X=7.0):
    from numpy.lib.stride_tricks import sliding_window_view as sw
    m = pd.Series(m).ffill().bfill().to_numpy()
    ok = ks + LAG + 1 + H <= len(m)
    out = np.full(len(ks), np.nan)
    kk = ks[ok]
    win = sw(m, H)[kk + LAG + 1]
    rel = (win - m[kk + LAG][:, None]) * np.asarray(s, float)[ok][:, None]
    up, dn = rel >= X, rel <= -X
    fu = np.where(up.any(1), up.argmax(1), H)
    fd = np.where(dn.any(1), dn.argmax(1), H)
    out[ok] = np.where(fu < fd, 1.0, np.where(fd < fu, 0.0, np.nan))
    return out


def main():
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score
    from backtest.his_decompose import trades
    T = trades()
    rows = []
    for r in T.itertuples():
        day = str(pd.Timestamp(r.d).date())
        f = ATLAS / f"{day}.npz"
        if not f.exists():
            continue
        z = np.load(f)
        k = int(np.floor(5.5 * 3600 + r.t)) - 1
        if not (1800 <= k < N - H - LAG - 2):
            continue
        F = feats(z["nq_mid"], z["nq_cnt"], np.array([k]))
        F = align(F, [r.s])
        F["won"] = race(z["nq_mid"], np.array([k]), np.array([r.s]))[0]
        F["day"], F["side"] = day, r.s
        rows.append(F)
    C = pd.concat(rows, ignore_index=True)
    cols = [c for c in C.columns if c not in ("won", "day", "side", "volX")]
    mu, sd = C[cols].mean(), C[cols].std().replace(0, 1)
    Z = ((C[cols] - mu) / sd).fillna(0).to_numpy()
    lines = [f"backtest/his_kmeans.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; {len(C)} clicks on the 1-s grids, "
             f"his +-7 race {np.nanmean(C.won) * 100:.0f}%", ""]
    fits = {}
    for k in (2, 3, 4, 5):
        km = KMeans(k, n_init=50, random_state=0).fit(Z)
        sil = silhouette_score(Z, km.labels_)
        fits[k] = km
        lines.append(f"k={k}: silhouette {sil:.3f} (0 = no real clusters, > 0.25 = some structure), sizes "
                     f"{np.bincount(km.labels_).tolist()}")
    # describe and test every k
    days = sorted(p.stem for p in ATLAS.glob("*.npz"))
    grids = {}
    for d in days:
        z = np.load(ATLAS / f"{d}.npz")
        if np.isnan(z["nq_mid"]).mean() > 0.2:
            continue
        ks = np.arange(1800, N - H - LAG - 2, 20)
        F = feats(z["nq_mid"], z["nq_cnt"], ks)
        grids[d] = (ks, F, race(z["nq_mid"], ks, np.ones(len(ks))), race(z["nq_mid"], ks, -np.ones(len(ks))))
    show = ["mv10", "mv60", "mv300", "mv1800", "pos300", "eff60", "pace60", "rng300", "tod"]
    for k, km in fits.items():
        lines += ["", f"=== k = {k}"]
        dist = np.linalg.norm(Z - km.cluster_centers_[km.labels_], axis=1)
        for j in range(k):
            mem = km.labels_ == j
            rad = np.quantile(dist[mem], 0.75)
            cen = pd.Series(km.cluster_centers_[j] * sd.to_numpy() + mu.to_numpy(), index=cols)
            desc = " ".join(f"{c} {cen[c]:+.2f}" for c in show)
            sells = (C.side[mem] < 0).mean()
            res = {0: [], 1: []}
            for d, (ks, F, rup, rdn) in grids.items():
                half = pd.Timestamp(d).month % 2
                for s, rr in ((1, rup), (-1, rdn)):
                    G = align(F, np.full(len(ks), s))
                    zz = ((G[cols] - mu) / sd).fillna(0).to_numpy()
                    inn = np.linalg.norm(zz - km.cluster_centers_[j], axis=1) <= rad
                    v = rr[inn]
                    res[half] += list(v[np.isfinite(v)])
            a, b = (np.mean(res[h]) * 100 if res[h] else np.nan for h in (0, 1))
            lines.append(f"  cluster {j}: {mem.sum():2d} clicks, sells {sells * 100:3.0f}%, his race "
                         f"{np.nanmean(C.won[mem]) * 100:3.0f}% | as a rule: {a:5.1f}% ({len(res[0]):,}) / {b:5.1f}% "
                         f"({len(res[1]):,})")
            lines.append(f"      centre (side-aligned): {desc}")
        print("\n".join(lines[-2 * k - 1:]), flush=True)
    LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:7]))


if __name__ == "__main__":
    main()
