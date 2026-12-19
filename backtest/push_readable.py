"""Push atlas on 'readable' conditions only: drop the kind of days and moments he skips, then ask again if the push DIRECTION can be read
(2026-12-19, his_strategy s220; the user: "why can't you read it then - in tests exclude the days he excludes").

He skipped the wildest days (10 Dec CPI) and traded calm-ish tape before / well after scheduled events (s219). Every filter here is known
AT THE MOMENT (calendar published in advance, wiggle and range so far, clock); filtering on how wild the day later became would be a
look-ahead. Jan-Sep 2026 only (the ForexFactory calendar with impact ratings ends 2026-09-30). Cross-fitted by alternating months (odd
months learn / even months test, and the reverse); his clicks scored by the model that did not see their month.

Filters (each a subset of push moments, then the push_atlas direction model re-trained on that subset only):
  R0 all moments (reference)
  R1 no USD high-impact release that New York day
  R2 no USD high-impact release within 60 min either side of the moment
  R3 R2 + 5-min wiggle inside the middle 80% of his own clicks' wiggle
  R4 R3 + session range so far below his clicks' 90th percentile + his hours (New York hours in which he has clicked)
  R5 R1 + R3's wiggle band + his hours (the strictest)
Predictions (registered before the run): Q1 every filter keeps direction AUC 0.49-0.52 and surest 1% under 56% on both halves; Q2 his
clicks sit inside R4 at least 60% of the time (they define it); Q3 the model's agreement with his side stays 40-60% inside every filter.

RESULT (2026-12-19, 839,550 moments, 193 days, 45 clicks; logs/push_readable.txt): no filter makes the direction readable. Direction AUC
0.505-0.511 in every subset (all moments 0.507 / 0.510); surest 1% 48-55%; the surest 0.1% and the top-0.1% races swing 27-60% between
the two folds (noise, never above 60% on both). The model agrees with his side 9/18 .. 19/42 (about half or less). His clicks are NOT
concentrated on quiet calendar days: 23 of 45 on USD high-impact days (44% of days are), 42 of 45 outside the hour around a release
(91% of all moments are) - the CPI-day skip in December was one instance, not a rule. Best single input inside R4: the last 5-min move
fading a little (AUC 0.49) - tiny. Q1, Q2 (31 of 45 inside R4), Q3 right.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest import push_atlas as PA  # noqa: E402

LOG = ROOT / "logs" / "push_readable.txt"


def main():
    from sklearn.ensemble import HistGradientBoostingClassifier as HGB
    from scipy import stats
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    t0 = time.time()
    Z = np.load(PA.CACHE, allow_pickle=True)
    X, Mt, names, days = Z["X"], Z["meta"], list(Z["names"]), list(Z["days"])
    fi, ks, push, racy = Mt.T
    dts = pd.to_datetime(np.array(days))[fi]
    keep = dts < "2026-10-01"
    X, fi, ks, push, racy, dts = X[keep], fi[keep], ks[keep], push[keep], racy[keep], dts[keep]
    month = dts.month.to_numpy()
    fold = month % 2 == 0
    col = {c: j for j, c in enumerate(names)}
    # calendar: USD high-impact releases, New York time
    cal = pd.read_csv(ROOT / "strategy_analysis" / "data" / "ff_calendar.csv", parse_dates=["utc"])
    cal = cal[(cal.currency == "USD") & (cal.impact.str.contains("High", case=False))]
    ny = cal.utc.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
    ev_days = set(ny.dt.strftime("%Y-%m-%d"))
    ev_sec = {}
    for t in ny:
        ev_sec.setdefault(t.strftime("%Y-%m-%d"), []).append((t - t.normalize()).total_seconds() - 4 * 3600 - 1)
    dstr = dts.strftime("%Y-%m-%d").to_numpy()
    is_evday = np.isin(dstr, list(ev_days))
    near = np.zeros(len(X), bool)
    for d, secs in ev_sec.items():
        m = dstr == d
        if m.any():
            for s in secs:
                near[m] |= np.abs(ks[m] - s) <= 3600
    # his clicks (features at the click + his sitting) for the bands
    H = PA.his_rows(names, days)
    H = [h for h in H if h["day"] < "2026-10-01"]
    hx = np.array([h["X"][0] for h in H])
    tv = hx[:, col["nq_tv300"]]
    lo, hi = np.nanpercentile(tv, [10, 90])
    srange = hx[:, col["nq_d_hi_s"]] + hx[:, col["nq_d_lo_s"]]
    sr90 = np.nanpercentile(srange, 90)
    his_hours = set(((np.array([h["k"] for h in H]) + 1) // 3600 + 4).tolist())
    xtv = X[:, col["nq_tv300"]]
    xsr = X[:, col["nq_d_hi_s"]] + X[:, col["nq_d_lo_s"]]
    xhr = np.isin((ks + 1) // 3600 + 4, list(his_hours))
    band = (xtv >= lo) & (xtv <= hi)
    F = {"R0 all": np.ones(len(X), bool), "R1 no event day": ~is_evday, "R2 no event within 60 min": ~near,
         "R3 R2 + his wiggle band": ~near & band, "R4 R3 + calm session + his hours": ~near & band & (xsr <= sr90) & xhr,
         "R5 no event day + band + his hours": ~is_evday & band & xhr}
    pr(f"Jan-Sep 2026: {len(X):,} moments, {len(set(dstr))} days ({len(ev_days & set(dstr))} with a USD high-impact release); his clicks {len(H)}")
    pr(f"his bands: 5-min wiggle {lo:.0f}-{hi:.0f} points (10th-90th of his clicks), session range so far <= {sr90:.0f}, hours {sorted(his_hours)}")
    # where his clicks fall
    hk = np.array([h["k"] for h in H])
    hd = np.array([h["day"] for h in H])
    h_ev = np.isin(hd, list(ev_days))
    h_near = np.array([any(abs(k - s) <= 3600 for s in ev_sec.get(d, [])) for d, k in zip(hd, hk)])
    h_band = (tv >= lo) & (tv <= hi)
    h_sr = srange <= sr90
    hmask = {"R0 all": np.ones(len(H), bool), "R1 no event day": ~h_ev, "R2 no event within 60 min": ~h_near,
             "R3 R2 + his wiggle band": ~h_near & h_band, "R4 R3 + calm session + his hours": ~h_near & h_band & h_sr,
             "R5 no event day + band + his hours": ~h_ev & h_band}
    pr("\n   filter                               moments kept  his clicks inside   push dir AUC  odd|even   surest 1%  odd|even    surest 0.1%  odd|even   top-0.1% race (60 s apart)  model = his side")
    for nm, m in F.items():
        pm = m & (push >= 0)
        P = np.full(len(X), np.nan)
        mods = {}
        for f in (False, True):
            tr, te = pm & (fold != f), pm & (fold == f)
            md = HGB(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=300, l2_regularization=1.0, random_state=1)
            md.fit(X[tr], push[tr])
            P[te] = md.predict_proba(X[te])[:, 1]
            mods[f] = md
        aucs, s1, s01, races = [], [], [], []
        for f in (False, True):
            te = pm & (fold == f)
            y, p = push[te], P[te]
            aucs.append(PA.auc(y, p))
            conf = np.abs(p - .5)
            for q, lst in ((1, s1), (0.1, s01)):
                sel = conf >= np.percentile(conf, 100 - q)
                lst.append(np.mean((p[sel] > .5) == (y[sel] == 1)) * 100)
            idx = np.flatnonzero(te)
            c = np.abs(P[idx] - .5)
            top = idx[c >= np.percentile(c, 99.9)]
            top = top[np.argsort(fi[top] * 10**6 + ks[top])]
            kept, last = [], (-1, -10**9)
            for i in top:
                if fi[i] != last[0] or ks[i] - last[1] >= 60:
                    kept.append(i)
                    last = (fi[i], ks[i])
            kept = np.array(kept)
            kept = kept[racy[kept] >= 0]
            races.append(((racy[kept] == 1) == (P[kept] > .5)).mean() * 100 if len(kept) else np.nan)
        hm = hmask[nm]
        agr = []
        for h, inside in zip(H, hm):
            if inside:
                f = pd.Timestamp(h["day"]).month % 2 == 0
                agr.append((mods[f].predict_proba(h["X"][:1])[0, 1] > .5) == (h["s"] > 0))
        agr = np.array(agr)
        pr(f"   {nm:<36} {m.sum():>9,}    {hm.sum():>3} of {len(H)}        {aucs[0]:.3f}|{aucs[1]:.3f}     {s1[0]:4.1f}|{s1[1]:4.1f}      "
           f"{s01[0]:4.1f}|{s01[1]:4.1f}        {races[0]:4.1f}|{races[1]:4.1f}%              {agr.sum()}/{len(agr)}  [{time.time() - t0:.0f}s]")
    # univariate inside R4
    m = F["R4 R3 + calm session + his hours"] & (push >= 0)
    res = []
    for c, j in col.items():
        a = [PA.auc(push[m & (fold == f)], X[m & (fold == f), j].astype(float)) for f in (False, True)]
        res.append((c, a[0], a[1], min(abs(a[0] - .5), abs(a[1] - .5)) if np.sign(a[0] - .5) == np.sign(a[1] - .5) else 0))
    pr("\n   inside R4, best single inputs for direction (same sign both folds):")
    for c, a, b, s in sorted(res, key=lambda z: -z[3])[:8]:
        pr(f"     {c:<18} {a:.3f} | {b:.3f}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
