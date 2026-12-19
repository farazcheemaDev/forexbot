"""s132 - Does NASDAQ CATCH UP to the S&P / Russell at his clicks? (2026-12-11; queue item 9)

s118 (his_macro_lead.py) read each market's OWN move over 5-300 s before his click: nothing. Never tested: the GAP. If NQ fell
behind ES (or RTY) over the last k seconds, a catch-up trader buys NQ; if NQ ran ahead, sells. On the CME 1-second mids
(nq_bbo1s.pkl, cross_bbo1s.pkl, his 31 windows / 46 statement clicks):
  gap(k) = NQ's k-s log return - beta x ES's k-s log return, beta fitted per window on 60-s returns, in units of the gap's own
  sd in that window; signal = -sign(gap) (catch-up). k = 15, 30, 60, 120 s; partners ES and RTY.
Measures: (a) the signal agrees with his side, vs the same at random same-window moments (rank and binomial on |gap| >= 0.5 sd);
(b) as a rule at every 15th second (|gap| >= 1 sd, no click within 60 s): NQ's signed move over the next 60 s in NQ points and
the +-7 race.

PREDICTIONS: C1 no cell agrees with his side at Holm < 0.05 (8 cells); C2 the rule's next-60-s move is within +-0.5 points of 0
and the race 46-55% in every cell (the two contracts are arbitraged within a second, s106: correlation 0.92 at lag 0).

RESULT (2026-12-10, logs/his_catchup.txt): C1 right - catch-up agrees with his side 30-46% (best p 0.052, Holm 0.42); C2 right -
as a rule the next 60 s move -0.28..+0.88 NQ points (se ~0.36) and the race 48.9-51.6%. POST HOC (not tested): every cell is
under 50%, i.e. he leans WITH NASDAQ when it runs ahead of the S&P (ES 61-70% the other way); the same lean as a rule is the
mirror of the catch-up rule and earns nothing.
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_fair_value import on_grid, race
from backtest.his_decompose import holm

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_catchup.txt"
KS = (15, 30, 60, 120)
PART = {"ES": "ES.v.0", "RTY": "RTY.v.0"}
RNG = np.random.default_rng(132)


def main():
    import backtest.his_tape as TP
    x = TP.entries()
    nqd = pickle.loads((DATA / "nq_bbo1s.pkl").read_bytes())
    cr = pickle.loads((DATA / "cross_bbo1s.pkl").read_bytes())
    his = {(p, k): [] for p in PART for k in KS}
    ctl = {(p, k): [] for p in PART for k in KS}
    rule = {(p, k): [] for p in PART for k in KS}
    for key, s in nqd.items():
        a, b = pd.Timestamp(key[0]), pd.Timestamp(key[1])
        grid = pd.date_range(a, b, freq="1s")
        nq = on_grid(s, grid)
        cl = x[(x.utc >= a) & (x.utc <= b)]
        ci = [(int((pd.Timestamp(r.utc) - a).total_seconds()), int(r.s)) for r in cl.itertuples()]
        if not ci:
            continue
        lnq = np.log(nq)
        for pn, code in PART.items():
            v = cr.get((code, key[0]))
            if v is None:
                continue
            lp = np.log(on_grid(v, grid))
            r60n, r60p = lnq[60:] - lnq[:-60], lp[60:] - lp[:-60]
            ok = np.isfinite(r60n) & np.isfinite(r60p)
            if ok.sum() < 300:
                continue
            beta = np.polyfit(r60p[ok], r60n[ok], 1)[0]
            for k in KS:
                g = np.full(len(grid), np.nan)
                g[k:] = (lnq[k:] - lnq[:-k]) - beta * (lp[k:] - lp[:-k])
                sd = np.nanstd(g)
                if not np.isfinite(sd) or sd == 0:
                    continue
                z = g / sd
                sig = lambda i: -np.sign(z[i - 1]) if i - 1 >= k and np.isfinite(z[i - 1]) and abs(z[i - 1]) >= 0.5 else 0
                for i, side in ci:
                    q = sig(i)
                    if q:
                        his[(pn, k)].append(q == side)
                far = [i for i in range(k + 1, len(grid) - 610, 7) if min(abs(i - c) for c, _ in ci) >= 60]
                for i in far:
                    q = sig(i)
                    if q:
                        ctl[(pn, k)].append(q == RNG.choice([-1, 1]))
                for i in range(k + 1, len(grid) - 610, 15):
                    if min(abs(i - c) for c, _ in ci) < 60 or not np.isfinite(z[i - 1]) or abs(z[i - 1]) < 1.0:
                        continue
                    q = int(-np.sign(z[i - 1]))
                    mv = q * (nq[i + 60] - nq[i]) if np.isfinite(nq[i + 60]) and np.isfinite(nq[i]) else np.nan
                    w = race(nq, i, q)
                    rule[(pn, k)].append((mv, np.nan if w is None else float(w)))
    out = [f"backtest/his_catchup.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC - catch-up signal = -sign(NQ gap vs beta x partner)",
           "", "   partner  look s   his side agrees (|gap|>=0.5sd)   random    p     Holm  | rule |gap|>=1sd: next 60 s NQ pts   +-7 race   n"]
    ps, rows = [], []
    for c in his:
        h, r = his[c], ctl[c]
        p = stats.binomtest(sum(h), len(h), 0.5).pvalue if h else 1.0
        ps.append(p)
        R = np.array(rule[c], float) if rule[c] else np.zeros((0, 2))
        mv, rc = R[:, 0][np.isfinite(R[:, 0])], R[:, 1][np.isfinite(R[:, 1])]
        se = mv.std() / np.sqrt(len(mv)) if len(mv) > 1 else np.nan
        rows.append(f"   {c[0]:<8}{c[1]:>6}   {sum(h):>3} of {len(h):<3} = {np.mean(h) * 100 if h else np.nan:4.0f}%        "
                    f"{np.mean(r) * 100 if r else np.nan:4.0f}%  {p:.3f}")
        rows[-1] += "|" + f" {mv.mean():+.2f} (se {se:.2f})            {rc.mean() * 100:4.1f}%   {len(rc)}"
    for ln, hp in zip(rows, holm(ps)):
        ln = ln.split("|")
        out.append(ln[0] + f"  {hp:.2f}  |" + ln[1])
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    sys.exit(main())
