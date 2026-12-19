"""HIDDEN REFILL AT THE EXACT LEVEL PRICE (CME NQ order adds / cancels): does it tell hold from break? (2026-12-15)

THE USER (2026-12-14): "look for clues, anything you have missed". The practitioner-review agent's eighth read, the last untested one on
disk: a level where new orders keep being ADDED at the exact price while price tests it (refilling, iceberg-like) should HOLD; a level
whose resting orders are CANCELLED (pulled) should BREAK. s60 called this untestable because the 1-s caches carry no prices; the
exact_mbo/ cache (31 windows around his statement clicks, Jan-Sep 2026) holds every order add / cancel WITH its price and side.
LEVEL  as his_level_flow.py: the high / low of the trailing 10 minutes of the NQ mid (nq_bbo1s), at-the-level = outer quarter of the
       range, the +-7 race from the mid 2 s later (600 s): BREAK = through the level.
READ   over the 30 s before the moment, at the level's price band on the level's side (asks at a high, bids at a low; the level +-1 tick):
       adds (lots), cancels (lots), net = adds - cancels, cancel share = cancels / (adds + cancels). Textbook: net refill -> HOLD,
       cancels -> BREAK.
TEST   his break vs hold clicks (Mann-Whitney); every at-the-level moment (one per 15 s): each read's textbook call; a model of all four,
       each window held out.
REGISTERED (2026-12-15, before the run)  E1 nothing separates his break / hold (80%); E2 every call and the model 45-55% (80%)
RESULT (2026-12-15, logs/his_level_refill.txt) - E1, E2 RIGHT. 24 of his clicks at a level (12 / 12), 2,073 at-the-level moments (broke
  52.5%). Adds, cancels, net refill and cancel share at the exact level price over 30 s: his break vs hold p 0.43-0.80; textbook calls
  48.9-50.9%; all four in a model 51.5% with each window held out. Refilling and pulled levels do not tell hold from break.
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_level_refill.txt"
F = ["adds", "cancels", "net", "cxl_share"]
TEXT = {"adds": -1, "cancels": 1, "net": -1, "cxl_share": 1}          # + = favours BREAK


def main():
    from scipy.stats import mannwhitneyu
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from backtest import his_tape as TP
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    bbo = pickle.loads((DATA / "nq_bbo1s.pkl").read_bytes())
    ent = TP.entries()
    files = {p.stem: p for p in (DATA / "exact_mbo").glob("*.pkl")}
    rows = []
    for w, key in enumerate(bbo):
        mid = bbo[key]
        mid = mid[~mid.index.duplicated()]
        idx = pd.DatetimeIndex(mid.index)
        stem = pd.Timestamp(key[0]).strftime("%Y-%m-%d_%H%M%S")
        if stem not in files:
            continue
        M = pd.read_pickle(files[stem]).sort_values("ns")
        sec_ns = idx.as_unit("ns").asi8
        m = mid.to_numpy(float)
        E = ent[(ent.utc >= idx[0]) & (ent.utc <= idx[-1])]
        clicks = {int(np.searchsorted(sec_ns, pd.Timestamp(u).as_unit("ns").value, "right") - 1): s for u, s in zip(E.utc, E.s)}
        want = sorted(set([i for i in range(600, len(m), 15) if all(abs(i - c) >= 60 for c in clicks)]) | set(clicks))
        ns_, px_, sd_, ac_, sz_ = M.ns.to_numpy(), M.px.to_numpy(), M.side.to_numpy(), M.action.to_numpy(), M["size"].to_numpy(float)
        for i in want:
            if i < 600 or i + 3 >= len(m):
                continue
            past = m[i - 600:i + 1]
            hi, lo = past.max(), past.min()
            if hi - lo < 5:
                continue
            place = (m[i] - lo) / (hi - lo)
            if 0.25 < place < 0.75:
                continue
            d = 1 if place >= 0.75 else -1
            seg = m[i + 3:min(len(m), i + 603)] - m[i + 2]
            up, dn = np.flatnonzero(seg >= 7), np.flatnonzero(seg <= -7)
            if not len(up) and not len(dn):
                continue
            r = 1 if (len(up) and (not len(dn) or up[0] < dn[0])) else -1
            L = (np.ceil(hi * 4) / 4) if d == 1 else (np.floor(lo * 4) / 4)
            a = np.searchsorted(ns_, sec_ns[i] - 30 * 10**9, "left")
            b = np.searchsorted(ns_, sec_ns[i] + 10**9, "left")
            sel = slice(a, b)
            band = (np.abs(px_[sel] - L) <= 0.25) & (sd_[sel] == ("A" if d == 1 else "B"))
            ad = float(sz_[sel][band & (ac_[sel] == "A")].sum())
            cx = float(sz_[sel][band & (ac_[sel] == "C")].sum())
            row = dict(win=w, brk=int(r == d), adds=ad, cancels=cx, net=ad - cx, cxl_share=cx / (ad + cx) if ad + cx else 0.5)
            if i in clicks:
                row.update(his=int(clicks[i] == d), click=1)
            else:
                row.update(click=0)
            rows.append(row)
    D = pd.DataFrame(rows)
    H, C = D[D.click == 1], D[D.click == 0]
    pr(f"backtest/his_level_refill.py - CME NQ order adds / cancels at the exact level price, {D.win.nunique()} windows; {len(H)} of his "
       f"clicks at a level (through {int(H.his.sum())}, against {int((1 - H.his).sum())}); {len(C):,} at-the-level moments, broke {C.brk.mean():.1%}")
    pr(f"  {'read (30 s)':<11}{'his break':>11}{'his hold':>10}{'p':>7}   textbook call at all moments")
    for f in F:
        a_, b_ = H.loc[H.his == 1, f], H.loc[H.his == 0, f]
        p = mannwhitneyu(a_, b_).pvalue if min(len(a_), len(b_)) > 3 else np.nan
        call = np.sign(TEXT[f] * (C[f] - C[f].median()))
        ok = call != 0
        acc = ((call[ok] > 0).astype(int) == C.brk[ok]).mean()
        pr(f"   {f:<10}{a_.median():>11.1f}{b_.median():>10.1f}{p:>7.2f}   {acc:.1%} of {ok.sum():,}")
    pred = np.zeros(len(C))
    for w in C.win.unique():
        te = (C.win == w).to_numpy()
        sc = StandardScaler().fit(C.loc[~te, F])
        mdl = LogisticRegression(max_iter=2000).fit(sc.transform(C.loc[~te, F]), C.brk[~te])
        pred[te] = mdl.predict(sc.transform(C.loc[te, F]))
    acc_m = (pred == C.brk).mean()
    pr(f"  all four in a model, each window held out: {acc_m:.1%} (always 'break' {C.brk.mean():.1%})")
    pr("\n  PREDICTIONS")
    pr(f"   E2 model 45-55% -> {'RIGHT' if 0.45 <= acc_m <= 0.55 else 'WRONG'} ({acc_m:.1%})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
