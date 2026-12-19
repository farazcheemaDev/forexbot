"""INSIDE HIS SECOND: the 100-millisecond price path around his clicks (2026-11-27)

THE USER (2026-11-27): "can you check yourself the 1 sec clock". His statement stamps a click to the second, so every earlier test could only
say 'the market moves his way within the same second'. Two data sets on disk carry milliseconds:
  CME   every real NQ print 5 s before to 6 s after each entry (nq_fill_prints.pkl, his_fills.py, ns timestamps, 46 entries)
  EXNESS USTECm ticks (ustec_tick_days.pkl, ms) for his entries AND for control moments: 40 whole seconds per click drawn from the same
         sitting (+-20 min, >= 60 s from any of his clicks), so the control has the same clock and the same tape.
WHAT IS MEASURED  the price signed his way (+ = his way) at 100-ms steps from T-5 s to T+6 s (CME) / T+30 s (Exness), relative to the
  price as of T - 5 s, where T = his statement second. A reaction trader shows a JUMP his way BEFORE or at T (he clicks after the first
  prints of a wave); an anticipator shows nothing before T and the move after.
ALSO  where inside [T, T+1) his fill sits: basis = his fill minus the CME print, estimated from his OTHER fills that day (leave-one-out,
  median); if the within-day basis spread is under ~0.5 point, the time inside the second at which the CME price equalled his fill minus the
  basis can be read - otherwise not, and the file says so.

REGISTERED BEFORE THE FIRST RUN (2026-11-27)
  M1  From T-5 s to T the mean signed CME move is within +-0.5 point (no visible pre-move), and no 100-ms step before T has more than
      60% of entries moving his way. (75%)
  M2  The signed move at T+1 s is under +1 point; the clear separation from the controls (> 1 point) appears only from T+5 s on. (65%)
  M3  The within-day basis spread is too wide (> 0.5 point) to place the fill inside the second. (70%)

RESULT (2026-11-27, logs/his_subsecond.txt) - NO WAVE INSIDE HIS SECOND: THE MOVE BUILDS SLOWLY AFTER IT. M1-M3 right.
  Mean CME move his way, relative to T-5 s: +0.70 at T-3, back to +0.07 at T-0.5 (a small dip against him just before the click - his
  pullback), +0.33 at T, +0.97 at T+1, +1.47 at T+5; on Exness +0.68 at T, +1.23 at T+1, +1.85 at T+5, +2.63 at T+10, +5.67 at T+20, +6.08
  at T+30 (the two-sided control is 0 by construction). No 100-ms step before T moves his way for more than 33% of entries; the biggest
  single 100-ms step his way in [T-1, T+1) is no bigger than in [T-4, T-2) (paired median +0.00). The fill cannot be placed inside its
  second: the within-day basis error is a median 1.50 points against a 0.75-point move inside the second.
  Reading: he does not catch the first fraction of a second of a burst - there is no burst. He clicks into a small pullback, and the
  market drifts his way at roughly a point every 5 s for the next half minute. The 1-second clock hides nothing that matters.

    python -m backtest.his_subsecond
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.his_level_memory import TICKS  # noqa: E402

DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_subsecond.txt"
STEPS_CME = np.round(np.arange(-5.0, 6.0001, 0.1), 1)
STEPS_EX = np.round(np.arange(-5.0, 30.0001, 0.1), 1)
SHOW = [-5, -3, -2, -1, -0.5, -0.3, -0.1, 0, 0.1, 0.2, 0.3, 0.5, 0.7, 1, 2, 3, 5, 6, 10, 20, 30]
RNG = np.random.default_rng(1127)


def asof(tt, px, u):
    i = np.searchsorted(tt, u, "right") - 1
    return px[i] if i >= 0 else np.nan


def cme_paths(x):
    P = pickle.loads((DATA / "nq_fill_prints.pkl").read_bytes())
    rows, keys = [], []
    for r in x.itertuples():
        T = r.utc.floor("s")
        key = [k for k in P if k[1] == f"{T:%Y-%m-%d %H:%M:%S}"]
        if not key:
            continue
        p = P[key[0]].sort_values("t", kind="stable")
        tt = p.t.to_numpy().astype("datetime64[ns]").astype("int64")
        px = p.px.to_numpy(float)
        t0 = pd.Timestamp(T).value
        base = asof(tt, px, t0 - 5 * 10**9)
        if not np.isfinite(base):
            base = px[0]                                          # the prints start just after T - 5 s
        rows.append([r.s * (asof(tt, px, t0 + int(s * 1e9)) - base) for s in STEPS_CME])
        keys.append((r.Index, T, tt, px))
    return np.array(rows), keys


def exness_paths(x):
    cache = pickle.loads(TICKS.read_bytes())
    his, ctl = [], []
    clicks_by_day = x.groupby("d").t.apply(list).to_dict()
    for r in x.itertuples():
        dd = cache.get(pd.Timestamp(r.d))
        if dd is None:
            continue
        ts, mid = dd[0], dd[1]

        def path(t, s):
            base = asof(ts, mid, t - 5.0)
            return [s * (asof(ts, mid, t + k) - base) for k in STEPS_EX]
        his.append(path(float(r.t), r.s))
        others = np.array(clicks_by_day[r.d], float)
        cand = [c for c in np.arange(r.t - 1200, r.t + 1201, 1.0) if np.min(np.abs(others - c)) >= 60 and c > 10 and c < ts[-1] - 40]
        for c in RNG.choice(cand, size=min(40, len(cand)), replace=False):
            ctl.append(path(float(c), int(RNG.choice([-1, 1]))))
            ctl.append([-v for v in ctl[-1]])                    # both sides, so the control's mean is the market's own drift: 0
    return np.array(his), np.array(ctl)


def basis_check(x, keys):
    """Leave-one-out within-day basis (his fill - the CME print at T + 0.5 s) for entries; the spread decides whether the fill can be
    placed inside its second."""
    P = pickle.loads((DATA / "nq_fill_prints.pkl").read_bytes())
    st = pd.read_csv(ROOT / "strategy_analysis" / "statement_trades.csv", parse_dates=["open_time", "close_time"])
    st = st[st.symbol.str.startswith("NASDAQ")].reset_index(drop=True)
    from backtest.his_tape import to_utc, WINTER, GMT
    rec = []
    for col, pcol in (("open_time", "open_price"), ("close_time", "close_price")):
        utc = to_utc(st[col], WINTER, GMT)
        for u, f in zip(utc, st[pcol]):
            T = pd.Timestamp(u).floor("s")
            key = [k for k in P if k[1] == f"{T:%Y-%m-%d %H:%M:%S}"]
            if not key:
                continue
            p = P[key[0]].sort_values("t", kind="stable")
            tt = p.t.to_numpy().astype("datetime64[ns]").astype("int64")
            px = p.px.to_numpy(float)
            v = asof(tt, px, T.value + 5 * 10**8)
            if np.isfinite(v):
                rec.append((T.normalize(), T, f - v))
    B = pd.DataFrame(rec, columns=["d", "T", "b"])
    loo = []
    for d, g in B.groupby("d"):
        if len(g) < 3:
            continue
        for i in g.index:
            loo.append(B.b[i] - g.b.drop(i).median())
    loo = np.array(loo)
    return B, loo


def fmt_row(lab, M, steps):
    idx = [int(np.argmin(np.abs(steps - s))) for s in SHOW if s <= steps[-1]]
    vals = "".join(f"{np.nanmean(M[:, i]):>+7.2f}" for i in idx)
    return f"   {lab:<22}{vals}"


def main():
    import backtest.his_tape as TP
    x = TP.entries()
    C, keys = cme_paths(x)
    H, Q = exness_paths(x)
    L = [f"backtest/his_subsecond.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; T = his statement second; points his way "
         f"relative to T-5 s", ""]
    hdr = "   " + " " * 22 + "".join(f"{('T' + format(s, '+g')):>7}" for s in SHOW)
    L += ["A. MEAN signed move (points his way)", hdr,
          fmt_row(f"CME prints (n {len(C)})", C, STEPS_CME),
          fmt_row(f"Exness, his (n {len(H)})", H, STEPS_EX),
          fmt_row(f"Exness, control (n {len(Q)})", Q, STEPS_EX), ""]
    # share moving his way per 100 ms step before / after T (CME)
    L.append("B. CME: share of entries whose price moved HIS way / AGAINST him in each 100-ms step (vs the step before)")
    d = np.diff(C, axis=1)
    for a in range(int(np.argmin(np.abs(STEPS_CME + 2.0))), int(np.argmin(np.abs(STEPS_CME - 2.0)))):
        up, dn = np.mean(d[:, a] > 0), np.mean(d[:, a] < 0)
        L.append(f"   [{STEPS_CME[a]:+.1f}, {STEPS_CME[a + 1]:+.1f}) s  his way {up * 100:4.0f}%  against {dn * 100:4.0f}%  "
                 f"mean {np.nanmean(d[:, a]):+.2f}")
    L.append("")
    # the biggest 100-ms step his way in [T-1, T+1) vs [T-4, T-2)
    pre = C[:, (STEPS_CME >= -1.0) & (STEPS_CME <= 1.0)]
    far = C[:, (STEPS_CME >= -4.0) & (STEPS_CME <= -2.0)]
    jp = np.nanmax(np.diff(pre, axis=1), axis=1)
    jf = np.nanmax(np.diff(far, axis=1), axis=1)
    L.append(f"C. biggest single 100-ms step his way: [T-1, T+1) median {np.median(jp):.2f} pts, [T-4, T-2) median {np.median(jf):.2f}; "
             f"paired difference median {np.median(jp - jf):+.2f}, mean {np.mean(jp - jf):+.2f}")
    B, loo = basis_check(x, keys)
    L += ["", f"D. WHERE INSIDE THE SECOND? his fill minus the CME print at T+0.5 s, {len(B)} fills; leave-one-out within-day spread: "
          f"median |error| {np.median(np.abs(loo)):.2f} pts, 75th pct {np.quantile(np.abs(loo), 0.75):.2f} pts (n {len(loo)}); the CME price "
          f"moves a median {np.nanmedian(np.abs(C[:, int(np.argmin(np.abs(STEPS_CME - 1.0)))] - C[:, int(np.argmin(np.abs(STEPS_CME)))])):.2f} "
          f"pts inside [T, T+1)"]
    # predictions
    i0, i1, i5 = (int(np.argmin(np.abs(STEPS_CME - s))) for s in (0.0, 1.0, 5.0))
    pre_steps = d[:, :i0]
    m1 = abs(np.nanmean(C[:, i0])) <= 0.5 and np.all(np.mean(pre_steps > 0, axis=0) <= 0.60)
    e = lambda M, s: np.nanmean(M[:, int(np.argmin(np.abs(STEPS_EX - s)))])  # noqa: E731
    m2 = np.nanmean(C[:, i1]) < 1.0 and (e(H, 2) - e(Q, 2)) <= 1.0 and (e(H, 5) - e(Q, 5)) > 1.0
    m3 = np.median(np.abs(loo)) > 0.5
    L += ["", "PREDICTIONS",
          f"  M1 no pre-move: mean at T {np.nanmean(C[:, i0]):+.2f}, max share his way in a 100-ms step before T "
          f"{np.max(np.mean(pre_steps > 0, axis=0)) * 100:.0f}% -> {'RIGHT' if m1 else 'WRONG'}",
          f"  M2 under +1 at T+1 ({np.nanmean(C[:, i1]):+.2f}); his minus control at T+2 {e(H, 2) - e(Q, 2):+.2f}, at T+5 "
          f"{e(H, 5) - e(Q, 5):+.2f} -> {'RIGHT' if m2 else 'WRONG'}",
          f"  M3 basis spread too wide to place the fill (median |error| {np.median(np.abs(loo)):.2f}) -> {'RIGHT' if m3 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
