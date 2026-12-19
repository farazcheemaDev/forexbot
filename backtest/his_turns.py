"""s170 - THE TURNS HE TOOK vs THE TURNS HE SKIPPED (2026-12-12)

THE USER (2026-12-12, after s169's average chart - an hour-long pullback against his side that turns his way in the last minutes):
"compare the turns he took vs turns he skipped".
A TURN (fixed before the run) at second t for side s (+1 buy / -1 sell), on the Exness mid as of each second:
  PULLBACK  depth = s x (mean price over [t-60 min, t-20 min] - price at t-5 min) >= 3 points (5 min ago the price stood against s)
  TURN      s x (price(t) - price(t-5 min)) >= 2 points AND s x (price(t) - price(t-40 s)) > 0
TAKEN  his clicks that are turns for his side (all 61 trades from trades(), ticks from MT5 around each). SKIPPED  the same sittings'
  moments (2-20 min from a click, same second of the minute, >= 60 s from any click) that are turns for EITHER side.
OUTCOMES  the move with the turn at +10 s and +90 s, and the +-7 race (600 s).
FEATURES (taken vs skipped)  depth, turn size over 5 min, turn over 40 s, the last-3-s dip, the 15-min and 60-min move, the hour's range,
  distance to the hour's high / low in the turn's direction, the price's place in the hour's range, quote pace (last 60 s vs the 10 min
  before), second of the minute, time of day. Mid-ranks of taken among skipped, Mann-Whitney, Holm.
ALL DAYS  every 37-s moment of the Exness tick days (10:00-19:18 New York, the s152 grid) that is a turn for a side: the race win.
REGISTERED (2026-12-12, before the run)
  T1 the skipped turns win 45-55% of the races and move < 2 points with the turn at +90 s on average             (75%)
  T2 no feature separates taken from skipped turns at Holm p < 0.05                                               (75%)
  T3 turns on all days win 47-53% of the races                                                                     (85%)
RESULT (2026-12-12, logs/his_turns.txt / .png) - T1, T2, T3 right, and a correction to s169's reading: ONLY 6 OF HIS 60 CLICKS ARE
  TURNS by this definition (10%) - the 'pullback, then turn' average shape blended different shapes; it is not his typical entry.
  Those 6 won 6 of 6 (+9.7 at +90 s). The 518 turns he skipped in the same sittings: race 48.3%, -1.66 points at +90 s - they do not
  carry on. Taken vs skipped turns before the moment: 12 features, smallest raw p 0.23 (his turns a little bigger and faster: 5-min
  turn median 19.6 vs 15.1, 40-s 8.1 vs 5.6), Holm 1.00. All days: 40,534 turns, race 49.6%, -0.07 at +90 s.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid, T_END
from backtest.his_chart_compare import pull

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_turns.txt"
PNG = ROOT / "logs" / "his_turns.png"
PRE, POST = 3700, 700


def turn_feats(g, c, s, cnt=None):
    if c - 3600 < 0 or c + 600 >= len(g):
        return None
    w = g[c - 3600:c - 1200]
    if np.isfinite(w).mean() < 0.9 or not np.isfinite(g[[c, c - 300, c - 40, c - 3, c - 900]]).all():
        return None
    L = np.nanmean(w)
    f = dict(depth=s * (L - g[c - 300]), turn5=s * (g[c] - g[c - 300]), turn40=s * (g[c] - g[c - 40]), dip3=s * (g[c] - g[c - 3]),
             mom15=s * (g[c] - g[c - 900]), mom60=s * (g[c] - g[c - 3600]))
    h = g[c - 3600:c + 1]
    hi, lo = np.nanmax(h), np.nanmin(h)
    f["range60"] = hi - lo
    f["room60"] = (hi - g[c]) if s > 0 else (g[c] - lo)
    f["place60"] = s * ((g[c] - lo) / (hi - lo) - 0.5) if hi > lo else 0.0
    if cnt is not None:
        f["pace"] = np.log((cnt[c - 60:c].sum() + 1) / (cnt[c - 660:c - 60].sum() / 10 + 1))
    f["is_turn"] = f["depth"] >= 3 and f["turn5"] >= 2 and f["turn40"] > 0
    seg = s * (g[c + 1:c + 601] - g[c])
    f["mv10"], f["mv90"] = seg[9], seg[89]
    up, dn = np.flatnonzero(seg >= 7), np.flatnonzero(seg <= -7)
    f["race"] = np.nan if not len(up) and not len(dn) else float(len(up) > 0 and (not len(dn) or up[0] < dn[0]))
    f["path"] = s * (g[c - 3600:c + 301] - g[c])
    return f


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
                tk_sec = sec  # 1-s grid; quote pace from the grid's changes
                cnt = np.r_[0, (np.diff(g) != 0).astype(float)]
                z = int(np.searchsorted(sec, 0))
                f = turn_feats(g, z, s, cnt)
                if f is not None:
                    f.update(kind="taken", hour=(utc.hour * 60 + utc.minute), sec=utc.second, day=str(d))
                    rows.append(f)
                for k in list(range(-20, -1)) + list(range(2, 21)):
                    c = z + 60 * k
                    tc = utc + pd.Timedelta(seconds=60 * k)
                    if min(abs((tc - u).total_seconds()) for u, _ in cl) < 60:
                        continue
                    for ss in (1, -1):
                        fc = turn_feats(g, c, ss, cnt)
                        if fc is not None and fc["is_turn"]:
                            fc.update(kind="skipped", hour=(tc.hour * 60 + tc.minute), sec=tc.second, day=str(d))
                            rows.append(fc)
    finally:
        mt5.shutdown()
    D = pd.DataFrame(rows)
    T = D[D.kind == "taken"]
    Tt = T[T.is_turn]
    S = D[D.kind == "skipped"].drop_duplicates(subset=["day", "hour", "sec", "depth"])
    pr(f"backtest/his_turns.py - his clicks with a reading: {len(T)}; of them TURNS for his side: {len(Tt)} ({len(Tt) / len(T) * 100:.0f}%)")
    pr(f"  skipped turns in the same sittings: {len(S)}")
    pr("\nOUTCOMES (move with the turn, points; +-7 race)")
    for nm, Z in (("his clicks, all", T), ("his clicks that are turns", Tt), ("turns he skipped", S)):
        r = Z.race.dropna()
        pr(f"  {nm:<28} n {len(Z):4d}  +10 s {Z.mv10.mean():+5.2f}  +90 s {Z.mv90.mean():+5.2f}  race {r.mean() * 100:5.1f}% of {len(r)}")
    pr("\nTAKEN TURNS vs SKIPPED TURNS - what was different BEFORE (mid-rank of taken among skipped; > 0.5 = larger at his)")
    feats = ["depth", "turn5", "turn40", "dip3", "mom15", "mom60", "range60", "room60", "place60", "pace", "sec", "hour"]
    res = []
    for c in feats:
        a, b = Tt[c].dropna().to_numpy(float), S[c].dropna().to_numpy(float)
        if len(a) >= 5:
            u = stats.mannwhitneyu(a, b)
            res.append((c, u.statistic / (len(a) * len(b)), u.pvalue, np.median(a), np.median(b)))
    ps = np.array([r[2] for r in res])
    hb = np.empty(len(ps))
    run = 0.0
    for r_, i in enumerate(np.argsort(ps)):
        run = max(run, min(1.0, (len(ps) - r_) * ps[i]))
        hb[i] = run
    for (c, rk, p, ma, mb), h in sorted(zip(res, hb), key=lambda x: x[0][2]):
        pr(f"  {c:<9} rank {rk:.2f}  p {p:.3f}  Holm {h:.3f}   median taken {ma:+.2f}  skipped {mb:+.2f}")
    # all days
    TK = ticks()
    import backtest.his_rule_search as R
    M, _ = pd.read_pickle(R.CACHE)
    key = {str(d)[:10]: d for d in TK}
    wins, n, mv = [], 0, []
    for day, G in M.groupby("day"):
        if day not in key:
            continue
        g = grid(TK[key[day]][0], TK[key[day]][1])
        for t in G.t.to_numpy():
            for ss in (1, -1):
                f = turn_feats(g, int(t), ss)
                if f is not None and f["is_turn"]:
                    n += 1
                    mv.append(f["mv90"])
                    if f["race"] == f["race"]:
                        wins.append(f["race"])
    wins = np.array(wins)
    pr(f"\nALL DAYS (Exness, every 37-s moment, his sittings +-20 min out): {n} turns; race win {wins.mean() * 100:.1f}% of {len(wins)}; "
       f"+90 s with the turn {np.mean(mv):+.2f} points")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    x = np.arange(-3600, 301)
    fig, axs = plt.subplots(1, 2, figsize=(15, 5))
    for ax, (lo, hi, div, unit) in zip(axs, ((-3600, 300, 60, "minutes"), (-120, 300, 1, "seconds"))):
        sl = slice(lo + 3600, hi + 3601, 30 if div == 60 else 1)
        for Z, col, lab in ((Tt, "#1a6", f"turns he took (n {len(Tt)})"), (S, "#555", f"turns he skipped (n {len(S)})")):
            P = np.stack(Z.path.to_numpy())[:, sl]
            m = np.nanmean(P, 0)
            se = np.nanstd(P, 0, ddof=1) / np.sqrt(len(P))
            ax.plot(x[sl] / div, m, color=col, lw=2, label=lab)
            ax.fill_between(x[sl] / div, m - 2 * se, m + 2 * se, color=col, alpha=0.15)
        ax.axvline(0, color="k", lw=0.8)
        ax.axhline(0, color="k", lw=0.5)
        ax.set_xlabel(f"{unit} from the moment")
        ax.set_ylabel("points with the turn")
        ax.legend(loc="upper left", fontsize=8)
    axs[0].set_title("1-minute view")
    axs[1].set_title("second view")
    fig.suptitle("Turns he took vs turns he skipped (same sittings; lined up to the turn's side)", fontsize=10)
    fig.tight_layout()
    fig.savefig(PNG, dpi=120)
    r_s = S.race.dropna()
    pr("\n  PREDICTIONS")
    pr(f"   T1 skipped turns win 45-55% and move < 2 at +90 s -> {'RIGHT' if 0.45 <= r_s.mean() <= 0.55 and S.mv90.mean() < 2 else 'WRONG'}")
    pr(f"   T2 no feature at Holm < 0.05 -> {'RIGHT' if (hb >= 0.05).all() else 'WRONG'}")
    pr(f"   T3 turns on all days win 47-53% -> {'RIGHT' if 0.47 <= wins.mean() <= 0.53 else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
