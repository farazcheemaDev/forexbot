"""Which calm trend moments continue and which drift back? (s232, 2026-12-19)

s231: in calm NASDAQ his side goes WITH the 5-30-min move 70% and wins 96%, while calm trend moments in general drift back
slightly (trading with the trend = 48-50%). Here: calm trend moments = X <= 7.0 and the 30-min and 5-min moves agree and the
30-min move >= 1 X (X = median 90-s move, past 30 min). Label = continuation: the +-X race (from k + 2 s, 600 s) won in the
trend's direction. Data: chart_net_inputs.npz (298k moments of 2026, every 30 s).
A) Practitioner 'healthy trend' signs, each in quintiles, continuation % by month half:
   pullback depth (retrace of the 30-min leg from its extreme), pullback speed (last-2-min move against the trend / X),
   impulse vs pullback activity (tick rate of the last 5 min vs the 25 before), smoothness (30-min efficiency), trend
   strength (30-min move / X), distance from the 30-min extreme, 1-min move.
B) All raw chart inputs + those signs in one gradient-boosting model, cross-fitted by month halves: AUC, top-decile
   continuation.
PREDICTIONS (before the run): every quintile 47-52% on both halves; model AUC 0.50-0.52; top decile under 55%.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
LOG = ROOT / "logs" / "trend_continue.txt"


def signs(D):
    b1, s1 = D["b1"], D["s1"]            # b1[:, i, (o, h, l, c, ticks)] relative to now / X ; s1 1-s mid rel / X
    m30, m5 = -b1[:, -30, 0], -b1[:, -5, 0]
    t = np.sign(m30)
    hi30, lo30 = b1[:, -30:, 1].max(1), b1[:, -30:, 2].min(1)
    ext = np.where(t > 0, hi30, -lo30)                       # distance from the leg's extreme (>= 0)
    leg = np.where(t > 0, hi30 - b1[:, -30, 0], b1[:, -30, 0] - lo30)
    cl = b1[:, -30:, 3]
    eff = np.abs(cl[:, -1] - b1[:, -30, 0]) / np.maximum(np.abs(np.diff(np.c_[b1[:, -30, 0], cl], axis=1)).sum(1), 1e-9)
    tk = b1[:, :, 4]
    F = pd.DataFrame(dict(
        depth=ext / np.maximum(leg, 1e-9),
        pb_speed=t * (s1[:, -1] - s1[:, 0]),
        activity=tk[:, -5:].mean(1) / np.maximum(tk[:, -30:-5].mean(1), 1e-9),
        smooth=eff,
        strength=np.abs(m30),
        from_ext=ext,
        mv1=t * (s1[:, -1] - s1[:, -61]),
        m5_al=t * m5,
    ))
    return F, t, m30, m5


def main():
    D = dict(np.load(ROOT / "strategy_analysis" / "data" / "chart_net_inputs.npz"))
    F, t, m30, m5 = signs(D)
    sel = (D["X"] <= 7.0) & (np.sign(m5) == t) & (np.abs(m30) >= 1) & (t != 0)
    y = np.where(t > 0, D["y"] == 1, D["y"] == 0).astype(float)
    F, y, fold = F[sel].reset_index(drop=True), y[sel], D["fold"][sel]
    L = [f"backtest/trend_continue.py; calm trend moments {len(y):,}; continuation {y.mean() * 100:.1f}% "
         f"(half 0 {y[fold == 0].mean() * 100:.1f}%, half 1 {y[fold == 1].mean() * 100:.1f}%)", "",
         "A) CONTINUATION % BY QUINTILE OF EACH SIGN (half 0 / half 1)"]
    for c in F.columns:
        q = pd.qcut(F[c].rank(method="first"), 5, labels=False)
        cells = []
        for b in range(5):
            r = [y[(q == b) & (fold == h)].mean() * 100 for h in (0, 1)]
            cells.append(f"{r[0]:.1f}/{r[1]:.1f}")
        L.append(f"  {c:9s} " + " | ".join(cells))
    # B) model on raw chart + signs
    raw = np.c_[D["s1"][sel][:, ::5], D["b1"][sel].reshape(sel.sum(), -1), D["b5"][sel].reshape(sel.sum(), -1)]
    raw = raw * t[sel][:, None]                       # align prices to the trend's direction
    Xm = np.c_[raw, F.to_numpy(), np.log(D["X"][sel])]
    from backtest.cross_market_reveal import model, auc
    p = np.full(len(y), np.nan)
    a = []
    for f in (0, 1):
        mdl = model().fit(Xm[fold != f], y[fold != f])
        p[fold == f] = mdl.predict_proba(Xm[fold == f])[:, 1]
        a.append(auc(y[fold == f], p[fold == f]))
    top = p >= np.quantile(p, 0.9)
    bot = p <= np.quantile(p, 0.1)
    L += ["", f"B) MODEL (raw chart + signs, cross-fitted): AUC {a[0]:.3f} / {a[1]:.3f} | top decile continues "
              f"{y[top].mean() * 100:.1f}% (half 0 {y[top & (fold == 0)].mean() * 100:.1f}%, half 1 "
              f"{y[top & (fold == 1)].mean() * 100:.1f}%) | bottom decile {y[bot].mean() * 100:.1f}%"]
    LOG.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
