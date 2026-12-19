"""THE MISSING CONFIRMATION, ROUND 2: the practitioner's untested hold-or-break reads on every 2026 setup moment (2026-12-15)

THE USER (2026-12-14): "look for clues, anything you have missed, run agents". A practitioner-review agent listed eight confirmations a
professional NQ scalper uses to tell a level that will hold from one that will break and that s1-s204 never tested on the s201 setup.
Seven are computed here on the same moments as his_confirmation_hunt.py (the 3-clue level setup every 15 s, 04:00-16:00 New York, 2026);
the eighth (refill at the exact level price from CME MBO) needs the 31-window caches and is separate.
  V1 vol_beyond   CME NQ 1-minute volume spread over each bar's range, the last 24 hours: volume in the 10 points BEYOND the level / in
                  the 10 points in front (low = thin air beyond -> a break should run). NQ minutes end 2026-10-29.
  V2 mega_part    the share of the 8 mega-cap CFDs (Exness) within 0.1% of, or beyond, their own 60-minute extreme on the same side as
                  NASDAQ's level (low = the push lacks support). Regular hours only.
  V4 bounce_decay for earlier touches of the level in the last hour: the 60-s bounce of the latest touch / of the first (shrinking ->
                  eroding level -> break); and the number of touches.
  V5 equal        the level was reached (within 1 point) in two or more visits at least 5 minutes apart: equal highs / lows with stops
                  resting beyond -> break; a single spike -> hold.
  V6 climax       a push of >= 8 points over 5 minutes within 10 points of the 4-hour extreme with the last 3 minutes' NQ volume >= 2.5x
                  the 20 minutes before -> exhaustion (fade); aimed at his overrides (s204).
  V7 es_state     the S&P at its own 60-minute level: through it / on it (within 1.5 points) / lagging (more than 4 points of room).
  V8 reject       after the latest first contact with the level in the last 2 minutes, how far price moved away in the 5-15 s after it.
HONESTY  as s202: cut points from January-June, read on July-December; a confirmation counts if a cell wins >= 58% on both halves with
         >= 300 moments each. His 16 setup clicks (s202) are placed in the cells.
REGISTERED (2026-12-15, before the run)
  M1 no cell of V1-V8 reaches 58% on both halves (80%)
  M2 every cell 46-54% (75%)
RESULT (2026-12-15, logs/his_confirmation_more.txt) - M1 RIGHT; M2 WRONG only through a small cell (no earlier touch, 470 moments, 44.3%).
  146,030 setup moments. Volume beyond vs in front 49.4-50.7%; mega-caps at their own level 49.2-50.9%; bounce decay 49.5-50.9%;
  rejection speed after contact 48.1-50.5%; touches 48.5-52.7%; equal highs / lows 50.3 / 50.9% vs a spike 49.7 / 50.1%; volume climax at
  the 4-hour extreme 49.4 / 47.9% (quiet 49.5 / 49.3%); the S&P through / on / lagging its level 48.6-51.5%; break-only and hold-only
  cells 48.3-51.5%. No cell near 58%. His 16 setup clicks spread over the cells (and the audit, s204b, says that matching is loose).
  Caveat (s204b): the moments use day_grid's floored seconds and start races 2 s late - a common bias of < 1 s, not a 58% signal.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from backtest.his_confirmation_hunt import day_grid, moments_for_day

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_confirmation_more.txt"
CACHE = ROOT / "strategy_analysis" / "data" / "his_confirmation_more.parquet"
MEGA = ["NVDAm", "AAPLm", "MSFTm", "AMZNm", "METAm", "GOOGLm", "AVGOm", "TSLAm"]


def nq_minutes():
    d = pd.read_parquet(ROOT / "strategy_analysis" / "data" / "nq_1m" / "NQ_2026.parquet")
    d["t"] = pd.to_datetime(d.ts_event, utc=True).astype("int64") // 10**9
    return d.sort_values("t")[["t", "high", "low", "close", "volume"]].to_numpy(float)


def extras(mt5, day, NQ):
    D = moments_for_day(mt5, day)
    if D is None or not len(D):
        return None
    a = pd.Timestamp(day, tz="America/New_York")
    au, bu = a.tz_convert("UTC"), (a + pd.Timedelta(hours=16, minutes=15)).tz_convert("UTC")
    g = day_grid(mt5, "USTECm", au, bu)[0]
    es = day_grid(mt5, "US500m", au, bu)[0]
    s = pd.Series(g)
    hiL = s.rolling(3481, min_periods=2900).max().shift(120).to_numpy()
    loL = s.rolling(3481, min_periods=2900).min().shift(120).to_numpy()
    hi4 = s.rolling(14401, min_periods=3000).max().to_numpy()
    lo4 = s.rolling(14401, min_periods=3000).min().to_numpy()
    E = pd.Series(es)
    ehi, elo = E.rolling(3601, min_periods=3000).max().shift(1).to_numpy(), E.rolling(3601, min_periods=3000).min().shift(1).to_numpy()
    megs = []
    for sym in MEGA:
        M = day_grid(mt5, sym, au, bu)
        if M is None:
            continue
        ms = pd.Series(M[0])
        megs.append((M[0], ms.rolling(3601, min_periods=1800).max().to_numpy(), ms.rolling(3601, min_periods=1800).min().to_numpy()))
    s0 = int(au.value // 10**9)
    k = D.k.to_numpy()
    side = D.side.to_numpy()
    d = np.where(D.kind.to_numpy() == "break", side, -side)
    L = np.where(d == 1, hiL[k], loL[k])
    out = {c: np.full(len(k), np.nan) for c in ("vol_beyond", "mega_part", "bounce_decay", "touches", "equal", "climax", "es_state", "reject")}
    for j in range(len(k)):
        kk, dd, LL = k[j], d[j], L[j]
        # V1 volume beyond / in front, on NQ prices (same offset from the current price)
        t = s0 + kk
        i1 = np.searchsorted(NQ[:, 0], t - 60, "right")
        i0 = np.searchsorted(NQ[:, 0], t - 86400, "left")
        if i1 - i0 > 300 and NQ[i1 - 1, 0] >= t - 180:
            W = NQ[i0:i1]
            Ln = W[-1, 3] + (LL - g[kk])
            lo, hi = W[:, 2], W[:, 1]
            span = np.maximum(hi - lo, 0.25)

            def band(a_, b_):
                ov = np.clip(np.minimum(hi, b_) - np.maximum(lo, a_), 0, None)
                return float(np.sum(W[:, 4] * ov / span))
            front = band(Ln - 10, Ln) if dd == 1 else band(Ln, Ln + 10)
            beyond = band(Ln, Ln + 10) if dd == 1 else band(Ln - 10, Ln)
            out["vol_beyond"][j] = beyond / max(front, 1.0)
            # V6 volume climax
            v = W[:, 4]
            if len(v) > 23:
                ratio = v[-3:].mean() / max(v[-23:-3].mean(), 1.0)
                room4 = (hi4[kk] - g[kk]) if dd == 1 else (g[kk] - lo4[kk])
                push5 = dd * (g[kk] - g[kk - 300])
                out["climax"][j] = float(ratio >= 2.5 and push5 >= 8 and room4 <= 10) if push5 >= 8 and room4 <= 10 else np.nan
        # V2 mega-cap participation
        if megs:
            part = []
            for mg, mh, ml in megs:
                if np.isfinite(mh[kk]) and np.isfinite(mg[kk]):
                    part.append(mg[kk] >= mh[kk] * 0.999 if dd == 1 else mg[kk] <= ml[kk] * 1.001)
            if len(part) >= 6:
                out["mega_part"][j] = np.mean(part)
        # V4 / V5 touches of the level in the hour before the last 2 minutes
        seg = g[kk - 3600:kk - 120]
        near = dd * (seg - LL) >= -2
        starts = np.flatnonzero(near & ~np.r_[False, near[:-1]])
        eps = []
        for st in starts:
            if eps and st - eps[-1] < 60:
                continue
            eps.append(st)
        out["touches"][j] = len(eps)
        if len(eps) >= 2:
            bounces = [dd * (LL - (seg[e:e + 60].min() if dd == 1 else seg[e:e + 60].max())) * (1 if dd == 1 else -1) for e in eps]
            bounces = [abs(dd * (LL - x)) for x in [(seg[e:e + 60].min() if dd == 1 else seg[e:e + 60].max()) for e in eps]]
            out["bounce_decay"][j] = bounces[-1] / max(bounces[0], 0.5)
        reach = np.flatnonzero(dd * (seg - LL) >= -1)
        visits = []
        for r in reach:
            if not visits or r - visits[-1] >= 300:
                visits.append(r)
        out["equal"][j] = float(len(visits) >= 2)
        # V7 the S&P at its own level
        if np.isfinite(ehi[kk]):
            eL = ehi[kk] if dd == 1 else elo[kk]
            room = dd * (eL - es[kk])
            out["es_state"][j] = 2 if room < 0 else (1 if room <= 1.5 else (0 if room > 4 else np.nan))
        # V8 rejection speed after the latest first contact in the last 2 minutes
        w2 = g[kk - 120:kk + 1]
        on = dd * (w2 - LL) >= -0.5
        fc = np.flatnonzero(on & ~np.r_[False, on[:-1]])
        if len(fc):
            f0 = fc[-1]
            if f0 + 15 <= 120:
                aw = w2[f0 + 5:f0 + 16]
                out["reject"][j] = float(np.max(dd * (LL - aw)))
    for c, v in out.items():
        D[c] = v
    return D


def build():
    import MetaTrader5 as mt5
    NQ = nq_minutes()
    assert mt5.initialize(), mt5.last_error()
    parts = []
    try:
        for i, d in enumerate(pd.bdate_range("2026-01-02", "2026-12-14")):
            D = extras(mt5, str(d.date()), NQ)
            if D is not None:
                parts.append(D)
            if i % 25 == 0:
                print(f"  {d.date()} days {len(parts)}", flush=True)
    finally:
        mt5.shutdown()
    A = pd.concat(parts, ignore_index=True)
    A.to_parquet(CACHE)
    return A


def main():
    from backtest.his_confirmation_hunt import his_clicks
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    A = pd.read_parquet(CACHE) if CACHE.exists() else build()
    A["half"] = np.where(pd.to_datetime(A.day) < "2026-07-01", "Jan-Jun", "Jul-Dec")
    H = his_clicks().merge(A[["day", "k"] + ["vol_beyond", "mega_part", "bounce_decay", "touches", "equal", "climax", "es_state", "reject"]],
                           on=["day", "k"], how="left")
    T, V = A[A.half == "Jan-Jun"], A[A.half == "Jul-Dec"]
    pr(f"backtest/his_confirmation_more.py - {len(A):,} setup moments of 2026 (Jan-Jun {T.win.mean():.1%}, Jul-Dec {V.win.mean():.1%}); "
       f"his setup clicks {len(H)}")
    pr(f"  {'confirmation / cell':<46}{'Jan-Jun':>18}{'Jul-Dec':>18}{'his':>6}")
    cells = []

    def cell(nm, ft, fv, fh):
        a_, b_ = T[ft(T)], V[fv(V)]
        h_ = int(fh(H).sum()) if len(H) else 0
        pr(f"   {nm:<44}{a_.win.mean():>9.1%} of {len(a_):<6,}{b_.win.mean():>9.1%} of {len(b_):<6,}{h_:>4}")
        cells.append((a_.win.mean(), b_.win.mean(), len(a_), len(b_), nm))
    for f, lab in (("vol_beyond", "V1 volume beyond / in front"), ("mega_part", "V2 mega-caps at their own level"),
                   ("bounce_decay", "V4 bounce of latest touch / first"), ("reject", "V8 move away 5-15 s after contact")):
        q = np.nanquantile(T[f], [1 / 3, 2 / 3])
        pr(f"  {lab} (thirds cut at {q[0]:.2f} / {q[1]:.2f}; n with data {T[f].notna().sum():,} / {V[f].notna().sum():,})")
        for i, nm in enumerate(("low", "mid", "high")):
            sel = (lambda Z, i=i: Z[f].notna() & (np.digitize(Z[f], q) == i))
            cell(f"  {nm}", sel, sel, sel)
    pr("  V4 touches of the level in the hour before")
    for lo, hi, nm in ((0, 1, "none"), (1, 2, "one"), (2, 4, "two-three"), (4, 99, "four+")):
        sel = (lambda Z, lo=lo, hi=hi: (Z.touches >= lo) & (Z.touches < hi))
        cell(f"  {nm}", sel, sel, sel)
    pr("  V5 shape of the level")
    for v, nm in ((1.0, "equal highs / lows (2+ visits 5 min apart)"), (0.0, "single visit (spike)")):
        sel = (lambda Z, v=v: Z.equal == v)
        cell(f"  {nm}", sel, sel, sel)
    pr("  V6 stretched push at the 4-hour extreme")
    for v, nm in ((1.0, "with a volume climax"), (0.0, "quiet (no climax)")):
        sel = (lambda Z, v=v: Z.climax == v)
        cell(f"  {nm}", sel, sel, sel)
    pr("  V7 the S&P at its own 60-minute level")
    for v, nm in ((2, "S&P already through its level"), (1, "S&P on its level"), (0, "S&P lagging (> 4 points of room)")):
        sel = (lambda Z, v=v: Z.es_state == v)
        cell(f"  {nm}", sel, sel, sel)
    for kind in ("break", "hold"):
        pr(f"  the same cells on {kind.upper()} setups only, best three by Jan-Jun:")
        sub = []
        for f in ("vol_beyond", "mega_part", "bounce_decay", "reject"):
            q = np.nanquantile(T[f], [1 / 3, 2 / 3])
            for i in range(3):
                st = T[(T.kind == kind) & T[f].notna() & (np.digitize(T[f], q) == i)]
                sv = V[(V.kind == kind) & V[f].notna() & (np.digitize(V[f], q) == i)]
                if len(st) >= 300 and len(sv) >= 300:
                    sub.append((st.win.mean(), sv.win.mean(), len(st), len(sv), f"{f} {['low', 'mid', 'high'][i]}"))
        for x in sorted(sub, reverse=True)[:3]:
            pr(f"   {x[4]:<44}{x[0]:>9.1%} of {x[2]:<6,}{x[1]:>9.1%} of {x[3]:<6,}")
            cells.append(x)
    ok = [c for c in cells if c[2] >= 300 and c[3] >= 300]
    passed = [c for c in ok if c[0] >= 0.58 and c[1] >= 0.58]
    pr("\n  PREDICTIONS")
    pr(f"   M1 no cell >= 58% on both halves -> {'RIGHT' if not passed else 'WRONG'} ({len(passed)})")
    lo_ = min(min(c[0], c[1]) for c in ok)
    hi_ = max(max(c[0], c[1]) for c in ok)
    pr(f"   M2 every cell 46-54% -> {'RIGHT' if lo_ >= 0.46 and hi_ <= 0.54 else 'WRONG'} (range {lo_:.1%} .. {hi_:.1%}, cells with >= 300 both halves)")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
