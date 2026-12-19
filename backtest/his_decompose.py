"""Where does his money come from - DIRECTION or RISK MANAGEMENT? Only his own trades (his_strategy s129, 2026-12-10).

The user: "only on his data find patterns or see how he predicts directions or is it some good risk management with controls".

DATA (on disk, nothing bought): his 59 NASDAQ trades = 46 from the first statement (his_tape.entries) + 13 scored since
(logs/his_new_trades.csv, two accounts, each on its own verified clock) - entry AND exit second, side, price, lots where known.
Exness USTECm ticks with the real spread around every one (ustec_tick_days.pkl to 09-14, fresh/ustec_tick_days_fresh.pkl after).

WHAT IS MEASURED
  A DIRECTION  - after his click, how far does the market (Exness mid) move his way at 5 s .. 30 min, and does it win the
                 +-K race (K 3..20)? Control: the SAME side at 30 random other seconds of the same sitting (+-20 min,
                 not within 60 s of the click). Timing skill = his figure minus the control's.
  B EXITS      - his banked points vs what simple, mechanical exits would have banked from the SAME entries on the market:
                 fixed holds (30 s .. 10 min), symmetric brackets (+-7, +-10), +7 with no stop (his shape), and the market's
                 move over HIS hold. If simple exits from his entries earn what he earns, the money is the entry (direction);
                 if his exits beat them, management adds. Capture = banked / best point reached during his hold.
  C LOSS CONTROL - the worst point against him during each hold (MAE), hold time of winners vs losers, what he did when
                 the market went 7+ against him.
  D SIZING     - lots vs outcome; lots after a win vs after a loss (statement + second account: lots known).
  E PATTERNS   - outcome by side, NY hour, first trade of a sitting vs later, minutes since his previous trade, after a
                 losing race, weekday; Holm over all of E.

PREDICTIONS (written before the first run):
  P1 Direction carries the money: the market's move his way at 2 min is >= 70% of his mean banked points, and a +-7
     bracket from his entries earns >= 70% of what he banks.
  P2 His exits add little: his banked is within +-2 points of the best simple exit from the same entries.
  P3 Loss control: his MAE before exit is small (median <= 3 points) - he is rarely under water, because the entry is right,
     not because he cuts fast.
  P4 Sizing carries no information (|rank corr lots vs race / banked| < 0.2, p > 0.2).
  P5 No pattern in E survives Holm.

RESULT (2026-12-10, logs/his_decompose.txt; 52 of 59 trades have ticks):
  DIRECTION is the source. The market moves his way +1.5 / +2.6 / +5.7 / +7.0 points at 5 / 15 / 30 / 60 s (85% his way at
  60 s) against ~0 for the same side elsewhere in the sitting (t +4.7); the lead is gone by 5 min (+1.2, t 1.4) and 10 min.
  Race +-7 84% vs 55%, +-10 86% vs 57%, +-20 75% vs 59%.
  EXITS add nothing beyond simple ones: a +-15 bracket from his entries earns +9.23, he banks +9.18 (a +-10 bracket +7.31).
  His one management skill is the HOLD TIME: median 70 s, i.e. he leaves where his edge peaks (60 s); held 2-10 min the
  same entries average less and carry -114..-160 point tails.
  LOSS CONTROL is his weak point: no stop; 8 of 52 trades went 7+ against him, he sat through them (6 still won); his
  2 losers were held 24 min median (-31.75 on 09-14). Sizing carries no information (rank corr -0.08..+0.11).
  Patterns: sells won the race 96% vs buys 71% (p 0.02, Holm 0.21); nothing survives Holm.
  Predictions: P1 half right (a +-7 bracket earns 53% of his banked, +-15 100%); P2 right; P3 wrong by a hair (median MAE
  3.37); P4, P5 right.
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_decompose.txt"
HOR = (5, 15, 30, 60, 120, 300, 600, 1800)
KS = (3, 5, 7, 10, 15, 20)
RACE_W = 600
CTRL_N, CTRL_W = 30, 1200


def trades() -> pd.DataFrame:
    import backtest.his_tape as TP
    x = TP.entries()
    banked = np.where(x.side.str.upper() == "BUY", x.close_price - x.open_price, x.open_price - x.close_price)
    hold = (pd.to_datetime(x.close_time) - pd.to_datetime(x.open_time)).dt.total_seconds()
    a = pd.DataFrame({"d": x.d.to_numpy(), "t": x.t.to_numpy(), "s": x.s.to_numpy(), "banked": banked, "hold": hold.to_numpy(),
                      "lots": x.lots.to_numpy(), "acct": "main", "src": "statement", "utc": x.utc.to_numpy()})
    n = pd.read_csv(ROOT / "logs" / "his_new_trades.csv")
    n["clock"] = n["clock"].fillna(5)
    lots2 = {}
    p2 = ROOT / "strategy_analysis" / "his_statement_2026-12_account2_trades.csv"
    if p2.exists():
        z = pd.read_csv(p2)
        for r in z.itertuples():
            if r.symbol.startswith("NASDAQ"):
                lots2[(pd.to_datetime(r.open_time, dayfirst=True).strftime("%Y-%m-%d"), r.open_time[11:])] = r.lots
    rows = []
    for r in n.itertuples():
        et = pd.Timestamp(f"{r.date} {r.ny_time}")
        o, c = pd.Timestamp(f"{r.date} {r.open}"), pd.Timestamp(f"{r.date} {r.close}")
        if c < o:
            c += pd.Timedelta(days=1)
        lk = lots2.get((r.date, r.open))
        # New York date and time FROM the UTC instant (fixed 2026-12-12, independent audit): the statement date + ny_time put a
        # trade whose statement clock had passed midnight on the NEXT New York day (2026-10-15 14:01-14:04 filed as 10-16)
        et = (o - pd.Timedelta(hours=float(r.clock))).tz_localize("UTC").tz_convert("America/New_York").tz_localize(None)
        rows.append(dict(d=et.normalize(), t=(et - et.normalize() - pd.Timedelta(hours=9, minutes=30)).total_seconds(),
                         s=1 if r.side == "BUY" else -1, banked=float(r.banked), hold=(c - o).total_seconds(),
                         lots=lk if lk is not None else np.nan, acct="second" if lk is not None else "main", src="new",
                         utc=o - pd.Timedelta(hours=float(r.clock))))
    return pd.concat([a, pd.DataFrame(rows)], ignore_index=True).sort_values("utc", kind="stable").reset_index(drop=True)


def ticks():
    old = pickle.loads((DATA / "ustec_tick_days.pkl").read_bytes())
    fresh = pickle.loads((DATA / "fresh" / "ustec_tick_days_fresh.pkl").read_bytes())
    c = {k: v for k, v in fresh.items() if v is not None}
    c.update({k: v for k, v in old.items() if v is not None})
    # 2026-12-16 (bug-hunt agent): 18 of 70 clicks (pre-market + December) were outside both caches. With HIS_TICKS_EXT=1 every click
    # day is read from ustec_tick_days_ext.pkl (MT5, 04:00-20:00 New York, ts in seconds from 09:30 - negative before the open; identical
    # to the old caches where both exist). Default off, so every published log reproduces.
    import os
    ext = DATA / "ustec_tick_days_ext.pkl"
    if os.environ.get("HIS_TICKS_EXT") == "1" and ext.exists():
        c.update(pickle.loads(ext.read_bytes()))
    return c


def mid_path(ts, mid, t, s, w):
    """(seconds after t, mid moved his way) over (t, t+w]; None if not covered."""
    i = np.searchsorted(ts, t, "right") - 1
    if i < 0 or ts[-1] < t + min(w, 120):
        return None
    j = np.searchsorted(ts, t + w, "right")
    return ts[i + 1:j] - t, s * (mid[i + 1:j] - mid[i])


def at(tt, p, h):
    k = np.searchsorted(tt, h, "right") - 1
    return float(p[k]) if k >= 0 else 0.0


def race(tt, p, k, w=RACE_W):
    m = tt <= w
    up, dn = np.flatnonzero(p[m] >= k), np.flatnonzero(p[m] <= -k)
    if not len(up) and not len(dn):
        return np.nan
    return 1.0 if len(up) and (not len(dn) or up[0] < dn[0]) else 0.0


def bracket(tt, p, tgt, stop, w=1800):
    m = tt <= w
    pp = p[m]
    up = np.flatnonzero(pp >= tgt)
    dn = np.flatnonzero(pp <= -stop) if stop else np.array([], int)
    if len(up) and (not len(dn) or up[0] < dn[0]):
        return float(tgt)
    if len(dn):
        return float(-stop)
    return float(pp[-1]) if len(pp) else 0.0


def holm(ps):
    ps = np.asarray(ps, float)
    o = np.argsort(ps)
    adj = np.empty_like(ps)
    run = 0.0
    for r, i in enumerate(o):
        run = max(run, (len(ps) - r) * ps[i])
        adj[i] = min(1.0, run)
    return adj


def main():
    out = []
    pr = lambda *a: (print(*a), out.append(" ".join(str(x) for x in a)))
    rng = np.random.default_rng(129)
    X = trades()
    C = ticks()
    feats, ctl = [], []
    for r in X.itertuples():
        v = C.get(r.d)
        if v is None:
            continue
        ts, mid, spr = v[:3]
        pth = mid_path(ts, mid, r.t, r.s, 1800)
        if pth is None:
            continue
        tt, p = pth
        f = dict(i=r.Index)
        for h in HOR:
            f[f"m{h}"] = at(tt, p, h)
        for k in KS:
            f[f"r{k}"] = race(tt, p, k)
        hold = max(r.hold, 1.0)
        inh = tt <= hold
        f["mfe_hold"] = float(p[inh].max()) if inh.any() else 0.0
        f["mae_hold"] = float(-min(0.0, p[inh].min())) if inh.any() else 0.0
        f["mkt_hold"] = at(tt, p, hold)
        f["mfe10"] = float(p[tt <= 600].max())
        f["mae10"] = float(-min(0.0, p[tt <= 600].min()))
        for name, (tg, st) in {"b7": (7, 7), "b10": (10, 10), "t7ns": (7, None), "b7s15": (7, 15), "b15": (15, 15)}.items():
            f[name] = bracket(tt, p, tg, st)
        sp = float(spr[np.searchsorted(ts, r.t, "right") - 1])
        f["spread"] = sp
        feats.append(f)
        for o in rng.uniform(-CTRL_W, CTRL_W, CTRL_N * 2):
            if abs(o) < 60:
                continue
            q = mid_path(ts, mid, r.t + o, r.s, 1800)
            if q is None:
                continue
            g = dict(i=r.Index)
            for h in HOR:
                g[f"m{h}"] = at(*q, h)
            for k in KS:
                g[f"r{k}"] = race(*q, k)
            for name, (tg, st) in {"b7": (7, 7), "b10": (10, 10), "t7ns": (7, None)}.items():
                g[name] = bracket(*q, tg, st)
            ctl.append(g)
            if sum(1 for c in ctl if c["i"] == r.Index) >= CTRL_N:
                break
    F = pd.DataFrame(feats).set_index("i").join(X)
    G = pd.DataFrame(ctl)
    n = len(F)
    pr(f"his NASDAQ trades with ticks: {n} of {len(X)} ({(F.src == 'statement').sum()} statement, {(F.src == 'new').sum()} new); "
       f"{len(G)} same-sitting control moments, same side")
    pr(f"his banked points: mean {F.banked.mean():+.2f}, median {F.banked.median():+.2f}, won {np.mean(F.banked > 0) * 100:.0f}% of trades; "
       f"median hold {F.hold.median():.0f} s; spread at entry median {F.spread.median():.2f}")

    pr("\nA. DIRECTION - the market (Exness mid) his way after the click, vs the same side at other moments of his sitting")
    pr("   horizon   his mean   his-way share   control mean  control share   difference (t, day-clustered)")
    for h in HOR:
        a, c = F[f"m{h}"], G[f"m{h}"]
        cm = G.groupby("i")[f"m{h}"].mean().reindex(F.index)
        dd = (a - cm).groupby(F.d).mean()
        t = dd.mean() / (dd.std(ddof=1) / np.sqrt(len(dd)))
        pr(f"   {h:>5} s   {a.mean():+7.2f}    {np.mean(a > 0) * 100:5.0f}%        {c.mean():+7.2f}      {np.mean(c > 0) * 100:5.0f}%       {a.mean() - c.mean():+6.2f}  (t {t:+.1f})")
    pr("   race (+K before -K within 10 min):")
    for k in KS:
        a, c = F[f"r{k}"].dropna(), G[f"r{k}"].dropna()
        b = stats.binomtest(int(a.sum()), len(a), max(c.mean(), 1e-9)).pvalue
        pr(f"     +-{k:<3} his {a.mean() * 100:5.1f}% of {len(a)}   control {c.mean() * 100:5.1f}%   p {b:.2g}")

    pr("\nB. EXITS - his banked vs simple exits from the SAME entries (points on the Exness mid; his banked is on his broker)")
    rows = [("his actual exit", F.banked), ("market over HIS hold", F.mkt_hold)]
    rows += [(f"hold {h} s, then out", F[f"m{h}"]) for h in (30, 60, 120, 300, 600)]
    rows += [("+-7 bracket", F.b7), ("+-10 bracket", F.b10), ("+-15 bracket", F.b15), ("+7 / stop -15", F.b7s15), ("+7, no stop (30 min cap)", F.t7ns)]
    for name, v in rows:
        pr(f"   {name:<26} mean {v.mean():+6.2f}   median {v.median():+6.2f}   won {np.mean(v > 0) * 100:4.0f}%   worst {v.min():+7.2f}")
    pr("   the same mechanical exits from the CONTROL moments (no timing skill):")
    for name in ("b7", "b10", "t7ns"):
        pr(f"   {name:<26} mean {G[name].mean():+6.2f}   won {np.mean(G[name] > 0) * 100:4.0f}%   worst {G[name].min():+7.2f}")
    cap = F.banked / F.mfe_hold.where(F.mfe_hold > 0.5)
    pr(f"   capture: banked / best point during his hold - median {cap.median():.2f}; he exits within 1 point of the hold's best "
       f"{np.mean((F.mfe_hold - F.mkt_hold) <= 1) * 100:.0f}% of the time")
    pr(f"   left on the table: best point in the 10 min after entry minus banked - median {(F.mfe10 - F.banked).median():+.2f}")

    pr("\nC. LOSS CONTROL")
    pr(f"   worst point against him during his hold (MAE): median {F.mae_hold.median():.2f}, 75th pct {F.mae_hold.quantile(.75):.2f}, "
       f"max {F.mae_hold.max():.2f}; under water by 7+ in {np.sum(F.mae_hold >= 7)} of {n} trades")
    pr(f"   same in the 10 min after entry (if he had held): median {F.mae10.median():.2f}, 7+ against in {np.sum(F.mae10 >= 7)} of {n}")
    w, l = F[F.banked > 0], F[F.banked <= 0]
    pr(f"   winners {len(w)}: median hold {w.hold.median():.0f} s, median banked {w.banked.median():+.2f} | "
       f"losers {len(l)}: median hold {l.hold.median():.0f} s, median banked {l.banked.median():+.2f}, sum {l.banked.sum():+.2f}")
    for r in F[F.mae_hold >= 7].itertuples():
        pr(f"     7+ against: {str(r.utc)[:19]} {'BUY ' if r.s > 0 else 'SELL'} MAE {r.mae_hold:5.1f} held {r.hold:5.0f} s banked {r.banked:+6.2f}")

    pr("\nD. SIZING (trades with known lots)")
    S = F.dropna(subset=["lots"]).copy()
    S["rel"] = S.lots / S.groupby("acct").lots.transform("median")
    for col in ("r7", "banked", "m120"):
        rho, p = stats.spearmanr(S.rel, S[col], nan_policy="omit")
        pr(f"   relative lots vs {col:<7} rank corr {rho:+.2f} (p {p:.2f}, n {len(S)})")
    S["prev_win"] = (S.banked.shift(1) > 0)
    a, b = S[S.prev_win].rel, S[~S.prev_win].rel
    pr(f"   relative size after a winning trade {a.median():.2f} (n {len(a)}), after a losing one {b.median():.2f} (n {len(b)})")
    big = S[S.rel > 1.2]
    pr(f"   his bigger-than-usual trades (n {len(big)}): race +-7 {big.r7.mean() * 100:.0f}%, banked mean {big.banked.mean():+.2f}; "
       f"usual or smaller: {S[S.rel <= 1.2].r7.mean() * 100:.0f}%, {S[S.rel <= 1.2].banked.mean():+.2f}")

    pr("\nE. PATTERNS IN HIS RECORD (race +-7 won; each split vs the rest, Fisher exact; Holm over the whole section)")
    F = F.sort_values("utc", kind="stable")
    F["gap_min"] = F.utc.diff().dt.total_seconds() / 60
    F["first"] = F.gap_min.isna() | (F.gap_min > 60)
    F["ny_hour"] = (F.t // 3600 + 9.5).astype(int)
    F["prev_lost"] = F.r7.shift(1) == 0
    F["flip"] = (F.s != F.s.shift(1)) & ~F["first"]
    F["wd"] = pd.to_datetime(F.d).dt.dayofweek
    splits = {"BUY": F.s > 0, "first trade of a sitting": F["first"], "within 5 min of his previous trade": F.gap_min <= 5,
              "opposite side to his previous trade (same sitting)": F["flip"], "after a lost race": F.prev_lost,
              "before 10:00 NY (incl. pre-market)": F.t < 1800, "10:00-12:00 NY": (F.t >= 1800) & (F.t < 9000),
              "after 12:00 NY": F.t >= 9000, "Monday/Tuesday": F.wd <= 1, "second account": F.acct == "second",
              "since 2026-07": F.utc >= pd.Timestamp("2026-07-01")}
    ps, lines = [], []
    for name, m in splits.items():
        m = m.fillna(False).astype(bool)
        a, b = F[m].r7.dropna(), F[~m].r7.dropna()
        if len(a) < 3 or len(b) < 3:
            continue
        p = stats.fisher_exact([[a.sum(), len(a) - a.sum()], [b.sum(), len(b) - b.sum()]])[1]
        ps.append(p)
        lines.append(f"   {name:<52} {a.mean() * 100:4.0f}% of {len(a):>2}  vs  {b.mean() * 100:4.0f}% of {len(b):>2}   banked {F[m].banked.mean():+6.2f} vs {F[~m].banked.mean():+6.2f}   p {p:.2f}")
    for ln, a in zip(lines, holm(ps)):
        pr(ln + f"  Holm {a:.2f}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"\nwrote {LOG}")


if __name__ == "__main__":
    sys.exit(main())
