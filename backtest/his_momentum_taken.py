"""s171 - HIS MOMENTUM TRADES: the ones he took vs the ones he skipped (2026-12-12)

THE USER (2026-12-12): "compare his momentum trades taken vs skipped too" (after s170 did it for turns).
A MOMENTUM MOMENT (fixed before the run) at second t for side s: s x (price(t) - price(t-15 min)) >= 5 points AND
  s x (price(t) - price(t-60 s)) > 0 (the 15-minute push is still going). Exness mid as of each second.
TAKEN  his clicks that are momentum moments for his side (61 trades, ticks from MT5). SKIPPED  the same sittings' moments (2-20 min
  from a click, same second of the minute, >= 60 s from any click) that are momentum moments (either side).
OUTCOMES, FEATURES, ALL DAYS  as backtest/his_turns.py (the same functions), plus the push's size and its last minute.
REGISTERED (2026-12-12, before the run)
  K1 the skipped momentum moments win 45-55% of the races and move < 2 points their way at +90 s                 (75%)
  K2 no feature separates taken from skipped at Holm p < 0.05                                                     (75%)
  K3 momentum moments on all days win 47-53%                                                                       (85%)
RESULT (2026-12-12, logs/his_momentum_taken.txt / .png) - K1, K2, K3 right. 16 of his 60 clicks are momentum trades (27%); they won
  15 of 16 races (+1.6 at 10 s, +1.75 at 90 s). The 1,106 momentum moments he skipped in the same sittings: 50.2%, -0.25 at 90 s.
  Before the moment, 12 features: only the last minute's push leans (his median +12.9 vs +6.5 points, rank 0.64, raw p 0.063, Holm
  0.76). Post-hoc check of that lean on all days (the same loop): momentum race win by last-minute push 0-6.5 / 6.5-12.9 / 12.9-20 /
  20+ points = 49.2% / 50.0% / 50.1% / 47.9% - a bigger push does not carry on. All days: 78,058 momentum moments, 49.4%.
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
from backtest.his_turns import turn_feats, PRE, POST

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_momentum_taken.txt"
PNG = ROOT / "logs" / "his_momentum_taken.png"


def mom(g, c, s, cnt=None):
    f = turn_feats(g, c, s, cnt)
    if f is None:
        return None
    f["push60"] = s * (g[c] - g[c - 60])
    f["is_mom"] = f["mom15"] >= 5 and f["push60"] > 0
    return f


def holm(ps):
    out = np.empty(len(ps))
    run = 0.0
    for r, i in enumerate(np.argsort(ps)):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        out[i] = run
    return out


def main():
    import MetaTrader5 as mt5
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    X = trades().sort_values("utc", kind="stable").reset_index(drop=True)
    assert mt5.initialize(), mt5.last_error()
    rows = []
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
                if f is not None:
                    f.update(kind="taken", hour=utc.hour * 60 + utc.minute, sec=utc.second, day=str(d))
                    rows.append(f)
                for k in list(range(-20, -1)) + list(range(2, 21)):
                    c = z + 60 * k
                    tc = utc + pd.Timedelta(seconds=60 * k)
                    if min(abs((tc - u).total_seconds()) for u, _ in cl) < 60:
                        continue
                    for ss in (1, -1):
                        fc = mom(g, c, ss, cnt)
                        if fc is not None and fc["is_mom"]:
                            fc.update(kind="skipped", hour=tc.hour * 60 + tc.minute, sec=tc.second, day=str(d))
                            rows.append(fc)
    finally:
        mt5.shutdown()
    D = pd.DataFrame(rows)
    T = D[D.kind == "taken"]
    Tm = T[T.is_mom]
    S = D[D.kind == "skipped"].drop_duplicates(subset=["day", "hour", "sec", "mom15"])
    pr(f"backtest/his_momentum_taken.py - his clicks with a reading: {len(T)}; MOMENTUM trades (his side = the push): {len(Tm)} "
       f"({len(Tm) / len(T) * 100:.0f}%)")
    pr(f"  skipped momentum moments in the same sittings: {len(S)}")
    pr("\nOUTCOMES (move with the push, points; +-7 race)")
    for nm, Z in (("his momentum trades", Tm), ("momentum he skipped", S)):
        r = Z.race.dropna()
        pr(f"  {nm:<24} n {len(Z):4d}  +10 s {Z.mv10.mean():+5.2f}  +90 s {Z.mv90.mean():+5.2f}  race {r.mean() * 100:5.1f}% of {len(r)}")
    pr("\nTAKEN vs SKIPPED - BEFORE the moment (mid-rank of taken among skipped; > 0.5 = larger at his)")
    feats = ["mom15", "push60", "turn40", "dip3", "mom60", "depth", "range60", "room60", "place60", "pace", "sec", "hour"]
    res = []
    for c in feats:
        a, b = Tm[c].dropna().to_numpy(float), S[c].dropna().to_numpy(float)
        if len(a) >= 5:
            u = stats.mannwhitneyu(a, b)
            res.append((c, u.statistic / (len(a) * len(b)), u.pvalue, np.median(a), np.median(b)))
    hb = holm(np.array([r[2] for r in res]))
    for (c, rk, p, ma, mb), h in sorted(zip(res, hb), key=lambda x: x[0][2]):
        pr(f"  {c:<9} rank {rk:.2f}  p {p:.3f}  Holm {h:.3f}   median taken {ma:+.2f}  skipped {mb:+.2f}")
    TK = ticks()
    import backtest.his_rule_search as R
    M, _ = pd.read_pickle(R.CACHE)
    key = {str(d)[:10]: d for d in TK}
    wins, mv = [], []
    for day, G in M.groupby("day"):
        if day not in key:
            continue
        g = grid(TK[key[day]][0], TK[key[day]][1])
        for t in G.t.to_numpy():
            for ss in (1, -1):
                f = mom(g, int(t), ss)
                if f is not None and f["is_mom"]:
                    mv.append(f["mv90"])
                    if f["race"] == f["race"]:
                        wins.append(f["race"])
    wins = np.array(wins)
    pr(f"\nALL DAYS (Exness, every 37-s moment, his sittings out): {len(mv)} momentum moments; race win {wins.mean() * 100:.1f}% "
       f"of {len(wins)}; +90 s with the push {np.mean(mv):+.2f} points")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    x = np.arange(-3600, 301)
    fig, axs = plt.subplots(1, 2, figsize=(15, 5))
    for ax, (lo, hi, div, unit) in zip(axs, ((-3600, 300, 60, "minutes"), (-120, 300, 1, "seconds"))):
        sl = slice(lo + 3600, hi + 3601, 30 if div == 60 else 1)
        for Z, col, lab in ((Tm, "#1a6", f"momentum he took (n {len(Tm)})"), (S, "#555", f"momentum he skipped (n {len(S)})")):
            P = np.stack(Z.path.to_numpy())[:, sl]
            m = np.nanmean(P, 0)
            se = np.nanstd(P, 0, ddof=1) / np.sqrt(len(P))
            ax.plot(x[sl] / div, m, color=col, lw=2, label=lab)
            ax.fill_between(x[sl] / div, m - 2 * se, m + 2 * se, color=col, alpha=0.15)
        ax.axvline(0, color="k", lw=0.8)
        ax.axhline(0, color="k", lw=0.5)
        ax.set_xlabel(f"{unit} from the moment")
        ax.set_ylabel("points with the push")
        ax.legend(loc="upper left", fontsize=8)
    axs[0].set_title("1-minute view")
    axs[1].set_title("second view")
    fig.suptitle("Momentum moments he took vs the ones he skipped (same sittings; lined up to the push)", fontsize=10)
    fig.tight_layout()
    fig.savefig(PNG, dpi=120)
    r_s = S.race.dropna()
    pr("\n  PREDICTIONS")
    pr(f"   K1 skipped win 45-55% and move < 2 at +90 s -> {'RIGHT' if 0.45 <= r_s.mean() <= 0.55 and S.mv90.mean() < 2 else 'WRONG'}")
    pr(f"   K2 no feature at Holm < 0.05 -> {'RIGHT' if (hb >= 0.05).all() else 'WRONG'}")
    pr(f"   K3 all days win 47-53% -> {'RIGHT' if 0.47 <= wins.mean() <= 0.53 else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
