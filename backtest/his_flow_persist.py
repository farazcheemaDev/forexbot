"""Does one-sided order flow KEEP COMING after his click? (s234, 2026-12-19; the independent review's suggested test)

The independent review (reports/Independent review of the trader case.md, s233) reads his edge as knowing that a short burst of
one-sided flow is about to arrive. If a participant is working one side for ~90 s, the CME tape after his click should show
SIGN PERSISTENCE beyond what an ordinary move of the same size has: aggressor signs that keep pointing his way trade after trade
(longer runs, higher sign autocorrelation, his-side share that stays high from the first trades to the later ones).
his_after_flow.py (s77) found the matched-move FLOW total ordinary; persistence by trade count was never measured.

DATA (on disk): his_after_flow.old_windows() + new_windows() - every NQ trade with aggressor side and the NQ mid per second, for
the windows around his clicks (22 min before to 20 min after).
AT EACH MOMENT t (his side s), first 90 s after t (and the first 300 trades after t):
  share_a  his-side share of aggressor volume in trades 1-100 after t
  share_b  his-side share in trades 101-300 (does it keep coming?)
  ac1      lag-1 autocorrelation of aggressor signs (trade by trade) in (t, t+90 s]
  run      mean length of same-sign aggressor runs in (t, t+90 s]
  mv90     mid move his way at t+90 s
CONTROLS: same second of the minute, 1-15 min before / after, none within 60 s of a click; MATCHED = controls whose mv90 is his way
and within a factor of 2 of his. Ranks (0.5 = ordinary), Wilcoxon against 0.5.

REGISTERED BEFORE THE RUN (2026-12-19)
  P1 mv90 rank vs all controls > 0.6 (sanity).                                                        (90%)
  P2 share_a / share_b rank vs ALL controls > 0.55 (any move his way comes with his-side flow).        (75%)
  P3 vs MATCHED moves: share_b, ac1 and run ranks all within 0.4-0.6 (no extra persistence).          (65%)
     The review's hypothesis predicts share_b / run / ac1 above 0.6 against matched moves.

RESULT (2026-12-19, logs/his_flow_persist.txt; 53 clicks, 22-30 controls each) - P1, P2, P3 all RIGHT: no extra persistence.
  mv90 rank 0.705 (his +7.4 pts vs controls +1.1). His-side flow share after the click 0.578 (first 100 trades) / 0.596 (next 200)
  against all moments - the move comes with his-side flow, as any move does. Against moves of the SAME size: share 0.523 / 0.482,
  sign autocorrelation 0.557, run length 0.575 (all p >= 0.18). The flow behind his pushes is made like any push of that size:
  no participant working one side harder or longer than usual. The review's 'one-sided burst' is not visible as unusual
  persistence on the CME tape; whatever he anticipates arrives as ordinary flow.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.his_after_flow import old_windows, new_windows, rank  # noqa: E402

LOG = ROOT / "logs" / "his_flow_persist.txt"
NS = 1_000_000_000
KEYS = ("mv90", "share_a", "share_b", "ac1", "run")


def measure(t, s, ns, size, aggr, mid):
    i0 = mid.index.searchsorted(t, "right") - 1
    t90 = t + pd.Timedelta(seconds=90)
    if i0 < 0 or t90 > mid.index[-1]:
        return None
    m0 = mid.iloc[i0]
    m90 = mid.iloc[mid.index.searchsorted(t90, "right") - 1]
    j = np.searchsorted(ns, t.value, "right")
    a, sz = aggr[j:j + 300], size[j:j + 300]
    ok = a != 0
    a, sz = a[ok], sz[ok]
    if len(a) < 300 * 0.8:
        return None
    def share(x, w):
        tot = w.sum()
        return float(w[x == s].sum() / tot) if tot > 0 else np.nan
    k = np.searchsorted(ns, t90.value, "right")
    g = aggr[j:k]
    g = g[g != 0]
    if len(g) < 20:
        return None
    ac1 = float(np.corrcoef(g[:-1], g[1:])[0, 1]) if g.std() > 0 else np.nan
    brk = np.r_[True, g[1:] != g[:-1]]
    run = float(len(g) / brk.sum())
    return dict(mv90=s * (m90 - m0), share_a=share(a[:100], sz[:100]), share_b=share(a[100:], sz[100:]), ac1=ac1, run=run)


def main():
    W = [w for w in old_windows()] + [w for w in new_windows()]
    rows = []
    for cl, T, mid in W:
        T = T.sort_values("ns", kind="stable")
        ns, size, aggr = T.ns.to_numpy(), T["size"].to_numpy().astype(float), T.aggr.to_numpy()
        times = np.array([c[0].value for c in cl])
        for t, s in cl:
            me = measure(t, s, ns, size, aggr, mid)
            if me is None:
                continue
            C = []
            for kk in range(1, 16):
                for sg in (-1, 1):
                    u = t + pd.Timedelta(minutes=sg * kk)
                    if np.min(np.abs(times - u.value)) < 60 * NS:
                        continue
                    f = measure(u, s, ns, size, aggr, mid)
                    if f is not None:
                        C.append(f)
            if len(C) < 8:
                continue
            C = pd.DataFrame(C)
            r = {f"r_{k}": rank(me[k], C[k].dropna()) for k in KEYS}
            M = C[(C.mv90 > 0) & (C.mv90 >= me["mv90"] / 2) & (C.mv90 <= me["mv90"] * 2)] if me["mv90"] > 0 else C.iloc[0:0]
            for k in KEYS[1:]:
                r[f"m_{k}"] = rank(me[k], M[k].dropna()) if len(M) >= 3 else np.nan
            rows.append(dict(t=t, s=s, n_ctl=len(C), n_m=len(M), **me, **r,
                             **{f"c_{k}": float(C[k].median()) for k in KEYS}))
    R = pd.DataFrame(rows)
    L = [f"backtest/his_flow_persist.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; {len(R)} clicks, controls "
         f"{R.n_ctl.min()}-{R.n_ctl.max()} each; matched-move controls median {int(R.n_m.median())}", "",
         "RAW medians, his clicks vs control medians (his side +):"]
    for k in KEYS:
        L.append(f"  {k:8s} his {R[k].median():+.3f}   controls {R[f'c_{k}'].median():+.3f}")
    L += ["", "RANKS (0.5 = ordinary)"]
    P = {}
    for pre, lab in (("r_", "vs ALL controls"), ("m_", "vs MATCHED-move controls")):
        L.append(f"  {lab}")
        for k in KEYS:
            if pre == "m_" and k == "mv90":
                continue
            v = R[f"{pre}{k}"].dropna().to_numpy()
            p = stats.wilcoxon(v - 0.5).pvalue if len(v) > 5 else np.nan
            P[pre + k] = v.mean()
            L.append(f"    {k:8s} n {len(v):>2}  mean rank {v.mean():.3f}  above 0.5 {int((v > 0.5).sum())}  Wilcoxon p {p:.3f}")
    p3 = all(0.4 <= P[f"m_{k}"] <= 0.6 for k in ("share_b", "ac1", "run"))
    L += ["", "PREDICTIONS",
          f"  P1 mv90 rank > 0.6 ({P['r_mv90']:.3f}) -> {'RIGHT' if P['r_mv90'] > 0.6 else 'WRONG'}",
          f"  P2 share_a / share_b > 0.55 ({P['r_share_a']:.3f} / {P['r_share_b']:.3f}) -> "
          f"{'RIGHT' if min(P['r_share_a'], P['r_share_b']) > 0.55 else 'WRONG'}",
          f"  P3 matched share_b / ac1 / run in 0.4-0.6 ({P['m_share_b']:.3f} / {P['m_ac1']:.3f} / {P['m_run']:.3f}) -> "
          f"{'RIGHT' if p3 else 'WRONG'}"]
    LOG.write_text("\n".join(L) + "\n", encoding="utf-8")
    R.to_csv(ROOT / "logs" / "his_flow_persist_rows.csv", index=False)
    print("\n".join(L))


if __name__ == "__main__":
    main()
