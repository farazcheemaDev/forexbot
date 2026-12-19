"""The 1-minute picture at his click: five readings from the 2026-12-10 test queue (his_strategy s130, 2026-12-11).

He clicks 10-16 s after a 1-minute candle closes and his edge is a push over the next ~60 s (s129). Five readings of that
moment, each SIGNED by a rule (+1 = the reading says buy, -1 = sell, 0 = no call), compared with his side:
  Q1 closed candle direction        - the just-closed minute was up / down
  Q2 engulfing                      - the closed candle's body engulfs the previous one's, in its own direction
  Q3 failed break                   - the closed candle poked above the previous high and closed back inside (-> sell),
                                      or below the previous low and closed back inside (-> buy)
  Q4 forming-candle break           - between the minute's start and the click, the price broke the closed candle's high
                                      first (-> buy) or its low first (-> sell)
  Q5 pullback in a leg              - 15-min leg up and the last 3 min down (-> buy the dip), or the reverse (-> sell)
  Q6 tick run                       - more up-ticks than down-ticks in the last 5 s (-> buy), or the reverse
Agreement with his side at his clicks vs the same rule's agreement with his side at control moments: the same sitting
(+-20 min, whole minutes away, so the same second of the minute). Split by BUY / SELL (Q1 of the queue: his sells won 96%,
buys 71%). Then each rule as a trade at every control moment: the +-7 race on the mid.

PREDICTIONS (before the run): R1 none agrees with his side above 65%; R2 none survives Holm; R3 as rules every one wins the
+-7 race 47-53%; R4 the sell/buy split shows no reading that separates his sells from his buys at p < 0.01.

RESULT (2026-12-10, logs/his_minute_shape.txt; 59 clicks, 1,180 same-sitting controls): agreement with his side 38-57%
against 48-52% at control moments, smallest p 0.39, Holm 1.00; as rules the +-7 race 47.1-53.1%; buys vs sells no split
below p 0.14. R1-R4 right. The just-closed candle, engulfing, failed breaks, the forming candle's break, pullbacks in a leg
and the last 5 s of ticks do not carry his side.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_decompose import trades, ticks, mid_path, race, holm

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_minute_shape.txt"
NAMES = ["Q1 closed candle", "Q2 engulfing", "Q3 failed break", "Q4 forming break", "Q5 pullback in leg", "Q6 tick run 5s"]


def minutes():
    import backtest.mt5_1m as M
    d = pd.read_parquet(M.OUT / "USTECm.parquet")
    return d.t.to_numpy() // 1000, d.o.to_numpy(), d.h.to_numpy(), d.l.to_numpy(), d.c.to_numpy()


def readings(T, MB, tk):
    """T = unix seconds of the decision. Returns the six signed readings or None."""
    mt, O, H, L, C = MB
    i = np.searchsorted(mt, T - 60, "right") - 1          # last minute bar fully closed before T
    if i < 16 or mt[i] + 60 > T or T - mt[i] > 180:
        return None
    sg = lambda x: int(np.sign(x))
    q1 = sg(C[i] - O[i])
    q2 = q1 if (abs(C[i] - O[i]) > abs(C[i - 1] - O[i - 1]) and max(O[i], C[i]) >= max(O[i - 1], C[i - 1])
                and min(O[i], C[i]) <= min(O[i - 1], C[i - 1]) and sg(C[i] - O[i]) != sg(C[i - 1] - O[i - 1])) else 0
    q3 = -1 if (H[i] > H[i - 1] and C[i] < H[i - 1]) else (1 if (L[i] < L[i - 1] and C[i] > L[i - 1]) else 0)
    if q3 and H[i] > H[i - 1] and L[i] < L[i - 1]:
        q3 = 0
    leg, last3 = C[i] - C[i - 15], C[i] - C[i - 3]
    q5 = sg(leg) if (abs(leg) > 0 and sg(last3) == -sg(leg)) else 0
    q4 = q6 = 0
    if tk is not None:
        ts, mid, t0 = tk                                    # ts in seconds from 09:30 NY of that day; t0 = that day's 09:30 unix
        a, b = mt[i] + 60 - t0, T - t0
        ja, jb = np.searchsorted(ts, a, "left"), np.searchsorted(ts, b, "right")
        seg = mid[ja:jb]
        if len(seg):
            up, dn = np.flatnonzero(seg > H[i]), np.flatnonzero(seg < L[i])
            if len(up) and (not len(dn) or up[0] < dn[0]):
                q4 = 1
            elif len(dn):
                q4 = -1
        k0 = np.searchsorted(ts, b - 5, "left")
        dm = np.diff(mid[max(k0 - 1, 0):jb])
        q6 = sg(np.sum(np.sign(dm)))
    return [q1, q2, q3, q4, q5, q6]


def main():
    out = []
    pr = lambda *a: (print(*a), out.append(" ".join(str(x) for x in a)))
    rng = np.random.default_rng(130)
    X, C, MB = trades(), ticks(), minutes()
    his, ctl = [], []
    for r in X.itertuples():
        v = C.get(r.d)
        t0 = int(pd.Timestamp(r.d).tz_localize("America/New_York").normalize().tz_convert("UTC").timestamp()) + 34200
        T = int(pd.Timestamp(r.utc).tz_localize("UTC").timestamp())
        tk = (v[0], v[1], t0) if v is not None else None
        q = readings(T, MB, tk)
        if q is None:
            continue
        his.append(dict(s=r.s, q=q, tick=tk is not None))
        for m in rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False):
            Tc = T + 60 * int(m)
            qc = readings(Tc, MB, tk)
            if qc is None:
                continue
            res = [np.nan] * 6
            if tk is not None:
                for j, sgn in enumerate(qc):
                    if sgn:
                        pth = mid_path(tk[0], tk[1], Tc - t0, sgn, 600)
                        if pth is not None:
                            res[j] = race(*pth, 7)
            ctl.append(dict(s=r.s, q=qc, res=res, tick=tk is not None))
    pr(f"his clicks with minute bars: {len(his)} ({sum(h['tick'] for h in his)} with ticks); control moments {len(ctl)}")
    pr("\nreading               his side agrees (of calls)     control agrees      p       | as a rule at control moments: +-7 race")
    ps, lines = [], []
    for j, nm in enumerate(NAMES):
        hq = [(h["q"][j], h["s"]) for h in his if h["q"][j] != 0 and (j not in (3, 5) or h["tick"])]
        cq = [(c["q"][j], c["s"]) for c in ctl if c["q"][j] != 0 and (j not in (3, 5) or c["tick"])]
        hk, hn = sum(a == s for a, s in hq), len(hq)
        ck, cn = sum(a == s for a, s in cq), len(cq)
        cr = max(ck / cn, 1e-6) if cn else 0.5
        p = stats.binomtest(hk, hn, cr).pvalue if hn else 1.0
        ps.append(p)
        rr = np.array([c["res"][j] for c in ctl], float)
        rr = rr[np.isfinite(rr)]
        lines.append(f"{nm:<22} {hk:>3} of {hn:<3} = {hk / max(hn, 1) * 100:4.0f}%          {ck / max(cn, 1) * 100:4.0f}% of {cn:<4}  {p:.3f}"
                     f"  | {rr.mean() * 100 if len(rr) else float('nan'):4.1f}% of {len(rr)}")
    for ln, a in zip(lines, holm(ps)):
        pr(ln + f"   Holm {a:.2f}")
    pr("\nsplit by his side (agreement of each reading with his side; calls only)")
    pr("reading               his BUYS             his SELLS          Fisher p")
    for j, nm in enumerate(NAMES):
        b = [(h["q"][j] == h["s"]) for h in his if h["s"] > 0 and h["q"][j] != 0 and (j not in (3, 5) or h["tick"])]
        s = [(h["q"][j] == h["s"]) for h in his if h["s"] < 0 and h["q"][j] != 0 and (j not in (3, 5) or h["tick"])]
        p = stats.fisher_exact([[sum(b), len(b) - sum(b)], [sum(s), len(s) - sum(s)]])[1] if b and s else 1.0
        pr(f"{nm:<22} {sum(b):>2} of {len(b):<2} ({sum(b) / max(len(b), 1) * 100:3.0f}%)      {sum(s):>2} of {len(s):<2} ({sum(s) / max(len(s), 1) * 100:3.0f}%)      {p:.2f}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
