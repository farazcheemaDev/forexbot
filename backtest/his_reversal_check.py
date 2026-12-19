"""s142 - Is the after-90-s reversal (s141) real? Four checks (2026-12-11)

s141 (post hoc, t ~ -2.2): his move peaks at ~90 s and then gives back ~6 points by 4 min; ordinary moves of the same size do not.
The user: "this is big, we should not take it lightly". Checks, each registered before the run:
  V1 SITTINGS  his trades cluster (six on 09-14): resample whole sittings (trades on one day within 30 min of each other) 5,000
     times; the share of resamples where his 90 -> 240 s change minus the controls' is negative.                             (pred: >= 90%, 50%)
  V2 OUTLIERS  drop his 1, 3 and 5 largest reversals; t of what is left.                                                     (pred: still negative, t > -1.5 after 3 dropped, 60%)
  V3 CME       the same on the CME NQ futures mid (Databento bbo-1s, the 31 windows of his 46 statement clicks; controls = his side
     at whole minutes +-2..20 inside the window) - another market and another vendor.                                        (pred: same sign, at least half the size, 55%)
  V4 PRACTICE  from his own entries on the Exness mid: (a) +7 with no stop, held up to 30 min (his shape), (b) +7 or out at 90 s,
     (c) +7 or out at 60 s / 120 s, (d) out at 90 s whatever. Points a trade, worst trade, share won.                         (pred: (b) cuts the worst trade by more than half and costs < 1 point a trade vs (a), 60%)

RESULT (2026-12-11, logs/his_reversal_check.txt; 47 trades, 27 sittings, 921 controls) - NOT SOLID YET.
  Base: 90 -> 240 s -5.91 points (median -4.00), controls +1.31, t -2.37.
  V1 RIGHT: negative in 99.9% of sitting resamples (90% range -11.5 .. -3.1) - not one bad sitting.
  V2 WRONG: it is carried by a few large reversals (-91.7, -53.2, -35.9 ...): dropping 3 leaves -2.20 (t -1.62), dropping 5 -1.05
     (t -1.13); 57-62% of trades fall either way.
  V3 WRONG: on CME NQ futures -1.94 (n 46) vs controls +0.53, t -0.81 - the same sign at a third of the size, not significant.
  V4 WRONG: from his entries 45 of 47 reach +7 within 90 s and all 47 within 30 min, so a 90-s time stop never helps here: +6.06
     vs +7.00 a trade (worst -4.5 vs +7.0); out at 90 s whatever +7.85 but worst -61.5. His +7 exit already sits before the reversal.
  READING: a tendency for a FEW of his trades to snap back hard after the push, not a property of every push. To be decided on his
  next trades (registered: the 90 -> 240 s change is negative on average and the median trade falls).
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid, T_END
from backtest.his_fair_value import on_grid

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_reversal_check.txt"
DATA = ROOT / "strategy_analysis" / "data"


def main():
    out = []
    pr = lambda *a: (print(*a), out.append(" ".join(str(x) for x in a)))
    X, TK = trades(), ticks()
    rng = np.random.default_rng(142)
    X = X[(X.t >= 1800) & (X.t <= T_END - 1860)].copy()
    G = {}
    rows, ctl = [], []
    for r in X.itertuples():
        v = TK.get(r.d)
        if v is None:
            continue
        g = G.setdefault(r.d, grid(v[0], v[1]))
        t = int(r.t)
        p = r.s * (g[t:t + 1801] - g[t])
        if not np.isfinite(p[:601]).all():
            continue
        rows.append(dict(d=r.d, t=t, s=r.s, p=p))
        for m in rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False):
            tc = t + 60 * int(m)
            if 1800 <= tc <= T_END - 700:
                pc = r.s * (g[tc:tc + 601] - g[tc])
                if np.isfinite(pc).all():
                    ctl.append(dict(d=r.d, t=t, p=pc))
    R = pd.DataFrame(rows)
    rev = np.array([q[240] - q[90] for q in R.p])
    crev = np.array([q["p"][240] - q["p"][90] for q in ctl])
    R["rev"] = rev
    # sittings: same day, within 30 min of the previous trade
    R = R.sort_values(["d", "t"]).reset_index(drop=True)
    sid, last = [], (None, -1e9)
    k = -1
    for r in R.itertuples():
        if r.d != last[0] or r.t - last[1] > 1800:
            k += 1
        sid.append(k)
        last = (r.d, r.t)
    R["sit"] = sid
    pr(f"backtest/his_reversal_check.py - {len(R)} of his trades with 30 min of ticks, {R.sit.nunique()} sittings, {len(crev)} controls")
    pr(f"\n   his 90 -> 240 s: {rev.mean():+.2f} points (median {np.median(rev):+.2f}); controls {crev.mean():+.2f}; "
       f"Welch t {stats.ttest_ind(rev, crev, equal_var=False).statistic:.2f}")
    # V1
    sits = R.sit.unique()
    by = {s: R.rev[R.sit == s].to_numpy() for s in sits}
    bs = []
    for _ in range(5000):
        pick = rng.choice(sits, len(sits), replace=True)
        bs.append(np.concatenate([by[s] for s in pick]).mean() - crev.mean())
    bs = np.array(bs)
    pr(f"\nV1 SITTINGS (5,000 resamples of whole sittings): his minus controls negative in {np.mean(bs < 0) * 100:.1f}%; "
       f"90% range {np.percentile(bs, 5):+.2f} .. {np.percentile(bs, 95):+.2f}")
    # V2
    pr("\nV2 OUTLIERS (dropping his largest reversals)")
    o = np.sort(rev)
    for n in (0, 1, 3, 5):
        a = o[n:]
        pr(f"   dropped {n}: mean {a.mean():+.2f}, t vs controls {stats.ttest_ind(a, crev, equal_var=False).statistic:.2f}, "
           f"trades falling {np.mean(a < 0) * 100:.0f}%")
    pr(f"   largest five reversals: {', '.join(f'{x:+.1f}' for x in o[:5])}")
    # V3 CME
    nqd = pickle.loads((DATA / "nq_bbo1s.pkl").read_bytes())
    import backtest.his_tape as TP
    xe = TP.entries()
    hr, cr = [], []
    for key, s in nqd.items():
        a, b = pd.Timestamp(key[0]), pd.Timestamp(key[1])
        gr = pd.date_range(a, b, freq="1s")
        nq = on_grid(s, gr)
        cl = xe[(xe.utc >= a) & (xe.utc <= b)]
        for r in cl.itertuples():
            i = int((pd.Timestamp(r.utc) - a).total_seconds())
            if i + 241 < len(nq) and np.isfinite(nq[i]) and np.isfinite(nq[i + 240]) and np.isfinite(nq[i + 90]):
                hr.append(int(r.s) * (nq[i + 240] - nq[i + 90]))
            for m in rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False):
                j = i + 60 * int(m)
                if 0 <= j and j + 241 < len(nq) and np.isfinite(nq[[j, j + 90, j + 240]]).all():
                    cr.append(int(r.s) * (nq[j + 240] - nq[j + 90]))
    hr, cr = np.array(hr), np.array(cr)
    pr(f"\nV3 CME NQ futures (another market, another vendor): his 90 -> 240 s {hr.mean():+.2f} (n {len(hr)}), controls {cr.mean():+.2f} "
       f"(n {len(cr)}), t {stats.ttest_ind(hr, cr, equal_var=False).statistic:.2f}, trades falling {np.mean(hr < 0) * 100:.0f}%")
    # V4 practice
    pr("\nV4 FROM HIS ENTRIES (Exness mid, no spread; points a trade)")

    def run(p, tgt, tmax):
        h = np.flatnonzero(p[1:tmax + 1] >= tgt)
        return float(tgt) if len(h) else float(p[tmax])

    rules = {"(a) +7, no stop, up to 30 min": (7, 1800), "(b) +7 or out at 90 s": (7, 90), "(c1) +7 or out at 60 s": (7, 60),
             "(c2) +7 or out at 120 s": (7, 120), "(d) out at 90 s whatever": (1e9, 90)}
    for nm, (tgt, tm) in rules.items():
        res = np.array([run(q, tgt, tm) for q in R.p if np.isfinite(q[:tm + 1]).all()])
        pr(f"   {nm:<32} {res.mean():+6.2f}   worst {res.min():+7.1f}   won {np.mean(res > 0) * 100:3.0f}%   n {len(res)}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
