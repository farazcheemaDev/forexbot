"""s138 - The burst and what comes after it: when he clicks, and which way (2026-12-11)

THE USER (2026-12-11): "do all the necessary tests, we won't stop until we find something solid". The expert read of all 57 chart
pages (chat): he is a US-session tape scalper who trades the SECOND PHASE - after a burst, while the market digests it - and flips
side on the same picture within seconds. Every chart test is blind there. This reads the burst and its aftermath on the Exness tick
mid, second by second (the last value at or before each second), 09:30-19:30 New York (pre-market clicks have no ticks).

DEFINITIONS at decision second t
  r30(u) = mid(u) - mid(u - 30); sd = std of r30 over the 60 min before t (every 5th second)
  BURST  the most recent second u in [t - 1800, t - 5] with |r30(u)| >= 2.5 sd; its direction b = sign(r30(u)); size = |r30(u)|
  AGE    t - u (seconds since the burst);  N30 = number of separate bursts (>= 60 s apart) in the last 30 min
  RETRACE  how much of the burst has been given back since: (extreme reached in b's direction from u to t  -  mid(t)) x b / size,
           so 0 = at the burst's extreme, 1 = all of it given back
  V10    mid(t) - mid(t - 10) in units of sd (the last 10 s)
  BIG5   seconds since the day's largest 5-minute move so far (since 09:30)
QUESTIONS
  WHEN  W1 AGE, W2 N30, W3 RETRACE, W4 BIG5, W5 |V10|: his clicks vs (i) the same sitting (whole minutes +-2..20 away) and
        (ii) other weekdays at the same clock time (+-30 min, every 10 min): rank (0.5 = ordinary), Mann-Whitney p
  SIDE  S1 follow the last burst (side = b); S2 S1 split by RETRACE terciles (held / half back / given back); S3 S1 split by AGE
        (< 2 min / 2-10 min / > 10 min); S4 follow the last 10 s (side = sign V10)
  RULES each side reading as a trade every 2 minutes on all tick days, his sittings out: the +-7 race on the mid and points after
        the half-spread (the cost of the quote)

REGISTERED (2026-12-11, before the run)
  K1 no WHEN feature differs at Holm < 0.05 against either control (10 comparisons)                                      (55%)
  K2 S1 and S4 agree with his side 40-60%                                                                                (70%)
  K3 no RETRACE or AGE subset has his agreement above 75% with n >= 10                                                   (70%)
  K4 every rule wins 47-53% of mid races and loses after the half-spread                                                 (85%)

RESULT (2026-12-11, logs/his_burst_phase.txt; 47 clicks with ticks, 916 same-sitting and 8,019 other-day moments, 225 tick days):
  K1-K4 RIGHT. WHEN: time since the last burst, bursts in the last 30 min, share of the burst given back, time since the day's biggest
  5-min move all ordinary (ranks 0.46-0.56, Holm 1.00). The one lean: the last 10 s are MORE active at his clicks (|move| 0.44 sd vs
  0.34 / 0.31, rank 0.58 / 0.61, p 0.050 / 0.011, Holm 0.45 / 0.11) - he clicks into moving seconds, but follows them 49% (S4).
  SIDE: following the last burst 49% overall and 38-52% in every retrace / age subset (controls 45-56%). RULES 49.2-50.1% of mid
  races on both halves, 43% after the half-spread.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_decompose import trades, ticks, holm

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_burst_phase.txt"
T_END = 36000


def grid(ts, mid):
    """mid at every whole second 0..T_END (last value at or before), NaN before the first tick."""
    s = np.arange(T_END + 1)
    k = np.searchsorted(ts, s, "right") - 1
    g = np.where(k >= 0, mid[np.clip(k, 0, None)], np.nan)
    return g


def day_state(g):
    r30 = np.full(len(g), np.nan)
    r30[30:] = g[30:] - g[:-30]
    r10 = np.full(len(g), np.nan)
    r10[10:] = g[10:] - g[:-10]
    r300 = np.full(len(g), np.nan)
    r300[300:] = g[300:] - g[:-300]
    return r30, r10, r300


def read(g, r30, r10, r300, t):
    if t < 1800 or t > T_END - 10 or not np.isfinite(g[t]):
        return None
    w = r30[t - 3600 if t >= 3600 else 30:t:5]
    w = w[np.isfinite(w)]
    if len(w) < 100:
        return None
    sd = w.std()
    seg = r30[t - 1800:t - 4]
    hit = np.flatnonzero(np.abs(seg) >= 2.5 * sd)
    out = dict(V10=r10[t] / sd if np.isfinite(r10[t]) else np.nan)
    big = r300[300:t + 1]
    out["BIG5"] = (t - (300 + int(np.nanargmax(np.abs(big))))) if np.isfinite(big).any() else np.nan
    if len(hit):
        u = t - 1800 + int(hit[-1])
        b = int(np.sign(r30[u]))
        size = abs(r30[u])
        ext = np.nanmax(g[u:t + 1] * b) * b
        out.update(AGE=t - u, b=b, RETRACE=(ext - g[t]) * b / size)
        hs = t - 1800 + hit
        out["N30"] = 1 + int(np.sum(np.diff(hs) >= 60))
    else:
        out.update(AGE=np.nan, b=0, RETRACE=np.nan, N30=0)
    return out


def race(g, t, s, spr_half=0.0):
    p = s * (g[t + 1:min(t + 601, len(g))] - g[t]) - spr_half
    up, dn = np.flatnonzero(p >= 7), np.flatnonzero(p <= -7)
    if not len(up) and not len(dn):
        return np.nan
    return 1.0 if len(up) and (not len(dn) or up[0] < dn[0]) else 0.0


def main():
    X, TK = trades(), ticks()
    rng = np.random.default_rng(138)
    X = X[(X.t >= 1800) & (X.t <= T_END - 700)]
    G = {}

    def day(d):
        if d not in G:
            v = TK.get(d)
            if v is None:
                G[d] = None
            else:
                g = grid(v[0], v[1])
                G[d] = (g, *day_state(g), float(np.median(v[2])))
        return G[d]

    H, CS, CA = [], [], []
    for r in X.itertuples():
        D = day(r.d)
        if D is None:
            continue
        t = int(r.t)
        q = read(*D[:4], t)
        if q is None:
            continue
        H.append(dict(side=r.s, won=race(D[0], t, r.s), **q))
        for m in rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False):
            qc = read(*D[:4], t + 60 * int(m))
            if qc:
                CS.append(dict(side=r.s, **qc))
    his_days = set(pd.Timestamp(d).normalize() for d in X.d)
    clock = X.t.astype(int).to_numpy()
    days = sorted(TK)
    for d in days:
        if pd.Timestamp(d).normalize() in his_days:
            continue
        D = day(d)
        if D is None:
            continue
        for t0 in rng.choice(clock, 6, replace=False):
            for off in range(-1800, 1801, 600):
                qc = read(*D[:4], int(t0) + off)
                if qc:
                    CA.append(qc)
    H, CS, CA = pd.DataFrame(H), pd.DataFrame(CS), pd.DataFrame(CA)
    out = [f"backtest/his_burst_phase.py - {len(H)} clicks with ticks (09:30-19:30 NY), {len(CS)} same-sitting, {len(CA)} other-day controls",
           "", "WHEN (rank of his value among controls; 0.5 = ordinary)",
           f"   {'feature':<44}{'his median':>11}{'sitting':>9}{'rank':>6}{'p':>7}{'other days':>11}{'rank':>6}{'p':>7}"]
    names = {"AGE": "seconds since the last burst", "N30": "bursts in the last 30 min", "RETRACE": "share of the last burst given back",
             "BIG5": "seconds since the day's biggest 5-min move", "aV10": "|last 10 s move| / sd"}
    for F in (H, CS, CA):
        F["aV10"] = F.V10.abs()
    ps, rows = [], []
    for k, nm in names.items():
        a = H[k].dropna()
        res = []
        for C in (CS, CA):
            b = C[k].dropna()
            rk = np.mean([(b < v).mean() + 0.5 * (b == v).mean() for v in a])
            p = stats.mannwhitneyu(a, b).pvalue
            ps.append(p)
            res.append((b.median(), rk, p))
        rows.append((nm, a.median(), res))
    hp = iter(holm(ps))
    for nm, med, res in rows:
        h1, h2 = next(hp), next(hp)
        out.append(f"   {nm:<44}{med:>11.2f}{res[0][0]:>9.2f}{res[0][1]:>6.2f}{res[0][2]:>7.3f}{res[1][0]:>11.2f}{res[1][1]:>6.2f}"
                   f"{res[1][2]:>7.3f}   Holm {h1:.2f} / {h2:.2f}")
    out += ["", "SIDE (his agreement; controls = the same side at same-sitting moments in the same subset)",
            f"   {'reading':<46}{'his':>16}{'controls':>10}{'p':>7}{'his race won':>14}"]

    def side_line(nm, mask_h, mask_c, call_h, call_c):
        h, c = H[mask_h], CS[mask_c]
        if not len(h):
            out.append(f"   {nm:<46}{'none':>16}")
            return
        ag = int((call_h[mask_h] == h.side).sum())
        cr = (call_c[mask_c] == c.side).mean() if len(c) else 0.5
        w = h.won.dropna()
        out.append(f"   {nm:<46}{ag:>6} of {len(h):<3}= {ag / len(h) * 100:3.0f}%{cr * 100:>9.0f}%"
                   f"{stats.binomtest(ag, len(h), min(max(cr, 1e-6), 1 - 1e-6)).pvalue:>7.2f}{int(w.sum()):>8}/{len(w)}")

    hb, cb = H.b != 0, CS.b != 0
    side_line("S1 follow the last burst", hb, cb, H.b, CS.b)
    for lo, hi, nm in ((-9, 0.33, "held (< 1/3 given back)"), (0.33, 0.67, "half given back"), (0.67, 99, "given back (> 2/3)")):
        side_line(f"S2 follow it, burst {nm}", hb & H.RETRACE.between(lo, hi, "left"), cb & CS.RETRACE.between(lo, hi, "left"), H.b, CS.b)
    for lo, hi, nm in ((0, 120, "< 2 min old"), (120, 600, "2-10 min old"), (600, 1e9, "> 10 min old")):
        side_line(f"S3 follow it, burst {nm}", hb & H.AGE.between(lo, hi, "left"), cb & CS.AGE.between(lo, hi, "left"), H.b, CS.b)
    sv_h, sv_c = np.sign(H.V10).astype(int), np.sign(CS.V10).astype(int)
    side_line("S4 follow the last 10 s", sv_h != 0, sv_c != 0, sv_h, sv_c)
    # rules on every tick day, his sittings out
    clicks = {}
    for r in X.itertuples():
        clicks.setdefault(pd.Timestamp(r.d).normalize(), []).append(int(r.t))
    R = {k: [] for k in ("S1 follow burst", "S2 follow held burst", "S2 fade given-back burst", "S3 follow fresh burst (< 2 min)",
                         "S4 follow last 10 s")}
    for k_, d in enumerate(days):
        D = day(d)
        if D is None:
            continue
        cl = clicks.get(pd.Timestamp(d).normalize(), [])
        hh = D[4] / 2
        for t in range(1800, T_END - 700, 120):
            if any(abs(t - x) <= 1200 for x in cl):
                continue
            q = read(*D[:4], t)
            if q is None:
                continue
            half = 0 if k_ < len(days) / 2 else 1
            calls = {"S4 follow last 10 s": int(np.sign(q["V10"])) if np.isfinite(q["V10"]) else 0}
            if q["b"]:
                calls["S1 follow burst"] = q["b"]
                if q["RETRACE"] < 0.33:
                    calls["S2 follow held burst"] = q["b"]
                if q["RETRACE"] >= 0.67:
                    calls["S2 fade given-back burst"] = -q["b"]
                if q["AGE"] < 120:
                    calls["S3 follow fresh burst (< 2 min)"] = q["b"]
            for k, s in calls.items():
                if s:
                    R[k].append((half, race(D[0], t, s), race(D[0], t, s, hh)))
    out += ["", f"RULES, every 2 min on {len(days)} tick days (his sittings out): +-7 race on the mid / after the half-spread",
            f"   {'rule':<36}{'calls':>8}{'mid race':>10}{'after spread':>14}{'   half1 / half2':>18}"]
    for k, v in R.items():
        a = np.array(v, float)
        a = a[np.isfinite(a[:, 1])]
        q = a[np.isfinite(a[:, 2]), 2]
        h1, h2 = (a[a[:, 0] == z, 1].mean() * 100 for z in (0, 1))
        out.append(f"   {k:<36}{len(a):>8}{a[:, 1].mean() * 100:>9.1f}%{q.mean() * 100:>13.1f}%{h1:>10.1f}% / {h2:.1f}%")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    sys.exit(main())
