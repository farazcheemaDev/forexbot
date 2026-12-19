"""s172 - THE OTHER SHAPES: group his remaining clicks by shape, then taken vs skipped inside each group (2026-12-12)

THE USER (2026-12-12): "run the shape grouping". s170 / s171 covered turns (6 of his 60 clicks) and momentum (16); this covers the rest.
SHAPE  of a moment for side s = the price path BEFORE it, lined up to s and scaled by the last hour's range: s x (p(t+o) - p(t)) / range60
  at o = -3600, -1800, -900, -300, -120, -60, -30, -10, -3 s (Exness mid as of each second).
GROUPS  his clicks that are neither momentum (s171) nor turns (s170), k-means with k = 3 (fixed), 50 restarts, seed 172.
MEMBERS  a moment (any side) belongs to group k when its shape is nearest to centre k AND as close as the 90th percentile of his own
  members' distances to that centre. SKIPPED = the same sittings' members (2-20 min from a click, same second of the minute, >= 60 s
  from any click); ALL DAYS = every 37-s moment of the Exness tick days (his sittings out).
OUTCOMES / FEATURES  as backtest/his_turns.py (move at +10 / +90 s, the +-7 race; 12 before-features, Holm within each group).
REGISTERED (2026-12-12, before the run)
  G1 in every group the skipped members win 45-55% of the races                                                  (80%)
  G2 on all days every group wins 47-53%                                                                          (85%)
  G3 no before-feature separates taken from skipped in any group at Holm p < 0.05                                 (75%)
RESULT (2026-12-12, logs/his_shape_groups.txt / .png) - G1, G2, G3 right. His 40 other clicks (60 minus 16 momentum, 6 turns) form
  three shapes (scaled to the hour's range, his way +): (1) flat hour (12 clicks), (2) price stood ~half an hour-range AGAINST him an
  hour ago and came back (16), (3) price stood ~0.7 hour-range HIS way an hour ago, a pullback he trades with the hour (12). His clicks
  won 83% / 100% / 83% of the races; the same shape when he did not take it, in the same sittings, 50.8% / 49.8% / 51.1% (870 / 1,614 /
  825), and on all days 50.2% / 49.4% / 51.1% (68,555 / 103,764 / 49,280). The closest difference before: in groups 1 and 2 his last 40 s
  had moved AGAINST him (median -4.9 / -4.4 points; rank 0.27 / 0.31, Holm 0.08 / 0.11) - the dip-entry habit again. Post-hoc on all
  days (scratch check): group members' race by last-40-s quartile 49.1-51.1% (group 1) and 48.5-50.2% (group 2); the lowest quarter
  beats the rest only on one half of the days in group 1 (52.1% vs 50.0%) - no carry-on.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid
from backtest.his_chart_compare import pull
from backtest.his_turns import PRE, POST
from backtest.his_momentum_taken import mom, holm

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_shape_groups.txt"
PNG = ROOT / "logs" / "his_shape_groups.png"
OFFS = np.array([-3600, -1800, -900, -300, -120, -60, -30, -10, -3])
K = 3
FEATS = ["mom15", "push60", "turn40", "dip3", "mom60", "depth", "range60", "room60", "place60", "pace", "sec", "hour"]


def shape(f):
    if not f or not np.isfinite(f["range60"]) or f["range60"] <= 0:
        return None
    v = f["path"][OFFS + 3600] / f["range60"]
    return v if np.isfinite(v).all() else None


def kmeans(V, k, seed=172, restarts=50, iters=100):
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(restarts):
        C = V[rng.choice(len(V), k, replace=False)]
        for _ in range(iters):
            lab = np.argmin(((V[:, None, :] - C[None]) ** 2).sum(2), 1)
            Cn = np.array([V[lab == j].mean(0) if (lab == j).any() else C[j] for j in range(k)])
            if np.allclose(Cn, C):
                break
            C = Cn
        sse = ((V - C[lab]) ** 2).sum()
        if best is None or sse < best[0]:
            best = (sse, C, lab)
    return best[1], best[2]


def main():
    import MetaTrader5 as mt5
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    X = trades().sort_values("utc", kind="stable").reset_index(drop=True)
    assert mt5.initialize(), mt5.last_error()
    his, ctl = [], []
    try:
        for d, G in X.groupby(X.utc.dt.date):
            cl = [(pd.Timestamp(r.utc), int(r.s)) for r in G.itertuples()]
            for utc, s in cl:
                p = pull(mt5, utc, pre=PRE + 1300, post=POST + 1300)
                if p is None:
                    continue
                sec, g = p
                cnt = np.r_[0, (np.diff(g) != 0).astype(float)]
                z = int(np.searchsorted(sec, 0))
                f = mom(g, z, s, cnt)
                if f is not None and shape(f) is not None:
                    f.update(hour=utc.hour * 60 + utc.minute, sec=utc.second, day=str(d), v=shape(f))
                    his.append(f)
                for k in list(range(-20, -1)) + list(range(2, 21)):
                    c = z + 60 * k
                    tc = utc + pd.Timedelta(seconds=60 * k)
                    if min(abs((tc - u).total_seconds()) for u, _ in cl) < 60:
                        continue
                    for ss in (1, -1):
                        fc = mom(g, c, ss, cnt)
                        if fc is not None and shape(fc) is not None:
                            fc.update(hour=tc.hour * 60 + tc.minute, sec=tc.second, day=str(d), v=shape(fc))
                            ctl.append(fc)
    finally:
        mt5.shutdown()
    H = pd.DataFrame(his)
    Cc = pd.DataFrame(ctl).drop_duplicates(subset=["day", "hour", "sec", "mom15", "mom60"])
    other = H[~H.is_mom & ~H.is_turn].reset_index(drop=True)
    pr(f"backtest/his_shape_groups.py - his clicks with a reading {len(H)}: momentum {int(H.is_mom.sum())}, turns {int(H.is_turn.sum())}, "
       f"other {len(other)} (grouped here)")
    V = np.stack(other.v.to_numpy())
    C, lab = kmeans(V, K)
    dist = np.sqrt(((V - C[lab]) ** 2).sum(1))
    R = np.array([np.quantile(dist[lab == j], 0.9) for j in range(K)])

    def member(vv):
        dd = np.sqrt(((vv[:, None, :] - C[None]) ** 2).sum(2))
        j = np.argmin(dd, 1)
        return np.where(dd[np.arange(len(vv)), j] <= R[j], j, -1)

    Cc["g"] = member(np.stack(Cc.v.to_numpy()))
    # all days
    TK = ticks()
    import backtest.his_rule_search as RR
    M, _ = pd.read_pickle(RR.CACHE)
    key = {str(d)[:10]: d for d in TK}
    AD = {j: [] for j in range(K)}
    for day, G in M.groupby("day"):
        if day not in key:
            continue
        g = grid(TK[key[day]][0], TK[key[day]][1])
        for t in G.t.to_numpy():
            vs, fs = [], []
            for ss in (1, -1):
                f = mom(g, int(t), ss)
                v = shape(f)
                if v is not None:
                    vs.append(v)
                    fs.append(f)
            if vs:
                gm = member(np.stack(vs))
                for j, f in zip(gm, fs):
                    if j >= 0 and f["race"] == f["race"]:
                        AD[j].append(f["race"])
    names = []
    for j in range(K):
        c = C[j]
        names.append("; ".join(f"{o if abs(o) < 60 else o // 60}{'s' if abs(o) < 60 else 'm'} {c[i]:+.2f}" for i, o in enumerate(OFFS)
                               if o in (-3600, -900, -300, -60, -10)))
    ok1, ok2, ok3 = True, True, True
    for j in range(K):
        Tj = other[lab == j]
        Sj = Cc[Cc.g == j]
        rt, rs = Tj.race.dropna(), Sj.race.dropna()
        ad = np.array(AD[j])
        pr(f"\nGROUP {j + 1}: centre (price vs now, in hour-ranges, his way +) {names[j]}")
        pr(f"  his clicks {len(Tj):2d}: race {rt.mean() * 100:5.1f}% of {len(rt)}, +90 s {Tj.mv90.mean():+.2f} | skipped in the same sittings "
           f"{len(Sj):4d}: race {rs.mean() * 100:5.1f}%, +90 s {Sj.mv90.mean():+.2f} | all days {len(ad):6d}: race {ad.mean() * 100:5.1f}%")
        res = []
        for c in FEATS:
            a, b = Tj[c].dropna().to_numpy(float), Sj[c].dropna().to_numpy(float)
            if len(a) >= 4 and len(b) >= 10:
                u = stats.mannwhitneyu(a, b)
                res.append((c, u.statistic / (len(a) * len(b)), u.pvalue))
        if res:
            hb = holm(np.array([r[2] for r in res]))
            top = sorted(zip(res, hb), key=lambda x: x[0][2])[:3]
            pr("  closest differences before: " + "; ".join(f"{c} rank {rk:.2f} p {p:.3f} Holm {h:.2f}" for (c, rk, p), h in top))
            ok3 &= bool((hb >= 0.05).all())
        ok1 &= 0.45 <= rs.mean() <= 0.55 if len(rs) else True
        ok2 &= 0.47 <= ad.mean() <= 0.53 if len(ad) else True
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, K, figsize=(5 * K, 4), sharey=True)
    xs = np.arange(-3600, 301)
    for j, ax in enumerate(axs):
        for Z, col, labn in ((other[lab == j], "#1a6", "his clicks"), (Cc[Cc.g == j], "#555", "skipped, same shape")):
            if not len(Z):
                continue
            P = np.stack(Z.path.to_numpy()) / np.stack(Z.range60.to_numpy())[:, None]
            m = np.nanmean(P, 0)
            se = np.nanstd(P, 0, ddof=1) / np.sqrt(len(P))
            ax.plot(xs / 60, m, color=col, lw=2, label=f"{labn} (n {len(Z)})")
            ax.fill_between(xs / 60, m - 2 * se, m + 2 * se, color=col, alpha=0.15)
        ax.axvline(0, color="k", lw=0.8)
        ax.axhline(0, color="k", lw=0.5)
        ax.set_title(f"group {j + 1}")
        ax.set_xlabel("minutes from the moment")
        ax.legend(fontsize=7, loc="upper left")
    axs[0].set_ylabel("price vs now, in hour-ranges (his way +)")
    fig.suptitle("His other clicks grouped by shape: his clicks vs the same shape when he did not take it", fontsize=10)
    fig.tight_layout()
    fig.savefig(PNG, dpi=120)
    pr("\n  PREDICTIONS")
    pr(f"   G1 skipped members win 45-55% in every group -> {'RIGHT' if ok1 else 'WRONG'}")
    pr(f"   G2 all-days members win 47-53% in every group -> {'RIGHT' if ok2 else 'WRONG'}")
    pr(f"   G3 no feature at Holm < 0.05 in any group -> {'RIGHT' if ok3 else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
