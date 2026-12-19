"""Push atlas, step 2: can a NASDAQ push be seen coming - its TIMING and its DIRECTION - before it starts? (2026-12-19, his_strategy s218)

Why this design (s217): no knowledge of where the price will be at a fixed time can make his record; only knowing which way the next ~7-10
point SWING goes can. So the target here is the PUSH as an event: from the decision second k (entry at k+2), does the mid make a 7-point
first passage within 90 s (TIMING), and which way (DIRECTION)? Every 10th second of every 2026 tick day, 04:05-16:00 New York, ~110
causal inputs (only seconds <= k): NASDAQ moves 1 s .. 1 h, tick pace and acceleration, mid up/down ticks, bid vs ask update counts,
spread, wiggle, range position 2 min .. 1 h, session and prior-day high / low, round numbers, time of day, a causal 7-point zigzag (current
leg, its size, age, retrace, the previous leg, swings in the last 30 min), and S&P / Dow / DAX / STOXX 50 / NVIDIA / dollar index moves
with NASDAQ's lead over the S&P.

Tests (cross-fitted: learn Jan-Jun -> test Jul-Dec and the reverse; his clicks are scored by the half that did not see them):
  A univariate scan: each input's direction AUC on push moments and timing AUC on all moments, both halves, same sign required
  B direction model (gradient boosting) on push moments: AUC, accuracy of the surest 10 / 1 / 0.1%
  C timing model on all moments: AUC
  D combined: the surest moments of (timing x direction), >= 60 s apart: +-7 race (10 min) on the mid, against 65% needed at the spread
  E his 70 clicks: does the direction model agree with his side; where does the timing score put his click inside his own sitting
  F power: the same pipeline with a planted input that knows the direction 80% of the time on 3% of push moments must find it

Predictions registered before the first run (2026-12-19):
  P1 timing is partly visible (AUC 0.60-0.75: pace, wiggle and time of day), as bursts were (s52)
  P2 direction is not: model AUC 0.50-0.53 on both halves; surest 1% under 58%
  P3 no univariate input has a direction AUC beyond 0.52 on both halves with the same sign
  P4 at his clicks the direction model agrees with his side 45-58%; his timing score sits near the middle of his sitting (0.45-0.65)
  P5 D: the surest 0.1% of moments win the +-7 race under 60% on the mid in both halves (no money)
  P6 the planted input is found (surest 1% >= 70% right)

RESULT (2026-12-19, 250 days 2026-01-02..12-18, 1,087,500 moments, 128 inputs; logs/push_atlas.txt):
  * A 7-point move within 90 s follows 72% of all moments (my quick one-day check said 44%: that was a quiet January day - wrong as a
    yearly figure). TIMING is very visible: wiggle over the last 5 min alone AUC 0.86 / 0.84; model 0.86 / 0.82 (top 1%: 100% pushes).
  * DIRECTION is not: best single input 0.507 / 0.505 (same sign both halves; wiggle, range, S&P 5-min move); model AUC 0.504 / 0.503;
    surest 1% 52.2% / 52.7%, surest 0.1% 52.5% / 58.5%. Combined best moments: race 50.6 / 49.8% (top 1%), 53.4 / 48.6% (0.1%),
    86% of 29 / 45% of 33 (0.01%: noise). Nothing near the 65% needed at the spread.
  * His clicks: a push followed 86% (all moments 72%); inside his own sitting his timing score is ordinary (rank 0.508, p 0.78) - his
    sittings are busy, his click is not timed beyond that by anything here; the model agrees with his side 35 of 69 (51%).
  * Power: a planted input right 80% on 3% of push moments is found (surest 1% 78.7%) - the null is not blindness.
  * A look-ahead of mine was caught by an automatic causality check before any result: other markets scaled by the whole day's median
    price. Fixed (current price ratio); the check then passed for every input at three times of day.
  Predictions: P1 wrong (timing is MORE visible, 0.82-0.86: it is volatility); P2-P6 right.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault("HIS_TICKS_EXT", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA = ROOT / "strategy_analysis" / "data" / "push_atlas"
LOG = ROOT / "logs" / "push_atlas.txt"
CACHE = ROOT / "strategy_analysis" / "data" / "push_atlas_rows.npz"
STEP, K0, PUSH_W, PUSH_K, RACE_W = 10, 300, 90, 7.0, 600
NQH = (1, 2, 3, 5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 300, 600, 900, 1800, 3600)
OTH = ("US500m", "US30m", "DE30m", "STOXX50m", "NVDAm", "DXYm")
OH = (5, 10, 30, 60, 300, 900)


def lag(x, h):
    y = np.full_like(x, np.nan, dtype=float)
    y[h:] = x[h:] - x[:-h]
    return y


def rsum(x, h):
    c = np.r_[0.0, np.cumsum(np.nan_to_num(x, nan=0.0))]
    y = np.full(len(x), np.nan)
    y[h - 1:] = c[h:] - c[:-h]
    return y


def zigzag(g, th=7.0):
    """causal zigzag: at each second, current leg direction, leg size (pivot -> extreme), retrace from the extreme, age since the pivot,
    age since the extreme, previous leg size, swings confirmed in the last 1800 s"""
    n = len(g)
    out = np.full((n, 7), np.nan)
    d, piv, pi, ext, ei, prev = 0, np.nan, 0, np.nan, 0, np.nan
    piv_times = []
    for i in range(n):
        x = g[i]
        if np.isnan(x):
            continue
        if np.isnan(piv):
            piv, pi, ext, ei = x, i, x, i
            continue
        if d == 0:
            if x - piv >= th:
                d, ext, ei = 1, x, i
            elif piv - x >= th:
                d, ext, ei = -1, x, i
        elif d == 1:
            if x > ext:
                ext, ei = x, i
            elif ext - x >= th:
                prev = ext - piv
                piv, pi, d, ext, ei = ext, ei, -1, x, i
                piv_times.append(i)
        else:
            if x < ext:
                ext, ei = x, i
            elif x - ext >= th:
                prev = ext - piv
                piv, pi, d, ext, ei = ext, ei, 1, x, i
                piv_times.append(i)
        while piv_times and piv_times[0] < i - 1800:
            piv_times.pop(0)
        out[i] = (d, ext - piv, x - ext, i - pi, i - ei, prev, len(piv_times))
    return out


def labels(g, ks):
    """push within PUSH_W after entry at k+2 (1 up / 0 down / -1 none) and the +-7 race within RACE_W (1 / 0 / -1)"""
    e = g[ks + 2]
    push = np.full(len(ks), -1)
    racy = np.full(len(ks), -1)
    for w, arr in ((PUSH_W, push), (RACE_W, racy)):
        open_ = np.ones(len(ks), bool)
        for o in range(1, w + 1):
            idx = np.minimum(ks + 2 + o, len(g) - 1)
            dv = g[idx] - e
            up, dn = open_ & (dv >= PUSH_K), open_ & (dv <= -PUSH_K)
            arr[up] = 1
            arr[dn] = 0
            open_ &= ~(up | dn)
            if not open_.any():
                break
    return push, racy


def day_features(z, prev):
    g = z["nq_mid"]
    n = len(g)
    F = {}
    for h in NQH:
        F[f"nq_r{h}"] = lag(g, h)
    cnt = z["nq_cnt"].astype(float)
    for h in (5, 10, 30, 60, 300, 600):
        F[f"nq_pace{h}"] = rsum(cnt, h) / h
    F["nq_acc5_60"] = F["nq_pace5"] / (F["nq_pace60"] + 1e-6)
    F["nq_acc10_60"] = F["nq_pace10"] / (F["nq_pace60"] + 1e-6)
    F["nq_acc60_600"] = F["nq_pace60"] / (F["nq_pace600"] + 1e-6)
    ad = np.abs(np.r_[0, np.diff(g)])
    for h in (10, 30, 60, 300):
        F[f"nq_tv{h}"] = rsum(ad, h)
        F[f"nq_eff{h}"] = np.abs(F[f"nq_r{h}"]) / (F[f"nq_tv{h}"] + 1e-6)
    up, dn = z["nq_up"].astype(float), z["nq_dn"].astype(float)
    bch, ach = z["nq_bidch"].astype(float), z["nq_askch"].astype(float)
    for h in (5, 10, 30, 60):
        F[f"nq_flow{h}"] = (rsum(up, h) - rsum(dn, h)) / (rsum(up, h) + rsum(dn, h) + 1)
        F[f"nq_quote{h}"] = (rsum(bch, h) - rsum(ach, h)) / (rsum(bch, h) + rsum(ach, h) + 1)
    sp = z["nq_spr"].astype(float)
    F["nq_spr"] = sp
    F["nq_spr_chg"] = sp - rsum(sp, 60) / 60
    s = pd.Series(g)
    for h in (120, 300, 900, 3600):
        hi, lo = s.rolling(h, min_periods=h // 2).max().to_numpy(), s.rolling(h, min_periods=h // 2).min().to_numpy()
        F[f"nq_pos{h}"] = (g - lo) / (hi - lo + 1e-6)
        F[f"nq_rng{h}"] = hi - lo
    F["nq_d_hi_s"], F["nq_d_lo_s"] = np.fmax.accumulate(np.nan_to_num(g, nan=-1e9)) - g, g - np.fmin.accumulate(np.nan_to_num(g, nan=1e9))
    o = 5 * 3600 + 1800 - 1                                         # 09:30 index
    rth = np.full(n, np.nan)
    rth_hi, rth_lo = rth.copy(), rth.copy()
    if n > o:
        rth_hi[o:] = np.fmax.accumulate(np.nan_to_num(g[o:], nan=-1e9))
        rth_lo[o:] = np.fmin.accumulate(np.nan_to_num(g[o:], nan=1e9))
    F["nq_d_rthhi"], F["nq_d_rthlo"] = rth_hi - g, g - rth_lo
    if prev is not None:
        pg = prev["nq_mid"][o:o + 6 * 3600 + 1800]
        F["nq_d_pdh"], F["nq_d_pdl"], F["nq_d_pdc"] = np.nanmax(pg) - g, g - np.nanmin(pg), g - pg[~np.isnan(pg)][-1]
    else:
        F["nq_d_pdh"] = F["nq_d_pdl"] = F["nq_d_pdc"] = np.full(n, np.nan)
    for m in (25, 50, 100):
        F[f"nq_round{m}"] = (g % m) / m
    k = np.arange(n)
    F["tod"] = k.astype(float)
    F["sec_in_min"] = ((k + 1) % 60).astype(float)
    F["min_in_hr"] = (((k + 1) // 60) % 60).astype(float)
    zz = zigzag(g)
    for j, nm in enumerate(("zz_dir", "zz_leg", "zz_retr", "zz_age_piv", "zz_age_ext", "zz_prev", "zz_swings30")):
        F[nm] = zz[:, j]
    F["zz_retr_frac"] = -F["zz_retr"] * np.sign(F["zz_dir"]) / (np.abs(F["zz_leg"]) + 1e-6)
    for sym in OTH:
        x = z[f"{sym}_mid"]
        for h in OH:
            F[f"{sym}_r{h}"] = lag(x, h) * (g / x)     # in NASDAQ points at the CURRENT price ratio (a whole-day median looked ahead; caught by the causality check)
        F[f"{sym}_pace60"] = rsum(z[f"{sym}_cnt"].astype(float), 60) / 60
    for h in OH:
        F[f"nq_vs_sp{h}"] = F[f"nq_r{h}"] - F[f"US500m_r{h}"]
        F[f"nq_vs_dj{h}"] = F[f"nq_r{h}"] - F[f"US30m_r{h}"]
    return F


def build():
    files = sorted(DATA.glob("2026-*.npz"))
    rows, names = [], None
    prev = None
    meta = []
    for fi, f in enumerate(files):
        z = dict(np.load(f))
        g = z["nq_mid"]
        F = day_features(z, prev)
        prev = z
        ks = np.arange(K0, len(g) - RACE_W - 5, STEP)
        push, racy = labels(g, ks)
        if names is None:
            names = list(F)
        M = np.column_stack([F[c][ks] for c in names]).astype(np.float32)
        rows.append(M)
        meta.append(np.column_stack([np.full(len(ks), fi), ks, push, racy]))
        if fi % 20 == 0:
            print(f"  {f.stem}: rows {sum(len(r) for r in rows):,}", flush=True)
    X = np.vstack(rows)
    Mt = np.vstack(meta).astype(np.int32)
    np.savez(CACHE, X=X, meta=Mt, names=np.array(names), days=np.array([f.stem for f in files]))
    return X, Mt, names, [f.stem for f in files]


def his_rows(names, days):
    from backtest.his_decompose import trades
    T = trades()
    out = []
    prev = None
    cache = {}
    for r in T.itertuples():
        day = str(pd.Timestamp(r.d).date())
        if day not in days:
            continue
        fi = days.index(day)
        if day not in cache:
            z = dict(np.load(DATA / f"{day}.npz"))
            pz = dict(np.load(DATA / f"{days[fi - 1]}.npz")) if fi > 0 else None
            cache[day] = (z, day_features(z, pz))
        z, F = cache[day]
        k = int(np.floor(5.5 * 3600 + r.t)) - 1
        if not (K0 <= k < len(z["nq_mid"]) - RACE_W - 5):
            continue
        sit = np.arange(max(K0, k - 1200), min(len(z["nq_mid"]) - RACE_W - 5, k + 1201), STEP)
        sit = sit[np.abs(sit - k) >= 60]
        xs = np.column_stack([F[c][np.r_[k, sit]] for c in names]).astype(np.float32)
        push, racy = labels(z["nq_mid"], np.r_[k, sit])
        out.append(dict(day=day, fi=fi, k=k, s=r.s, X=xs, push=push, racy=racy))
    return out


def auc(y, p):
    from sklearn.metrics import roc_auc_score
    ok = ~np.isnan(p)
    return roc_auc_score(y[ok], p[ok]) if ok.sum() > 50 and len(np.unique(y[ok])) == 2 else np.nan


def main():
    from sklearn.ensemble import HistGradientBoostingClassifier as HGB
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    t0 = time.time()
    if CACHE.exists() and "--rebuild" not in sys.argv:
        Z = np.load(CACHE, allow_pickle=True)
        X, Mt, names, days = Z["X"], Z["meta"], list(Z["names"]), list(Z["days"])
    else:
        X, Mt, names, days = build()
    fi, ks, push, racy = Mt.T
    half = np.array([d >= "2026-07-01" for d in days])[fi]
    pr(f"days {len(days)} ({days[0]} .. {days[-1]}), moments {len(X):,}, inputs {len(names)}; push (7 pts within {PUSH_W} s) at "
       f"{np.mean(push >= 0) * 100:.1f}% of moments, up {np.mean(push[push >= 0] == 1) * 100:.1f}% of those  [{time.time() - t0:.0f}s]")

    # A. univariate
    pr("\nA. EACH INPUT ALONE. direction AUC on push moments (0.5 = none) and timing AUC (push yes/no) on all moments, H1 | H2")
    pm = push >= 0
    yt = pm.astype(int)
    res = []
    for j, c in enumerate(names):
        x = X[:, j].astype(float)
        a1, a2 = auc(push[pm & ~half], x[pm & ~half]), auc(push[pm & half], x[pm & half])
        t1, t2 = auc(yt[~half][::3], x[~half][::3]), auc(yt[half][::3], x[half][::3])
        res.append((c, a1, a2, t1, t2))
    R = pd.DataFrame(res, columns=["input", "dir_H1", "dir_H2", "tim_H1", "tim_H2"])
    R["dir_min"] = np.where(np.sign(R.dir_H1 - .5) == np.sign(R.dir_H2 - .5), np.minimum(abs(R.dir_H1 - .5), abs(R.dir_H2 - .5)), 0)
    R["tim_min"] = np.where(np.sign(R.tim_H1 - .5) == np.sign(R.tim_H2 - .5), np.minimum(abs(R.tim_H1 - .5), abs(R.tim_H2 - .5)), 0)
    pr("   top 15 for DIRECTION (same sign both halves, ranked by the weaker half):")
    for r in R.sort_values("dir_min", ascending=False).head(15).itertuples():
        pr(f"     {r.input:<18} {r.dir_H1:.3f} | {r.dir_H2:.3f}")
    pr("   top 10 for TIMING:")
    for r in R.sort_values("tim_min", ascending=False).head(10).itertuples():
        pr(f"     {r.input:<18} {r.tim_H1:.3f} | {r.tim_H2:.3f}")

    # B/C. models
    P_dir, P_tim = np.full(len(X), np.nan), np.full(len(X), np.nan)
    models = {}
    for h in (False, True):
        tr, te = half != h, half == h
        md = HGB(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=400, l2_regularization=1.0, random_state=1)
        md.fit(X[tr & pm], push[tr & pm])
        P_dir[te] = md.predict_proba(X[te])[:, 1]
        sub = np.flatnonzero(tr)[::2]
        mt = HGB(max_iter=200, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=400, random_state=1)
        mt.fit(X[sub], yt[sub])
        P_tim[te] = mt.predict_proba(X[te])[:, 1]
        models[h] = (md, mt)
        pr(f"   fitted half {'H2' if h else 'H1'} as test  [{time.time() - t0:.0f}s]")
    pr("\nB. DIRECTION MODEL on push moments (tested on the half it did not learn)")
    for h, nm in ((False, "H1"), (True, "H2")):
        m = pm & (half == h)
        y, p = push[m], P_dir[m]
        conf = np.abs(p - .5)
        line = f"   {nm}: AUC {auc(y, p):.3f}"
        for q in (10, 1, 0.1):
            sel = conf >= np.percentile(conf, 100 - q)
            line += f" | surest {q}%: {np.mean((p[sel] > .5) == (y[sel] == 1)) * 100:.1f}% of {sel.sum()}"
        pr(line)
    pr("\nC. TIMING MODEL (a push starts within 90 s?)")
    for h, nm in ((False, "H1"), (True, "H2")):
        m = half == h
        pr(f"   {nm}: AUC {auc(yt[m], P_tim[m]):.3f}; push rate in its top 1% {np.mean(yt[m][P_tim[m] >= np.percentile(P_tim[m], 99)]) * 100:.0f}% vs {yt[m].mean() * 100:.0f}% overall")

    pr("\nD. COMBINED - surest moments of timing x direction confidence, >= 60 s apart: +-7 race in 10 min on the mid (65% needed at the spread)")
    score = P_tim * np.abs(P_dir - .5)
    for h, nm in ((False, "H1"), (True, "H2")):
        m = np.flatnonzero(half == h)
        for q in (1, 0.1, 0.01):
            cut = np.percentile(score[m], 100 - q)
            sel = m[score[m] >= cut]
            keep, last = [], (-1, -10**9)
            for i in sel[np.argsort(fi[sel] * 10**6 + ks[sel])]:
                if fi[i] != last[0] or ks[i] - last[1] >= 60:
                    keep.append(i)
                    last = (fi[i], ks[i])
            keep = np.array(keep)
            ok = keep[racy[keep] >= 0]
            win = (racy[ok] == 1) == (P_dir[ok] > .5)
            pr(f"   {nm} top {q}%: {len(ok)} trades, race won {win.mean() * 100:.1f}%")

    pr("\nE. HIS CLICKS (scored by the model of the half that did not see them)")
    H = his_rows(names, days)
    agree, tim_rank, dir_rank, his_push = [], [], [], []
    for z in H:
        hh = z["day"] >= "2026-07-01"
        md, mt = models[hh]
        pdv = md.predict_proba(z["X"])[:, 1]
        ptv = mt.predict_proba(z["X"])[:, 1]
        agree.append((pdv[0] > .5) == (z["s"] > 0))
        tim_rank.append(np.mean(ptv[1:] < ptv[0]))
        sdir = z["s"] * (pdv - .5)
        dir_rank.append(np.mean(sdir[1:] < sdir[0]))
        his_push.append(z["push"][0])
    agree, tim_rank, dir_rank = np.array(agree), np.array(tim_rank), np.array(dir_rank)
    from scipy import stats
    pr(f"   clicks scored {len(H)}; a push followed his click {np.mean(np.array(his_push) >= 0) * 100:.0f}% (all moments {np.mean(push >= 0) * 100:.0f}%)")
    pr(f"   direction model agrees with his side {agree.sum()} of {len(agree)} ({agree.mean() * 100:.0f}%), binomial p {stats.binomtest(int(agree.sum()), len(agree)).pvalue:.2f}")
    pr(f"   his click's TIMING score vs his own sitting: mean rank {tim_rank.mean():.3f} (0.5 = ordinary), Wilcoxon p {stats.wilcoxon(tim_rank - .5).pvalue:.2g}")
    pr(f"   model's lean toward HIS side at his click vs the same side at his sitting's other moments: mean rank {dir_rank.mean():.3f}, p {stats.wilcoxon(dir_rank - .5).pvalue:.2g}")

    pr("\nF. POWER: plant an input right 80% of the time on 3% of push moments (noise elsewhere); same direction pipeline")
    rng = np.random.default_rng(5)
    plant = rng.normal(0, 1, len(X)).astype(np.float32)
    lucky = pm & (rng.random(len(X)) < .03)
    plant[lucky] = np.where(rng.random(lucky.sum()) < .8, push[lucky] * 2 - 1, 1 - push[lucky] * 2) * 4.0
    Xp = np.column_stack([X, plant])
    for h, nm in ((False, "H1"),):
        tr, te = half != h, half == h
        md = HGB(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=400, l2_regularization=1.0, random_state=1)
        md.fit(Xp[tr & pm], push[tr & pm])
        m = te & pm
        p = md.predict_proba(Xp[m])[:, 1]
        conf = np.abs(p - .5)
        sel = conf >= np.percentile(conf, 99)
        pr(f"   {nm}: AUC {auc(push[m], p):.3f}; surest 1%: {np.mean((p[sel] > .5) == (push[m][sel] == 1)) * 100:.1f}% of {sel.sum()}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    pr(f"[done {time.time() - t0:.0f}s]")


if __name__ == "__main__":
    main()
