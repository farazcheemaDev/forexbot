"""s109 - THE FORMING CANDLE, THE LAST 10-30 s OF TICKS, AND SESSION VWAP at his clicks (2026-11-22)

THE USER (2026-11-22): check the one piece s105 left out on purpose - the 1-minute candle still FORMING when he clicks (he clicks ~14 s
after a close, s73 / s103) and whether the tape is DECELERATING in the last 10-30 s - plus session VWAP.

DATA (on disk, nothing bought or downloaded)
  clicks  his 46 statement NASDAQ entries + 4 October ones (backtest/his_copy_surface.trades); with Exness ticks (09:30-19:30 New York):
          46 (42 + 4). Not covered: 4 statement pre-market entries and the 3 of 2026-11-12 (no ticks, no CME minutes on disk).
  ticks   Exness USTECm mid + spread (strategy_analysis/data/ustec_tick_days.pkl, fresh/ustec_tick_days_fresh.pkl); the tick COUNT is the
          only activity measure Exness gives (it has no volume).
  VWAP    CME NQ 1-minute bars with real volume (nq_1m/NQ_2026.parquet, to 2026-10-29), the day's most traded contract; session VWAP =
          sum(typical price x volume) / sum(volume) from 09:30 New York over the CLOSED minutes before the click; clicks from 09:46 New
          York on (15 closed minutes needed for the slope) and up to 2026-10-29.
FEATURES at his click second t (side s; directional ones signed so that + = his way; ATR = mean true range of the last 14 one-minute bars)
  FC_move   s x (price now - the forming candle's open) / ATR          FC_range  forming candle's range so far / ATR
  FC_loc    where the price sits in the forming candle's range, read from his side (1 = at its high for a buy, at its low for a sell)
  TR_ratio  log(ticks a second in the last 10 s / ticks a second in the 20 s before)   TR_level  ticks a second in the last 10 s / the day's
  V10 / V30 s x price move over the last 10 s / over the 20 s before that, in ATR       DECEL     log(speed last 10 s / speed 20 s before)
  VWAP_d    s x (CME close - session VWAP) / CME ATR   VWAP_slope s x VWAP change over 15 min / CME ATR   VWAP_x5  crossed VWAP in 5 min
CONTROL  the same second of the minute, 1-20 whole minutes before / after, his side, none within 60 s of a click (so the forming candle is
  exactly as old as at his click). Rank of his value among them (0.5 = ordinary), Wilcoxon on the ranks, Holm over the 11 features.
  Directional features also: share of his clicks with the feature > 0 (his side WITH it) - binomial against 50%.
RULES ANYONE COULD RUN (every minute 10:00-15:59 New York at second 14, all tick days; +-7 race at the Exness quote, break-even 50%;
  tune = the first 60% of days, holdout = the rest)
  R1 a forming candle of >= 0.5 ATR that is DECELERATING (DECEL < log 0.5 and TR_ratio < 0): FADE it.   R2 the same, FOLLOW it.
  R3 |VWAP_d| >= 1.5 ATR: trade back TOWARD VWAP.                                                           R4 the same, AWAY from it.

REGISTERED BEFORE THE FIRST RUN (2026-11-22)
  F1  No feature survives Holm (all adjusted p > 0.05); every mean rank within 0.38-0.62.                                     (75%)
  F2  His side agrees with the forming candle's direction (FC_move > 0) on 40-60% of his clicks - no consistent fade or follow.  (70%)
  F3  His side vs VWAP: the share with VWAP_d > 0 (buying above / selling below VWAP) is 40-60%.                                  (70%)
  F4  Tick pace before his click (TR_ratio, TR_level) ranks 0.40-0.60 - he does not click on a slowing (or a speeding) tape.      (60%)
  F5  R1-R4 all win under 55% on BOTH halves, i.e. none clears the spread on both.                                              (80%)
  If F1-F5 hold, the forming candle, the last seconds of the tape and VWAP are not his trigger or his side.

RESULT (2026-11-22, logs/his_forming_vwap.txt, logs/his_forming_vwap_rows.csv) - THE FORMING CANDLE, THE LAST SECONDS OF THE TAPE AND
  SESSION VWAP ARE ORDINARY AT HIS CLICKS. F1-F5 right.
  46 clicks (42 statement + 4 October), all with CME VWAP; 30-40 same-second controls each. Mean ranks 0.436-0.516 on all 11 features, smallest
  Holm-adjusted p 0.925 (VWAP_d: rank 0.437, raw p 0.084, a faint lean to buying below / selling above VWAP compared with the minutes around).
  His side WITH the forming candle 22 of 43 (51%), with the last 10 s 24 of 46, buying above / selling below VWAP 23 of 46 (50%); tick pace in
  the last 10 s vs the 20 s before ranks 0.436, the pace level 0.492, the price deceleration 0.516 - he does not click on a slowing tape.
  Rules at second 14 of every minute (225 days, 73,920 moments): fading a decelerating forming candle 35.5% / 50.0% (172 / 64 trades),
  following it 33.3% / 32.8%, toward VWAP 35.5% / 39.2%, away 34.4% / 37.3% - the spread's baseline (a random side wins ~35-38% of +-7 races at
  the quote), none near 50%. His clicks: R1's setup at 1 of 46; R3's at 42 (the 1.5-ATR distance is common) with his side toward VWAP 22.

    python -m backtest.his_forming_vwap
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_forming_vwap.txt"
FEATS = ["FC_move", "FC_range", "FC_loc", "TR_ratio", "TR_level", "V10", "V30", "DECEL", "VWAP_d", "VWAP_slope", "VWAP_x5"]
DIRECTIONAL = ["FC_move", "FC_loc", "V10", "V30", "VWAP_d", "VWAP_slope"]


class Day:
    """One New York day: Exness ticks (seconds since 09:30), their 1-minute bars, and the CME session-VWAP arrays."""

    def __init__(self, d, ts, mid, spr, cme):
        self.d, self.ts, self.mid, self.spr = d, ts, mid, spr
        k = np.floor(ts / 60).astype(np.int64)
        st = np.r_[0, np.flatnonzero(np.diff(k)) + 1]
        en = np.r_[st[1:] - 1, len(ts) - 1]
        self.mk = k[st]
        o, c = mid[st], mid[en]
        h, l = np.maximum.reduceat(mid, st), np.minimum.reduceat(mid, st)
        pc = np.r_[o[0], c[:-1]]
        self.tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))
        self.rate = len(ts) / 36000.0
        self.cme = cme

    def at(self, x):
        i = np.searchsorted(self.ts, x, side="right") - 1
        return self.mid[i] if i >= 0 else np.nan

    def features(self, t, s):
        ts, mid = self.ts, self.mid
        i = np.searchsorted(ts, t, side="right") - 1
        if i < 1:
            return None
        k = int(t // 60)
        nc = np.searchsorted(self.mk, k)                       # closed minutes before the forming one
        if nc < 5:
            return None
        atr = self.tr[max(0, nc - 14):nc].mean()
        if not np.isfinite(atr) or atr <= 0:
            return None
        p = mid[i]
        j0 = np.searchsorted(ts, 60 * k, side="left")
        op = mid[j0 - 1] if j0 >= 1 else mid[0]
        seg = mid[j0:i + 1] if i >= j0 else np.array([p])
        hi, lo = max(seg.max(), op), min(seg.min(), op)
        loc = (p - lo) / (hi - lo) if hi > lo else 0.5
        f = dict(FC_move=s * (p - op) / atr, FC_range=(hi - lo) / atr, FC_loc=loc if s > 0 else 1 - loc)
        n10 = i + 1 - np.searchsorted(ts, t - 10, side="right")
        n20 = np.searchsorted(ts, t - 10, side="right") - np.searchsorted(ts, t - 30, side="right")
        f["TR_ratio"] = np.log((n10 / 10 + 0.05) / (n20 / 20 + 0.05))
        f["TR_level"] = (n10 / 10) / self.rate
        v10 = p - self.at(t - 10)
        v30 = self.at(t - 10) - self.at(t - 30)
        f["V10"], f["V30"] = s * v10 / atr, s * v30 / atr
        f["DECEL"] = np.log((abs(v10) / 10 + 0.01) / (abs(v30) / 20 + 0.01))
        f["raw_fc"] = np.sign(p - op) * abs(f["FC_move"])          # unsigned-by-side forming move in ATR (for the rules)
        if self.cme is not None and k >= 16:
            c, rv, atr_c = self.cme
            if k <= len(c) and np.isfinite(rv[k - 1]) and np.isfinite(atr_c[k - 1]) and atr_c[k - 1] > 0:
                f["VWAP_d"] = s * (c[k - 1] - rv[k - 1]) / atr_c[k - 1]
                f["VWAP_slope"] = s * (rv[k - 1] - rv[k - 16]) / atr_c[k - 1]
                d5 = np.sign(c[k - 6:k] - rv[k - 6:k])
                f["VWAP_x5"] = float(len(np.unique(d5[d5 != 0])) > 1)
                f["raw_vw"] = (c[k - 1] - rv[k - 1]) / atr_c[k - 1]
        return f


def cme_session(bars: dict, d: pd.Timestamp):
    """(close, running VWAP, ATR) per minute from 09:30 New York for NY day d, or None."""
    B = bars.get(d)
    if B is None:
        return None
    open_utc = (d + pd.Timedelta(hours=9, minutes=30)).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None)
    i0 = int((open_utc - d) / pd.Timedelta(minutes=1))
    X = B[i0:i0 + 600]
    o, h, l, c, v = (X[:, j] for j in range(5))
    tp = (h + l + c) / 3
    cv = np.cumsum(v)
    rv = np.where(cv > 0, np.cumsum(tp * v) / np.where(cv > 0, cv, 1), np.nan)
    pcl = np.r_[B[i0 - 1, 3], c[:-1]]
    tr = np.maximum(h - l, np.maximum(np.abs(h - pcl), np.abs(l - pcl)))
    trb = np.r_[B[i0 - 14:i0, 1] - B[i0 - 14:i0, 2], tr]
    atr = pd.Series(trb).rolling(14).mean().to_numpy()[14:]
    return c, rv, atr


def rank(v, arr):
    arr = np.asarray(arr, float)
    arr = arr[np.isfinite(arr)]
    return (np.sum(arr < v) + 0.5 * np.sum(arr == v)) / len(arr) if len(arr) else np.nan


def holm(p):
    p = np.asarray(p, float)
    o = np.argsort(p)
    adj = np.empty_like(p)
    run = 0.0
    for r, i in enumerate(o):
        run = max(run, (len(p) - r) * p[i])
        adj[i] = min(1.0, run)
    return adj


def main():
    from backtest.his_copy_delay import net_race
    from backtest.his_copy_surface import trades
    from backtest.his_moment_detector import load_bars
    x = trades()
    old = pickle.loads((DATA / "ustec_tick_days.pkl").read_bytes())
    fresh = pickle.loads((DATA / "fresh" / "ustec_tick_days_fresh.pkl").read_bytes())
    cache = {k: v for k, v in fresh.items() if v is not None}
    cache.update({k: v for k, v in old.items() if v is not None})
    del old, fresh
    days = sorted(cache)
    bars = load_bars([d for d in days if d < pd.Timestamp("2026-10-30")])
    D = {}

    def day(d):
        if d not in D:
            ts, mid, spr = cache[d]
            D[d] = Day(d, ts, mid, spr, cme_session(bars, d))
        return D[d]

    # 1. his clicks against same-second controls
    rows = []
    for r in x.itertuples():
        if r.d not in cache or not (0 <= r.t <= 35400):
            continue
        dd = day(r.d)
        f = dd.features(r.t, r.s)
        if f is None:
            continue
        others = x[x.d == r.d].t.to_numpy()
        C = []
        for m in list(range(-20, 0)) + list(range(1, 21)):
            u = r.t + 60 * m
            if u < 0 or u > 35400 or np.min(np.abs(others - u)) < 60:
                continue
            g = dd.features(u, r.s)
            if g is not None:
                C.append(g)
        C = pd.DataFrame(C)
        row = dict(d=r.d, t=r.t, s=r.s, src=r.src, n_ctl=len(C), **{f"v_{k}": f.get(k, np.nan) for k in FEATS})
        for k in FEATS:
            row[f"r_{k}"] = rank(f[k], C[k]) if k in f and k in C else np.nan
        rows.append(row)
    R = pd.DataFrame(rows)
    L = [f"backtest/his_forming_vwap.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC (s109); his clicks with Exness ticks {len(R)} "
         f"(statement {int((R.src == 'statement').sum())}, October {int((R.src == 'new').sum())}), with CME VWAP {int(R.v_VWAP_d.notna().sum())}; "
         f"same-second controls per click {R.n_ctl.min()}-{R.n_ctl.max()}", "",
         "1. HIS CLICK AMONG THE SAME SECOND OF THE OTHER MINUTES OF HIS SITTING (rank 0.5 = ordinary; Holm over the 11 features)",
         f"  {'feature':<11}{'n':>4}{'his median':>12}{'mean rank':>11}{'Wilcoxon p':>12}{'Holm p':>9}{'his way (> 0)':>16}{'binom p':>9}"]
    P, out = [], {}
    for k in FEATS:
        v = R[f"r_{k}"].dropna().to_numpy()
        p = stats.wilcoxon(v - 0.5).pvalue if len(v) > 5 and np.any(v != 0.5) else np.nan
        P.append(p)
        out[k] = (len(v), np.median(R[f"v_{k}"].dropna()), v.mean(), p)
    adj = holm(np.nan_to_num(P, nan=1.0))
    AG = {}
    for j, k in enumerate(FEATS):
        n, med, mr, p = out[k]
        ag = bp = ""
        if k in DIRECTIONAL:
            vv = R[f"v_{k}"].dropna()
            vv = vv[vv != (0.5 if k == "FC_loc" else 0)]
            pos = int((vv > (0.5 if k == "FC_loc" else 0)).sum())
            AG[k] = (pos, len(vv))
            ag = f"{pos} of {len(vv)} ({pos / max(len(vv), 1):.0%})"
            bp = f"{stats.binomtest(pos, len(vv), 0.5).pvalue:.3f}" if len(vv) else ""
        L.append(f"  {k:<11}{n:>4}{med:>12.3f}{mr:>11.3f}{p:>12.3f}{adj[j]:>9.3f}{ag:>16}{bp:>9}")
    # 2. the rules on every day
    moments = []
    for d in days:
        dd = day(d)
        for k in range(30, 360):
            t = 60 * k + 14
            f = dd.features(t, 1)
            if f is None:
                continue
            moments.append((d, t, f))
    cut = days[int(len(days) * 0.6)]
    L += ["", f"2. RULES AT SECOND 14 OF EVERY MINUTE 10:00-15:59 NEW YORK ({len(days)} tick days, {len(moments):,} moments; tune = days before "
          f"{cut:%Y-%m-%d}); +-7 race at the Exness quote, 50% = break-even"]
    RES = {}
    for name, cond, side in (
            ("R1 fade a decelerating forming candle", lambda f: abs(f["raw_fc"]) >= 0.5 and f["DECEL"] < np.log(0.5) and f["TR_ratio"] < 0,
             lambda f: -np.sign(f["raw_fc"])),
            ("R2 follow it", lambda f: abs(f["raw_fc"]) >= 0.5 and f["DECEL"] < np.log(0.5) and f["TR_ratio"] < 0, lambda f: np.sign(f["raw_fc"])),
            ("R3 toward VWAP (|d| >= 1.5 ATR)", lambda f: "raw_vw" in f and abs(f["raw_vw"]) >= 1.5, lambda f: -np.sign(f["raw_vw"])),
            ("R4 away from VWAP", lambda f: "raw_vw" in f and abs(f["raw_vw"]) >= 1.5, lambda f: np.sign(f["raw_vw"]))):
        res = {"tune": [], "hold": []}
        for d, t, f in moments:
            if not cond(f):
                continue
            sd = int(side(f))
            if sd == 0:
                continue
            ts, mid, spr = cache[d]
            w = net_race(ts, mid, spr, t, sd)
            if w is not None:
                res["tune" if d < cut else "hold"].append(w)
        RES[name] = res
        L.append(f"  {name:<40} tune {np.mean(res['tune']):.1%} of {len(res['tune']):>5}   holdout {np.mean(res['hold']):.1%} of {len(res['hold']):>5}")
    # his clicks under the rules
    hits = []
    for r in R.itertuples():
        f = day(r.d).features(r.t, 1)
        if f is None:
            continue
        r1 = abs(f["raw_fc"]) >= 0.5 and f["DECEL"] < np.log(0.5) and f["TR_ratio"] < 0
        r3 = "raw_vw" in f and abs(f["raw_vw"]) >= 1.5
        hits.append((r1, r1 and -np.sign(f["raw_fc"]) == r.s, r3, r3 and -np.sign(f["raw_vw"]) == r.s))
    H = np.array(hits, bool)
    L += [f"  his {len(H)} clicks: R1's condition met at {int(H[:, 0].sum())} (fade side = his side at {int(H[:, 1].sum())}); R3's at "
          f"{int(H[:, 2].sum())} (toward-VWAP side = his side at {int(H[:, 3].sum())})"]
    # predictions
    mr = {k: out[k][2] for k in FEATS}
    f1 = all(a > 0.05 for a in adj) and all(0.38 <= m <= 0.62 for m in mr.values() if np.isfinite(m))
    fc = AG["FC_move"][0] / AG["FC_move"][1]
    vw = AG["VWAP_d"][0] / AG["VWAP_d"][1]
    f4 = all(0.40 <= mr[k] <= 0.60 for k in ("TR_ratio", "TR_level"))
    f5 = all(not (np.mean(v["tune"]) >= 0.55 and np.mean(v["hold"]) >= 0.55) for v in RES.values())
    L += ["", "PREDICTIONS",
          f"  F1 no feature survives Holm (min adjusted p {adj.min():.3f}) and mean ranks in 0.38-0.62 ({min(mr.values()):.3f}-{max(mr.values()):.3f}) -> "
          f"{'RIGHT' if f1 else 'WRONG'}",
          f"  F2 his side with the forming candle 40-60% ({fc:.0%}) -> {'RIGHT' if 0.40 <= fc <= 0.60 else 'WRONG'}",
          f"  F3 buying above / selling below VWAP 40-60% ({vw:.0%}) -> {'RIGHT' if 0.40 <= vw <= 0.60 else 'WRONG'}",
          f"  F4 tick pace ranks 0.40-0.60 (TR_ratio {mr['TR_ratio']:.3f}, TR_level {mr['TR_level']:.3f}) -> {'RIGHT' if f4 else 'WRONG'}",
          f"  F5 no rule >= 55% on both halves -> {'RIGHT' if f5 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    R.to_csv(ROOT / "logs" / "his_forming_vwap_rows.csv", index=False)
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
