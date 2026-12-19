"""Does the next swing give itself away on ANY market? (s224, 2026-12-19)

The user: his edge works on gold / silver too (s223), so look for a market where the next swing's direction is readable, learn
it there, then apply it to NASDAQ.

Same generic, causal feature set for every market, from its own 1-second mid and tick count only (so the markets are compared
fairly): moves over 1 s .. 30 min scaled by the market's own recent 90-s move size X, pace, range position, efficiency, recent
excursions, time of day. Label = the +-X race from k + 2 s (first passage within 600 s), X = median |90-s move| over the past
30 min (causal). Samples every 20 s, 04:30-16:10 New York, 2026. Model = HistGradientBoosting, cross-fitted by alternating
months. Then TRANSFER: a model trained on market A scores NASDAQ.

Markets: NASDAQ (USTECm), S&P, Dow, DAX, Euro Stoxx, dollar index (from push_atlas grids) + gold, silver (built here from MT5,
strategy_analysis/data/push_atlas_metals/, git-ignored). NVDA dropped (CFD trades only in stock hours).

PREDICTIONS (before the run): every market's cross-fitted AUC 0.49-0.52; surest 1% race 48-56%; no transfer to NASDAQ above
0.51. A market 'gives itself away' only if AUC >= 0.53 on BOTH month halves and surest 1% >= 60%.

Usage: python -m backtest.cross_market_reveal [--build]
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ATLAS = ROOT / "strategy_analysis" / "data" / "push_atlas"
METAL = ROOT / "strategy_analysis" / "data" / "push_atlas_metals"
LOG = ROOT / "logs" / "cross_market_reveal.txt"
N = 12 * 3600 + 1200
STEP, H, LAG = 20, 600, 2
HS = (1, 2, 3, 5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 300, 600, 1200, 1800)


def build():
    import MetaTrader5 as mt5
    from backtest.push_atlas_build import pull, asof, counts
    assert mt5.initialize()
    METAL.mkdir(parents=True, exist_ok=True)
    sec = np.arange(1, N + 1, dtype=float)
    for f in sorted(ATLAS.glob("*.npz")):
        out = METAL / f.name
        if out.exists():
            continue
        a = pd.Timestamp(f.stem).tz_localize("America/New_York") + pd.Timedelta(hours=4)
        d = {}
        for s in ("XAUUSDm", "XAGUSDm"):
            z = pull(mt5, s, a)
            if z is None:
                d[f"{s}_mid"] = np.full(N, np.nan)
                d[f"{s}_cnt"] = np.zeros(N, np.float32)
            else:
                d[f"{s}_mid"] = asof(z[0], (z[1] + z[2]) / 2, sec)
                d[f"{s}_cnt"] = counts(z[0], np.ones(len(z[0]), bool), sec)
        np.savez_compressed(out, **d)
        print(f.stem, flush=True)
    mt5.shutdown()


def roll_min_max(m, w):
    from numpy.lib.stride_tricks import sliding_window_view as sw
    v = sw(np.r_[np.full(w - 1, np.nan), m], w)
    return np.nanmin(v, 1), np.nanmax(v, 1)


def day_rows(m, c):
    """Features and labels for one market-day (m = 1-s mid, c = ticks per second)."""
    if np.isnan(m).mean() > 0.2:
        return None
    gap = np.isnan(m)
    m = pd.Series(m).ffill().bfill().to_numpy()
    ks = np.arange(1800, N - H - LAG - 1, STEP)
    ks = ks[~gap[ks - 1800] & ~gap[ks] & ~gap[np.minimum(ks + H, N - 1)]]
    d90 = np.abs(m[90:] - m[:-90])
    d90 = np.r_[np.full(90, np.nan), d90]
    # causal X: median |90-s move| sampled every 15 s over the past 30 min
    X = np.array([np.nanmedian(d90[k - 1800:k + 1:15]) for k in ks])
    ok = X > 0
    ks, X = ks[ok], X[ok]
    F = {}
    for h in HS:
        F[f"mv{h}"] = (m[ks] - m[ks - h]) / X
    cs = np.r_[0, np.cumsum(c)]
    base = (cs[ks] - cs[ks - 1800]) / 1800 + 1e-9
    for h in (10, 30, 60, 300):
        F[f"pace{h}"] = (cs[ks] - cs[ks - h]) / h / base
    dm = np.abs(np.r_[0, np.diff(m)])
    tvs = np.r_[0, np.cumsum(dm)]
    for w in (60, 300, 1800):
        lo, hi = roll_min_max(m, w)
        F[f"pos{w}"] = (m[ks] - lo[ks]) / np.maximum(hi[ks] - lo[ks], 1e-9)
        F[f"rng{w}"] = (hi[ks] - lo[ks]) / X
        if w < 1800:
            F[f"eff{w}"] = (m[ks] - m[ks - w]) / np.maximum(tvs[ks] - tvs[ks - w], 1e-9)
    F["tod"] = ks / 3600.0
    # label: +-X first passage from k + LAG within H
    from numpy.lib.stride_tricks import sliding_window_view as sw
    win = sw(m, H)[ks + LAG + 1]
    rel = win - m[ks + LAG][:, None]
    up = rel >= X[:, None]
    dn = rel <= -X[:, None]
    fu = np.where(up.any(1), up.argmax(1), H)
    fd = np.where(dn.any(1), dn.argmax(1), H)
    y = np.where(fu < fd, 1.0, np.where(fd < fu, 0.0, np.nan))
    df = pd.DataFrame(F)
    df["y"] = y
    df["k"] = ks
    return df


MKTS = {"NASDAQ": ("atlas", "nq"), "S&P": ("atlas", "US500m"), "Dow": ("atlas", "US30m"), "DAX": ("atlas", "DE30m"),
        "EuroStoxx": ("atlas", "STOXX50m"), "Dollar idx": ("atlas", "DXYm"), "Gold": ("metal", "XAUUSDm"),
        "Silver": ("metal", "XAGUSDm")}


def market_rows(name):
    src, key = MKTS[name]
    out = []
    for f in sorted(ATLAS.glob("*.npz")):
        g = (METAL / f.name) if src == "metal" else f
        if not g.exists():
            continue
        z = np.load(g)
        r = day_rows(z[f"{key}_mid"], z[f"{key}_cnt"])
        if r is None:
            continue
        r["day"] = f.stem
        out.append(r)
    d = pd.concat(out, ignore_index=True)
    d = d[np.isfinite(d.y)].replace([np.inf, -np.inf], np.nan)
    d["fold"] = pd.to_datetime(d.day).dt.month % 2
    return d


def auc(y, p):
    from sklearn.metrics import roc_auc_score
    return roc_auc_score(y, p)


def surest(y, p, q=0.01):
    s = np.abs(p - 0.5)
    t = np.quantile(s, 1 - q)
    sel = s >= t
    return float(np.mean((p[sel] > 0.5) == (y[sel] == 1))), int(sel.sum())


def model():
    from sklearn.ensemble import HistGradientBoostingClassifier
    return HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=200,
                                          l2_regularization=1.0, random_state=0)


def main():
    if "--build" in sys.argv:
        build()
    lines = [f"backtest/cross_market_reveal.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC", "",
             "CROSS-FITTED (train odd months -> score even, and back): AUC per half, surest 1% race accuracy, base up-rate"]
    data, fitted = {}, {}
    for name in MKTS:
        d = market_rows(name)
        feats = [c for c in d.columns if c not in ("y", "k", "day", "fold")]
        p = np.full(len(d), np.nan)
        halves = []
        for f in (0, 1):
            tr, te = d.fold != f, d.fold == f
            mdl = model().fit(d.loc[tr, feats], d.loc[tr, "y"])
            p[te.to_numpy()] = mdl.predict_proba(d.loc[te, feats])[:, 1]
            halves.append(auc(d.loc[te, "y"], p[te.to_numpy()]))
        y = d.y.to_numpy()
        s1, n1 = surest(y, p)
        s5, n5 = surest(y, p, 0.05)
        lines.append(f"  {name:11s} n {len(d):7,d} days {d.day.nunique():3d} | AUC {halves[0]:.3f} / {halves[1]:.3f} | "
                     f"surest 1% {s1 * 100:5.1f}% ({n1}) surest 5% {s5 * 100:5.1f}% | up-rate {y.mean() * 100:.1f}%")
        data[name] = d
        fitted[name] = model().fit(d[feats], d.y)
        print(lines[-1], flush=True)
    lines += ["", "TRANSFER: a model fitted on the whole of market A scores NASDAQ (all 2026)"]
    nq = data["NASDAQ"]
    feats = [c for c in nq.columns if c not in ("y", "k", "day", "fold")]
    for name, mdl in fitted.items():
        if name == "NASDAQ":
            continue
        p = mdl.predict_proba(nq[feats])[:, 1]
        s1, n1 = surest(nq.y.to_numpy(), p)
        a = [auc(nq.y[nq.fold == f], p[(nq.fold == f).to_numpy()]) for f in (0, 1)]
        lines.append(f"  {name:11s} -> NASDAQ | AUC {a[0]:.3f} / {a[1]:.3f} | surest 1% {s1 * 100:5.1f}% ({n1})")
        print(lines[-1], flush=True)
    LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
