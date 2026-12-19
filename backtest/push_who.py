"""Who pushes his pushes? Order flow during and after his pushes vs look-alike pushes in the same CME windows (2026-12-19, s222).

s221: once visible, his pushes keep going and look-alikes do not. This asks what the CME tape shows DURING the first 10 s of the push
(could a reactive trader see a difference?) and AFTER it (who supplies the follow-through: big NQ lots, small NQ lots, or retail-sized
MNQ?). Price: the push_atlas 1-s Exness grid (moves in the same second as NQ, s106). Flow: CME NQ and MNQ trades with aggressor side
(Databento, cached for the 31 windows around his clicks, strategy_analysis/data/nq_trades_windows.pkl / mnq_trades_his.pkl).

Events: HIS = his click; the push 'visible' point v = click + 10 s; side = his. LOOK-ALIKE = any second k in the same window with a move
of >= 3 points over the last 10 s (first trigger, 60 s dead time, >= 90 s from any of his clicks); v = k, side = the move's.
For each event, signed his-way contracts in (v-10, v] (START) and (v, v+90] (FOLLOW), split by NQ trade size 1 / 2-4 / 5-9 / 10+ lots
and MNQ 1-2 / 3-9 / 10+; plus the price continuation p[v+90] - p[v]. Compared: his vs all look-alikes, and vs look-alikes that ALSO
continued (>= +5 points in 90 s), so the follow-through comparison is not just 'his went further'.
Predictions (registered before the run): W1 his pushes continue far more than look-alikes (s221); W2 the START tape of his pushes is
ordinary against look-alikes (no bucket with Holm p < 0.05); W3 against look-alikes that also continued, his FOLLOW-through has the same
composition (big-lot share within +-10 points).

RESULT (2026-12-19, 30 windows, 45 of his pushes, 1,041 look-alikes, ordinary moments for path matching; logs/push_who.txt):
  * W1: after the visible point his pushes go on +7.2 points in 90 s, look-alikes -0.1. But his had moved only +2.0 by 10 s (look-alikes
    +5.1, selected for >= 3), so the raw START differences (his smaller, Holm p 0.00) are that selection, not a signal.
  * PATH-MATCHED (ordinary moments with the same first 10 s, and for the follow-through the same next 90 s): every bucket ordinary - NQ 1 /
    2-4 / 5-9 / 10+ lots and MNQ 1-2 / 3-9 / 10+, START and FOLLOW, ranks 0.43-0.51, smallest p 0.068. Start tape as a detector:
    leave-one-window-out AUC 0.538.
  * Follow-through composition: his 18.5% big lots, 31.6% retail-size MNQ; look-alikes that also continued 14.7% / 32.9%.
  His pushes are made by the same mix of traders as any push that continues. Predictions W1-W3 right (W2 after path matching).
"""
from __future__ import annotations

import os
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault("HIS_TICKS_EXT", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "push_who.txt"
NQB = ((1, 1), (2, 4), (5, 9), (10, 10**6))
MQB = ((1, 2), (3, 9), (10, 10**6))


def busiest(d):
    if "sym" not in d:
        return d
    out = d[~d.sym.astype(str).str.contains("-")]
    return out[out.sym == out.groupby("sym")["size"].sum().idxmax()]


def signed(T, a, b, lo, hi, s):
    ns, sz, ag = T
    i, j = np.searchsorted(ns, a, "right"), np.searchsorted(ns, b, "right")
    m = (sz[i:j] >= lo) & (sz[i:j] <= hi)
    return float(s * np.sum(sz[i:j][m] * ag[i:j][m]))


def main():
    from scipy import stats
    from backtest.his_decompose import trades
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    NQ = pickle.loads((DATA / "nq_trades_windows.pkl").read_bytes())
    MQ = pickle.loads((DATA / "mnq_trades_his.pkl").read_bytes())
    X = trades()
    X["u"] = pd.to_datetime(X.utc)
    rows = []
    for key, dn in NQ.items():
        a, b = pd.Timestamp(key[0]), pd.Timestamp(key[1])
        day_ny = a.tz_localize("UTC").tz_convert("America/New_York")
        f = DATA / "push_atlas" / f"{day_ny.date()}.npz"
        if not f.exists() or key not in MQ:
            continue
        g = np.load(f)["nq_mid"]
        base = pd.Timestamp(str(day_ny.date())).tz_localize("America/New_York") + pd.Timedelta(hours=4)
        base_ns = base.tz_convert("UTC").value
        idx = lambda t_ns: int((t_ns - base_ns) // 10**9) - 1        # grid index of the second ending at t
        dn = busiest(dn).sort_values("ns", kind="stable")
        dm = busiest(MQ[key]).sort_values("ns", kind="stable")
        TN = (dn.ns.to_numpy(), dn["size"].to_numpy(), dn.aggr.to_numpy())
        TM = (dm.ns.to_numpy(), dm["size"].to_numpy(), dm.aggr.to_numpy())
        clicks = X[(X.u >= a) & (X.u <= b)]
        cns = [pd.Timestamp(u).tz_localize("UTC").value for u in clicks.u]
        k0, k1 = max(idx(a.tz_localize("UTC").value) + 20, 20), min(idx(b.tz_localize("UTC").value) - 100, len(g) - 100)
        ev = [("his", int((c - base_ns) // 10**9) - 1 + 10, s) for c, s in zip(cns, clicks.s)]
        ck = [e[1] - 10 for e in ev]
        last = -10**9
        for k in range(k0, k1):
            mv = g[k] - g[k - 10]
            if abs(mv) >= 3 and k - last >= 60 and all(abs(k - c) >= 90 for c in ck):
                ev.append(("alike", k, int(np.sign(mv))))
                last = k
        for k in range(k0 + 10, k1 - 90, 15):                       # ordinary moments, for path-matched comparisons
            if all(abs(k - c) >= 90 for c in ck):
                ev.append(("moment", k, 1))
                ev.append(("moment", k, -1))
        for kind, v, s in ev:
            if not (k0 - 20 <= v <= k1 + 100 - 90):
                continue
            vn = base_ns + (v + 1) * 10**9
            r = dict(kind=kind, win=key[0], vis=s * (g[v] - g[v - 10]), cont=s * (g[v + 90] - g[v]))
            for lo, hi in NQB:
                r[f"nqS_{lo}"] = signed(TN, vn - 10 * 10**9, vn, lo, hi, s)
                r[f"nqF_{lo}"] = signed(TN, vn, vn + 90 * 10**9, lo, hi, s)
            for lo, hi in MQB:
                r[f"mqS_{lo}"] = signed(TM, vn - 10 * 10**9, vn, lo, hi, s)
                r[f"mqF_{lo}"] = signed(TM, vn, vn + 90 * 10**9, lo, hi, s)
            rows.append(r)
    R = pd.DataFrame(rows)
    MO = R[R.kind == "moment"]
    H, L = R[R.kind == "his"], R[R.kind == "alike"]
    Lc = L[L.cont >= 5]
    pr(f"windows {R.win.nunique()}; his pushes {len(H)}; look-alikes {len(L)} (of which continued >= +5 in 90 s: {len(Lc)})")
    pr(f"\nW1. continuation after the visible point (90 s), his way: his mean {H.cont.mean():+.2f} (median {H.cont.median():+.2f}), "
       f"look-alikes {L.cont.mean():+.2f} (median {L.cont.median():+.2f}); his first 10 s moved {H.vis.mean():+.2f}, look-alikes {L.vis.mean():+.2f}")
    cols = [c for c in R.columns if c[:3] in ("nqS", "nqF", "mqS", "mqF")]
    pr("\n   signed his-way contracts by trade size (mean): his | look-alikes | look-alikes that continued   rank of his vs all look-alikes (p)")
    ps = []
    for c in cols:
        u = stats.mannwhitneyu(H[c], L[c])
        rk = u.statistic / (len(H) * len(L))
        ps.append(u.pvalue)
        lab = {"nqS": "NQ  START", "nqF": "NQ  FOLLOW", "mqS": "MNQ START", "mqF": "MNQ FOLLOW"}[c[:3]]
        pr(f"   {lab} size {c.split('_')[1]:>2}+   {H[c].mean():+8.1f} | {L[c].mean():+8.1f} | {Lc[c].mean():+8.1f}     {rk:.2f} (p {u.pvalue:.3f})")
    o = np.argsort(ps)
    hp = np.empty(len(ps))
    run = 0.0
    for r_, i in enumerate(o):
        run = max(run, min(1.0, (len(ps) - r_) * ps[i]))
        hp[i] = run
    pr("   Holm-adjusted p: " + "  ".join(f"{c}:{p:.2f}" for c, p in zip(cols, hp)))
    # composition: share of FOLLOW-through NQ flow from 10+ lots, and MNQ share of total (in NQ-equivalent: MNQ/10)
    def comp(D):
        nq = sum(D[f"nqF_{lo}"] for lo, _ in NQB)
        big = D["nqF_10"]
        mq = sum(D[f"mqF_{lo}"] for lo, _ in MQB) / 10
        return big.sum() / nq.sum(), mq.sum() / (nq.sum() + mq.sum())
    pr("\nW3. composition of the follow-through (sums): big-lot (10+) share of NQ his-way flow, retail-size MNQ share of all flow")
    for nm, D in (("his", H), ("look-alikes", L), ("look-alikes that continued", Lc)):
        a, m = comp(D)
        pr(f"   {nm:<28} big-lot share {a * 100:5.1f}%   MNQ share {m * 100:5.1f}%   (n {len(D)})")
    # start tape as a detector: logistic his vs look-alike on START buckets, leave-one-window-out AUC
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    S = [c for c in cols if c[2] == "S"] + ["vis"]
    y = (R.kind == "his").astype(int).to_numpy()
    p = np.zeros(len(R))
    for w in R.win.unique():
        tr, te = R.win != w, R.win == w
        md = LogisticRegression(max_iter=2000, class_weight="balanced").fit(np.sign(R.loc[tr, S]) * np.log1p(np.abs(R.loc[tr, S])), y[tr])
        p[te.to_numpy()] = md.predict_proba(np.sign(R.loc[te, S]) * np.log1p(np.abs(R.loc[te, S])))[:, 1]
    pr(f"\n   can the START tape tell his pushes from look-alikes? leave-one-window-out AUC {roc_auc_score(y, p):.3f} (0.5 = no)")
    # PATH-MATCHED: each of his pushes against ordinary moments of the same windows with the SAME price path - first 10 s (vis, +-1)
    # for the START tape, first 10 s AND next 90 s (cont, +-3) for the FOLLOW tape. If the tape differs here, it is not the price.
    pr("\nPATH-MATCHED (his push vs ordinary moments with the same price path): mean rank of his (0.5 = ordinary), Wilcoxon p, matched pools")
    for c in cols:
        ranks = []
        for r in H.itertuples():
            pool = MO[(np.abs(MO.vis - r.vis) <= 1) & ((np.abs(MO.cont - r.cont) <= 3) if c[2] == "F" else True)]
            if len(pool) >= 15:
                x = getattr(r, c)
                ranks.append(np.mean(pool[c] < x) + 0.5 * np.mean(pool[c] == x))
        ranks = np.array(ranks)
        pv = stats.wilcoxon(ranks - .5).pvalue if len(ranks) > 10 else np.nan
        pr(f"   {c:<8} rank {ranks.mean():.3f}  p {pv:.3f}  (n {len(ranks)})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
