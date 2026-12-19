"""ORDER FLOW AT THE LEVEL BEFORE HIS CLICKS - and a check that the test CAN see a real signal (2026-12-14)

THE USER (2026-12-14): "check the order flow at the level before his clicks, and also why every clue comes down to around 50% - I think
your testing is flawed too".
DATA   the cached CME NQ windows (31 windows, 22 min before to 20 min after his statement clicks, Jan-Sep 2026): one-second mid, 10 levels
       of resting bid / ask sizes, every trade with its aggressor side. Nothing bought.
LEVEL  at second i: the high / low of the trailing 10 minutes; 'at the level' = the outer quarter of that range (range >= 5 points).
       BREAK = the +-7 race (from the mid 2 s later, up to 600 s, inside the window) goes through the level; HOLD = away from it.
ORDER FLOW in the last 30 / 60 s, aligned so + favours a BREAK (d = +1 at a high, -1 at a low):
  delta30 / delta60  aggressive buy minus sell volume, times d
  big30              the same for trades of 5+ lots
  absorb             aggressive volume into the level per point of progress toward it (lots / point): textbook = absorption -> HOLD
  imb1 / imb5        resting size behind the push minus size at the level, best 1 / 5 levels, share of the total (bids vs asks at a high)
  pull               how much resting size on the level side was pulled in the last 30 s (share): textbook -> BREAK
  pace               trades in the last 30 s vs the 5 minutes before
TEST   (1) his BREAK vs HOLD clicks (Mann-Whitney, Holm over 9); (2) every at-the-level second (thinned to one per 15 s): each feature's
       textbook call, and a logistic model read leave-one-window-out; (3) that model's call vs his choice.
IS THE TEST FLAWED? (4) the same race code applied to HIS sides (it must show his wins); (5) PLANTED signals: a fake feature built from
       the FUTURE 20 s of price plus noise, at three strengths, run through the very same pipeline - it must be detected, and accuracy must
       rise with strength. If (4) and (5) pass, ~50% is what the market gives, not what the test does.
REGISTERED (2026-12-14, before the run)
  F1 no order-flow feature separates his BREAK / HOLD after Holm (80%)    F2 every textbook call and the model 45-55% (80%)
  F3 model agrees with him 40-60% (80%)    F4 the race code gives his sides >= 80% (90%)    F5 the planted signals read 55-90%, rising (90%)
RESULT (2026-12-14, logs/his_level_flow.txt) - F1-F5 RIGHT. The race code gives HIS sides 38 of 45 = 84%. 24 of his clicks were at a
  level (through 12, against 12); 2,073 at-the-level moments, the level broke 52.5%. Delta (30 / 60 s), big-trade delta, absorption, book
  imbalance (1 / 5 levels), pulled size, pace: no difference between his break and hold clicks (Holm 1.00 for all 8); textbook calls
  48.8-51.3%; all 8 in a model 49.4% with each window held out; it agrees with his choice 42%. PLANTED fake signals (next 20 s of price +
  noise) through the same pipeline: 57.8% / 66.0% / 73.3% weak / medium / strong - the test finds a real signal when one exists.
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_level_flow.txt"
FEATS = ["delta30", "delta60", "big30", "absorb", "imb1", "imb5", "pull", "pace"]
TEXT = {"delta30": 1, "delta60": 1, "big30": 1, "absorb": -1, "imb1": 1, "imb5": 1, "pull": 1, "pace": 1}


def holm(ps):
    ps = np.asarray(ps, float)
    o = np.argsort(ps)
    hp = np.empty_like(ps)
    run = 0.0
    for k, i in enumerate(o):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        hp[i] = run
    return hp


def window_rows(mid, book, T, sec_ns, want):
    """Features + label at the seconds in `want` (indices) that sit at a level."""
    n = len(mid)
    s_idx = np.searchsorted(sec_ns, T["ns"].to_numpy(), "right") - 1
    ok = s_idx >= 0
    sv = np.zeros(n); bv = np.zeros(n); cnt = np.zeros(n)
    sz, ag = T["size"].to_numpy(float), T["aggr"].to_numpy(float)
    np.add.at(sv, s_idx[ok], (sz * ag)[ok])
    np.add.at(bv, s_idx[ok], (sz * ag * (sz >= 5))[ok])
    np.add.at(cnt, s_idx[ok], 1.0)
    csv, cbv, ccnt = np.r_[0, np.cumsum(sv)], np.r_[0, np.cumsum(bv)], np.r_[0, np.cumsum(cnt)]
    B = book.to_numpy(float)
    bid, ask = B[:, :10], B[:, 10:]
    rows = []
    for i in want:
        if i < 600 or i + 3 >= n:
            continue
        past = mid[i - 600:i + 1]
        hi, lo = past.max(), past.min()
        if hi - lo < 5:
            continue
        place = (mid[i] - lo) / (hi - lo)
        if 0.25 < place < 0.75:
            continue
        d = 1 if place >= 0.75 else -1
        seg = mid[i + 3:min(n, i + 603)] - mid[i + 2]
        up, dn = np.flatnonzero(seg >= 7), np.flatnonzero(seg <= -7)
        if not len(up) and not len(dn):
            continue
        r = 1 if (len(up) and (not len(dn) or up[0] < dn[0])) else -1
        prog = d * (mid[i] - mid[i - 60])
        behind, at = (bid, ask) if d == 1 else (ask, bid)
        tot1, tot5 = behind[i, 0] + at[i, 0], behind[i, :5].sum() + at[i, :5].sum()
        lvl_now, lvl_then = at[i, :5].sum(), at[i - 30, :5].sum()
        rows.append(dict(
            i=i, d=d, brk=int(r == d), fut20=d * (mid[min(n - 1, i + 22)] - mid[i + 2]),
            delta30=d * (csv[i + 1] - csv[i - 29]), delta60=d * (csv[i + 1] - csv[i - 59]), big30=d * (cbv[i + 1] - cbv[i - 29]),
            absorb=max(d * (csv[i + 1] - csv[i - 59]), 0) / (max(prog, 0) + 1.0),
            imb1=(behind[i, 0] - at[i, 0]) / tot1 if tot1 else 0.0, imb5=(behind[i, :5].sum() - at[i, :5].sum()) / tot5 if tot5 else 0.0,
            pull=(lvl_then - lvl_now) / lvl_then if lvl_then else 0.0,
            pace=(ccnt[i + 1] - ccnt[i - 29]) / max((ccnt[i - 29] - ccnt[i - 329]) / 10, 1e-9)))
    return rows


def main():
    from scipy.stats import mannwhitneyu
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from backtest import his_tape as TP
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    bbo = pickle.loads((DATA / "nq_bbo1s.pkl").read_bytes())
    book = pickle.loads((DATA / "nq_book_1s.pkl").read_bytes())
    trd = pickle.loads((DATA / "nq_trades_windows.pkl").read_bytes())
    ent = TP.entries()
    H, C = [], []
    allrace = []
    for w, k in enumerate(bbo):
        mid = bbo[k]
        mid = mid[~mid.index.duplicated()]
        idx = pd.DatetimeIndex(mid.index)
        bk = book[k].reindex(idx, method="ffill").fillna(0)
        T = trd[k].sort_values("ns")
        sec_ns = idx.as_unit("ns").asi8
        m = mid.to_numpy(float)
        E = ent[(ent.utc >= idx[0]) & (ent.utc <= idx[-1])]
        for x in E.itertuples():
            i = int(np.searchsorted(sec_ns, pd.Timestamp(x.utc).as_unit("ns").value, "right") - 1)
            if 0 <= i < len(m) - 3:
                seg = m[i + 3:min(len(m), i + 603)] - m[i + 2]
                up, dn = np.flatnonzero(seg >= 7), np.flatnonzero(seg <= -7)
                if len(up) or len(dn):
                    allrace.append(int((1 if (len(up) and (not len(dn) or up[0] < dn[0])) else -1) == x.s))
            for r in window_rows(m, bk, T, sec_ns, [i]):
                r.update(win=w, his=int(x.s == r["d"]), s=x.s)
                H.append(r)
        clicks = [int(np.searchsorted(sec_ns, pd.Timestamp(u).as_unit("ns").value)) for u in E.utc]
        want = [i for i in range(600, len(m), 15) if all(abs(i - c) >= 60 for c in clicks)]
        for r in window_rows(m, bk, T, sec_ns, want):
            r.update(win=w)
            C.append(r)
    H, C = pd.DataFrame(H), pd.DataFrame(C)
    pr(f"backtest/his_level_flow.py - CME NQ, 31 windows around his statement clicks (Jan-Sep 2026)")
    pr(f"  (4) THE RACE CODE ON HIS OWN SIDES: {sum(allrace)} of {len(allrace)} won = {np.mean(allrace):.0%}  <- the test sees his edge")
    pr(f"  {len(H)} of his clicks were AT a level: through it {int(H.his.sum())}, against it {int((1 - H.his).sum())}; "
       f"{len(C):,} at-the-level moments in the windows (one per 15 s): the level broke {C.brk.mean():.1%}")
    pr(f"\n  {'order flow':<9} (1) his BREAK vs HOLD clicks (median)         | (2) textbook call at all moments")
    ps = []
    for f in FEATS:
        a, b = H.loc[H.his == 1, f], H.loc[H.his == 0, f]
        p = mannwhitneyu(a, b).pvalue if min(len(a), len(b)) > 3 else np.nan
        ps.append(p)
        med = C[f].median()
        call = np.sign(TEXT[f] * (C[f] - med))
        okc = call != 0
        acc = ((call[okc] > 0).astype(int) == C.brk[okc]).mean()
        pr(f"   {f:<9} break {a.median():8.2f}  hold {b.median():8.2f}  p {p:.2f}     | {acc:.1%} of {okc.sum():,}")
    hp = holm(ps)
    pr(f"   Holm (1): " + ", ".join(f"{f} {v:.2f}" for f, v in zip(FEATS, hp)))

    def lowo(cols):
        pred = np.zeros(len(C))
        for w in C.win.unique():
            te = (C.win == w).to_numpy()
            sc = StandardScaler().fit(C.loc[~te, cols])
            mdl = LogisticRegression(max_iter=2000).fit(sc.transform(C.loc[~te, cols]), C.brk[~te])
            pred[te] = mdl.predict(sc.transform(C.loc[te, cols]))
        return (pred == C.brk).mean()
    acc_m = lowo(FEATS)
    sc = StandardScaler().fit(C[FEATS])
    mdl = LogisticRegression(max_iter=2000).fit(sc.transform(C[FEATS]), C.brk)
    agree = (mdl.predict(sc.transform(H[FEATS])) == H.his).mean()
    pr(f"\n  all 8 order-flow features in one model, each window held out: {acc_m:.1%} (always 'break' {C.brk.mean():.1%})")
    pr(f"  (3) that model's call at his clicks agrees with his choice {agree:.0%} of {len(H)}")
    pr(f"\n  (5) PLANTED SIGNALS through the SAME pipeline (a fake feature = the next 20 s of price + noise):")
    rng = np.random.default_rng(7)
    sd = C.fut20.std()
    plants = []
    for nm, k in (("weak", 3.0), ("medium", 1.0), ("strong", 0.3)):
        C["plant"] = C.fut20 + rng.normal(0, k * sd, len(C))
        a = lowo(FEATS + ["plant"])
        plants.append(a)
        pr(f"   {nm:<7} (noise {k:.1f} x its size): the model calls hold / break {a:.1%}")
    pr("\n  PREDICTIONS")
    pr(f"   F1 nothing separates his break / hold after Holm -> {'RIGHT' if np.nanmin(hp) >= 0.05 else 'WRONG'} (smallest {np.nanmin(hp):.2f})")
    pr(f"   F2 model 45-55% -> {'RIGHT' if 0.45 <= acc_m <= 0.55 else 'WRONG'} ({acc_m:.1%})")
    pr(f"   F3 agrees with him 40-60% -> {'RIGHT' if 0.4 <= agree <= 0.6 else 'WRONG'} ({agree:.0%})")
    pr(f"   F4 race code on his sides >= 80% -> {'RIGHT' if np.mean(allrace) >= 0.8 else 'WRONG'} ({np.mean(allrace):.0%})")
    pr(f"   F5 planted 55-90% and rising -> {'RIGHT' if plants[0] < plants[1] < plants[2] and plants[0] >= 0.55 and plants[2] <= 0.9 else 'WRONG'} "
       f"({', '.join(f'{p:.1%}' for p in plants)})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
