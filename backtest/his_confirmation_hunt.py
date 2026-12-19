"""THE MISSING CONFIRMATION: at every 2026 moment the level confluence appears, what separates the ones that pay? (2026-12-14)

THE USER (2026-12-14), after s201 (push into the level + on the level + NASDAQ leading the S&P: he takes that side 85%, it pays 48.4%):
"that means there is another confirmation he awaits that is yet to find ... what could be the other confirmation, the time windows
where this works".
SETUP  every 15 s of every 2026 trading day, 04:00-16:00 New York (Exness USTECm + US500m ticks, 1-s grid): the s201 confluence
       BREAK side: pushing into the level (30 s), on it (within 2 points of the level as it stood 2 minutes ago), NASDAQ ahead of the
       S&P toward it (60 s), no fake-break reclaim; HOLD side: moving away (30 s), off the level, NASDAQ behind. Trade = that side,
       the +-7 race over 600 s.
CANDIDATE CONFIRMATIONS (all known at the moment): New York time window; second of the minute; push size; pace (quiet / busy); room to
       the 4-hour extreme in the trade's direction; 4-hour trend and day trend with the trade; the last closed 1-minute candle's close
       with the trade; 60-minute range (volatility); seconds spent at the level in the 10 minutes before (tests of the level); the S&P's
       own place in its range (does it confirm, or diverge); the spread; the weekday.
HONESTY  thresholds (terciles) and the best cells are chosen on January-June only; July-December is read once. A confirmation counts
       only if its cell wins >= 58% on BOTH halves with >= 300 moments each (break-even at the 2.16-point spread is 65%).
HIS CLICKS  the same features at his clicks that met the confluence: which cell do they sit in?
REGISTERED (2026-12-14, before the run)
  H1 the confluence wins 47-53% on both halves (85%)
  H2 no single confirmation cell reaches 58% on both halves (75%)
  H3 the best January-June cell loses at least half of its excess over 50% on July-December (75%)
RESULT (2026-12-14, logs/his_confirmation_hunt.txt) - H1, H2 RIGHT; H3 WRONG (the best cell held, but it is one point).
  145,942 confluence moments on 247 days. The confluence side wins 49.7% (Jan-Jun) / 50.2% (Jul-Dec); every New York time window
  49.4-50.9%; every tercile of every confirmation 48.5-51.2%; weekdays 49.4-51.8%; no cell near 58%. The best (room to the 4-hour
  extreme, top third) held: 51.2% -> 51.1% - real and one point; pairs 49.2-51.9%. (The spread's 'mid' cell at 57.1% is 7 moments - the
  Jan-Jun terciles fell between two quoted spread values.) His 16 confluence clicks are scattered over every cell (e.g. room 3 / 5 / 8,
  candle 2 / 7 / 7, tests 7 / 7 / 2). No confirmation in time, tape, trend, candle, range, level tests, the S&P or the spread turns
  the confluence into a winner, and his clicks do not sit in any particular cell.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_confirmation_hunt.txt"
CACHE = ROOT / "strategy_analysis" / "data" / "his_confirmation_moments.parquet"


@njit(cache=True)
def races(g, ks, K, H):
    out = np.zeros(len(ks), np.int8)
    n = len(g)
    for j in range(len(ks)):
        k = ks[j]
        e = g[k]
        for i in range(k + 1, min(n, k + H + 1)):
            if g[i] >= e + K:
                out[j] = 1
                break
            if g[i] <= e - K:
                out[j] = -1
                break
    return out


def day_grid(mt5, sym, a, b):
    tk = mt5.copy_ticks_range(sym, a.to_pydatetime(), b.to_pydatetime(), mt5.COPY_TICKS_ALL)
    if tk is None or len(tk) < 1000:
        return None
    ok = (tk["bid"] > 0) & (tk["ask"] > 0)
    tk = tk[ok]
    t = tk["time_msc"].astype(np.int64) // 1000
    s0 = int(a.value // 10**9)
    n = int((b.value - a.value) // 10**9)
    sec = np.clip(t - s0, 0, n - 1)
    mid = (tk["bid"] + tk["ask"]) / 2
    spr = tk["ask"] - tk["bid"]
    last = np.full(n, np.nan)
    sp = np.full(n, np.nan)
    last[sec] = mid
    sp[sec] = spr
    cnt = np.bincount(sec, minlength=n).astype(float)
    last = pd.Series(last).ffill().to_numpy()
    sp = pd.Series(sp).ffill().to_numpy()
    return last, sp, cnt


def moments_for_day(mt5, day):
    a = pd.Timestamp(day, tz="America/New_York") + pd.Timedelta(hours=0)
    b = a + pd.Timedelta(hours=16, minutes=15)
    au, bu = a.tz_convert("UTC"), b.tz_convert("UTC")
    N = day_grid(mt5, "USTECm", au, bu)
    S = day_grid(mt5, "US500m", au, bu)
    if N is None or S is None:
        return None
    g, spr, cnt = N
    sp = S[0]
    n = len(g)
    s = pd.Series(g)
    hi60, lo60 = s.rolling(3601, min_periods=3000).max().to_numpy(), s.rolling(3601, min_periods=3000).min().to_numpy()
    hiL, loL = s.rolling(3481, min_periods=2900).max().shift(120).to_numpy(), s.rolling(3481, min_periods=2900).min().shift(120).to_numpy()
    hi4, lo4 = s.rolling(14401, min_periods=3000).max().to_numpy(), s.rolling(14401, min_periods=3000).min().to_numpy()
    mx30, mn30 = s.rolling(31).max().to_numpy(), s.rolling(31).min().to_numpy()
    ss = pd.Series(sp)
    shi, slo = ss.rolling(3601, min_periods=3000).max().to_numpy(), ss.rolling(3601, min_periods=3000).min().to_numpy()
    ccnt = np.r_[0, np.cumsum(cnt)]
    ks = np.arange(4 * 3600, n - 601, 15)                      # from 04:00 New York
    ks = ks[np.isfinite(hi60[ks]) & np.isfinite(hiL[ks]) & np.isfinite(sp[ks]) & (hi60[ks] - lo60[ks] >= 5)]
    place = (g[ks] - lo60[ks]) / (hi60[ks] - lo60[ks])
    keep = (place >= 0.75) | (place <= 0.25)
    ks, place = ks[keep], place[keep]
    d = np.where(place >= 0.75, 1, -1)
    L = np.where(d == 1, hiL[ks], loL[ks])
    rel = d * (g[ks] - L)
    poke = np.where(d == 1, mx30[ks] > hiL[ks], mn30[ks] < loL[ks])
    push = d * (g[ks] - g[ks - 30])
    nq60 = (g[ks] - g[ks - 60]) / g[ks] * 1e4
    sp60 = (sp[ks] - sp[ks - 60]) / sp[ks] * 1e4
    lead = d * (nq60 - sp60)
    at = rel >= -2
    reclaim = poke & (rel <= -2)
    brk = (push > 0) & at & (lead > 0) & ~reclaim
    hold = (push < 0) & ~at & (lead < 0)
    conf = brk | hold
    ks, d, push, lead, L = ks[conf], d[conf], push[conf], lead[conf], L[conf]
    side = np.where(brk[conf], d, -d)
    r = races(g, ks + 2, 7.0, 600)
    m = r != 0
    ks, d, push, lead, L, side, r = ks[m], d[m], push[m], lead[m], L[m], side[m], r[m]
    # confirmations
    tny = a + pd.to_timedelta(ks, unit="s")
    mod = (tny.hour * 60 + tny.minute).to_numpy()
    secm = tny.second.to_numpy()
    kday = int((pd.Timestamp(day, tz="America/New_York") + pd.Timedelta(hours=9, minutes=30) - a).total_seconds())
    open_px = g[min(kday, n - 1)] if kday < n else np.nan
    day_tr = np.where(ks >= kday, side * (g[ks] - open_px), side * (g[ks] - g[4 * 3600]))
    m1 = (ks // 60) * 60                                      # start of the forming minute
    c_lo = np.array([g[x - 60:x].min() if x >= 60 else np.nan for x in m1])
    c_hi = np.array([g[x - 60:x].max() if x >= 60 else np.nan for x in m1])
    c_cl = g[m1 - 1]
    cloc = np.where(c_hi > c_lo, (c_cl - c_lo) / np.maximum(c_hi - c_lo, 1e-9), 0.5)
    cand = side * (cloc - 0.5)
    at_lvl = np.array([np.sum(np.abs(g[k - 600:k - 120] - lv) <= 2) for k, lv in zip(ks, L)], float)
    splace = (sp[ks] - slo[ks]) / np.maximum(shi[ks] - slo[ks], 1e-9)
    return pd.DataFrame(dict(
        day=day, k=ks, win=(r == side).astype(int), side=side, kind=np.where(side == d, "break", "hold"),
        mod=mod, secm=secm, push=np.abs(push), lead=np.abs(lead),
        pace=(ccnt[ks + 1] - ccnt[ks - 29]) / np.maximum((ccnt[ks - 29] - ccnt[ks - 629]) / 20, 1e-9),
        room4=np.where(side == 1, hi4[ks] - g[ks], g[ks] - lo4[ks]), trend4=side * (g[ks] - g[ks - 4 * 3600 + 1]),
        daytrend=day_tr, candle=cand, range60=hi60[ks] - lo60[ks], tests=at_lvl,
        spx_conf=d * (splace - 0.5), spread=spr[ks], dow=pd.Timestamp(day).dayofweek))


def build():
    import MetaTrader5 as mt5
    assert mt5.initialize(), mt5.last_error()
    days = pd.bdate_range("2026-01-02", "2026-12-14")
    out = []
    try:
        for i, d in enumerate(days):
            D = moments_for_day(mt5, str(d.date()))
            if D is not None and len(D):
                out.append(D)
            if i % 20 == 0:
                print(f"  {d.date()}  days with data {len(out)}", flush=True)
    finally:
        mt5.shutdown()
    A = pd.concat(out, ignore_index=True)
    A.to_parquet(CACHE)
    return A


def his_clicks():
    import MetaTrader5 as mt5
    from backtest.his_decompose import trades
    X = trades()
    X["utc"] = pd.to_datetime(X.utc)
    X = X[X.utc >= "2026-01-01"]
    assert mt5.initialize()
    rows = []
    try:
        for day, G in X.groupby(X.utc.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.date):
            D = moments_for_day(mt5, str(day))
            if D is None:
                continue
            a = pd.Timestamp(str(day), tz="America/New_York")
            for x in G.itertuples():
                k = int((pd.Timestamp(x.utc).tz_localize("UTC") - a.tz_convert("UTC")).total_seconds())
                near = D[(D.k - k).abs() <= 7]
                if len(near) and (near.side.iloc[0] == x.s):
                    rows.append(near.iloc[(near.k - k).abs().argmin()])
    finally:
        mt5.shutdown()
    return pd.DataFrame(rows)


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    A = pd.read_parquet(CACHE) if CACHE.exists() else build()
    A["half"] = np.where(pd.to_datetime(A.day) < "2026-07-01", "Jan-Jun", "Jul-Dec")
    pr(f"backtest/his_confirmation_hunt.py - {len(A):,} confluence moments on {A.day.nunique()} days of 2026 (04:00-16:00 New York)")
    for h, G in A.groupby("half"):
        pr(f"  {h}: {len(G):,} moments, the confluence side wins {G.win.mean():.1%}  (break {G[G.kind == 'break'].win.mean():.1%}, "
           f"hold {G[G.kind == 'hold'].win.mean():.1%})")
    H = his_clicks()
    pr(f"  his clicks that met the confluence and took its side: {len(H)}")
    T, V = A[A.half == "Jan-Jun"], A[A.half == "Jul-Dec"]
    pr(f"\n  TIME WINDOWS (New York)                Jan-Jun          Jul-Dec       his clicks")
    bins = [(240, 480, "04:00-08:00 pre-market"), (480, 570, "08:00-09:30 pre-market"), (570, 600, "09:30-10:00 open"),
            (600, 660, "10:00-11:00"), (660, 720, "11:00-12:00"), (720, 840, "12:00-14:00"), (840, 960, "14:00-16:00")]
    for lo, hi, nm in bins:
        a_, b_ = T[(T["mod"] >= lo) & (T["mod"] < hi)], V[(V["mod"] >= lo) & (V["mod"] < hi)]
        h_ = H[(H["mod"] >= lo) & (H["mod"] < hi)] if len(H) else H
        pr(f"   {nm:<30} {a_.win.mean():6.1%} of {len(a_):<6,} {b_.win.mean():6.1%} of {len(b_):<6,} {len(h_):>4}")
    pr(f"\n  CONFIRMATIONS (terciles fixed on Jan-Jun)         low / mid / high: Jan-Jun win %  |  Jul-Dec win %  |  his clicks")
    feats = ["secm", "push", "lead", "pace", "room4", "trend4", "daytrend", "candle", "range60", "tests", "spx_conf", "spread"]
    best = []
    for f in feats:
        q = np.nanquantile(T[f], [1 / 3, 2 / 3])
        cut = lambda Z: np.digitize(Z[f], q)
        ta, va = cut(T), cut(V)
        tw = [T.win[ta == i].mean() for i in range(3)]
        vw = [V.win[va == i].mean() for i in range(3)]
        hc = np.bincount(cut(H), minlength=3) if len(H) else [0, 0, 0]
        pr(f"   {f:<10} {' '.join(f'{x:5.1%}' for x in tw)}  |  {' '.join(f'{x:5.1%}' for x in vw)}  |  {' '.join(f'{x:>3}' for x in hc)}")
        for i in range(3):
            best.append((tw[i], f, i, vw[i], int((ta == i).sum()), int((va == i).sum())))
    pr(f"   {'weekday':<10} " + " ".join(f"{T.win[T.dow == i].mean():5.1%}" for i in range(5)) + "  |  "
       + " ".join(f"{V.win[V.dow == i].mean():5.1%}" for i in range(5)))
    best.sort(reverse=True)
    pr(f"\n  best Jan-Jun cells, read on Jul-Dec:")
    for tw, f, i, vw, nt, nv in best[:6]:
        pr(f"   {f:<10} tercile {['low', 'mid', 'high'][i]:<5} Jan-Jun {tw:.1%} (n {nt:,})  ->  Jul-Dec {vw:.1%} (n {nv:,})")
    # pairs of the top cells
    pr(f"\n  two confirmations together (top 6 Jan-Jun cells, pairs, n >= 300 on both halves):")
    top = best[:6]
    pairs = []
    for x in range(len(top)):
        for y in range(x + 1, len(top)):
            f1, i1, f2, i2 = top[x][1], top[x][2], top[y][1], top[y][2]
            if f1 == f2:
                continue
            q1, q2 = np.nanquantile(T[f1], [1 / 3, 2 / 3]), np.nanquantile(T[f2], [1 / 3, 2 / 3])
            sel = lambda Z: (np.digitize(Z[f1], q1) == i1) & (np.digitize(Z[f2], q2) == i2)
            st, sv = sel(T), sel(V)
            if st.sum() >= 300 and sv.sum() >= 300:
                pairs.append((T.win[st].mean(), f"{f1}:{['low','mid','high'][i1]} + {f2}:{['low','mid','high'][i2]}", V.win[sv].mean(),
                              int(st.sum()), int(sv.sum()), int(sel(H).sum()) if len(H) else 0))
    for p in sorted(pairs, reverse=True)[:6]:
        pr(f"   {p[1]:<36} Jan-Jun {p[0]:.1%} (n {p[3]:,})  ->  Jul-Dec {p[2]:.1%} (n {p[4]:,})   his clicks in it {p[5]}")
    passed = [b for b in best if b[0] >= 0.58 and b[3] >= 0.58 and b[4] >= 300 and b[5] >= 300]
    pr("\n  PREDICTIONS")
    w1, w2 = T.win.mean(), V.win.mean()
    pr(f"   H1 confluence 47-53% both halves -> {'RIGHT' if 0.47 <= w1 <= 0.53 and 0.47 <= w2 <= 0.53 else 'WRONG'} ({w1:.1%}, {w2:.1%})")
    pr(f"   H2 no cell >= 58% on both halves -> {'RIGHT' if not passed else 'WRONG'} ({len(passed)} cells)")
    b0 = best[0]
    pr(f"   H3 best Jan-Jun cell loses >= half its excess -> {'RIGHT' if (b0[3] - 0.5) <= 0.5 * (b0[0] - 0.5) else 'WRONG'} "
       f"({b0[1]} {b0[0]:.1%} -> {b0[3]:.1%})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
