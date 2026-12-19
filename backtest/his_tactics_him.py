"""s158b - Does any combination of his tactics look like HIM? (2026-12-12)

THE USER (2026-12-12, during s158): "in all of this can we also find how he does it or key to reverse engr him".
s158 searched for combinations that make MONEY. This file asks a different question of the same building blocks (34 entry calls x
flip x 368 filters): does a combination FIRE at the moments he clicked (more than at his own sitting's other moments) and pick HIS
SIDE - and does that hold on his LATER clicks, not only on the clicks it was chosen on?
CLICKS  his NASDAQ clicks from the CORRECTED trades() (the s153 date fix; the s152 cache predates it), inside 10:00-19:18 New York
  with ticks. CONTROLS: the same sitting, 2-20 minutes before / after, at the same second of the minute, never within 60 s of a click.
SPLIT   clicks in time order: the first two thirds CHOOSE, the last third READS.
PART A  the 200 money combinations of s158 (top by train): fire rate at his clicks vs controls, agreement with his side.
PART B  imitation search: every call x flip x (0-1 filter) = 25,228 rules, scored on the EARLY clicks by the agreement z among the
  clicks it fires on (>= 6 fired) plus the fire-lift z; the best 20 read on LATER clicks. Null: the same search with his sides
  shuffled within each day (200 shuffles) - how good does the best early rule look when there is nothing to find?
REGISTERED (2026-12-12, before the run)
  H1 no money combination agrees with his side on his later clicks above chance at Holm p < 0.05                (90%)
  H2 the best early imitation rules agree with his later clicks 35-65% (i.e. chance)                            (80%)
  H3 the best early imitation score sits inside the shuffled-sides null (p > 0.05)                               (75%)
RESULT (2026-12-12, logs/his_tactics_him.txt; 46 clicks with ticks in the window, 30 early / 16 later, 1,618 controls) - NOTHING
  LOOKS LIKE HIM. A: the 200 money combinations fire at his clicks 5 times in all (0 of 5 his side) - rare memorised setups,
  unrelated to his trading; 0 of 200 above chance on later clicks (H1 right). B: the best early imitation rules (e.g. against the
  last 60 s when the last 10 s are quiet, 6 of 7) agree with his LATER clicks 33 of 79 = 41.8% (H2 right); the best early score
  4.66 is BELOW the shuffled-sides null's median 5.25 (p 0.955, H3 right): random sides match the tactics as well as his do.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import backtest.his_rule_search as R
import backtest.his_rare_search as S
import backtest.his_rare_check as K
from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid, T_END, day_state
from backtest.his_chart_link import Charts

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_tactics_him.txt"
CACHE = ROOT / "strategy_analysis" / "data" / "his_tactics_him_rows.pkl"
TOP = ROOT / "strategy_analysis" / "data" / "his_tactics_top200.pkl"


def build():
    if CACHE.exists():
        return pd.read_pickle(CACHE)
    X, TK = trades(), ticks()
    C = Charts()
    key = {str(d)[:10]: d for d in TK}
    rows = []
    for ci, r in enumerate(X.sort_values("utc", kind="stable").itertuples()):
        d = str(r.d)[:10]
        if d not in key or not (1800 <= r.t <= T_END - 700):
            continue
        ts, mid = TK[key[d]][0], TK[key[d]][1]
        g = grid(ts, mid)
        st = day_state(g)
        sec = np.floor(ts).astype(np.int64)
        cnt = np.bincount(sec[(sec >= 0) & (sec < len(g))], minlength=len(g)).astype(float)
        d0 = R.ny0(key[d])
        allc = X[X.d == r.d].t.to_numpy()
        row = R.moment(C, g, cnt, st, d0, int(r.t))
        if row is None:
            continue
        row.update(day=d, click=ci, kind="his", side=int(r.s), t=int(r.t))
        rows.append(row)
        for k in list(range(-20, -1)) + list(range(2, 21)):
            t = int(r.t) + 60 * k
            if not (1800 <= t <= T_END - 700) or np.min(np.abs(allc - t)) <= 60:
                continue
            q = R.moment(C, g, cnt, st, d0, t)
            if q is not None:
                q.update(day=d, click=ci, kind="ctl", side=int(r.s), t=t)
                rows.append(q)
    F = pd.DataFrame(rows)
    pd.to_pickle(F, CACHE)
    return F


def matrices(sp, F):
    cond = []
    for v in R.VARS:
        x = F[v].to_numpy(float)
        q = np.where(np.isfinite(x), np.searchsorted(sp.q5[v], x), -1)
        cond += [(q >= a) & (q <= b) for a, b in sp.ranges]
        cond += [np.isfinite(x) & (x <= sp.q10[v][0]), np.isfinite(x) & (x >= sp.q10[v][1])]
    return np.array(cond, bool), F[R.CALLS].to_numpy(np.int8).T


def fires(cond, call, rule):
    c, f, cs = rule[:3]
    side = call[c] * f
    m = side != 0
    for j in cs:
        m &= cond[j]
    return side, m


def score(side, m, his_side, hi, ci_click, ci_ctl, sel):
    """agreement among fired clicks in sel; fire lift vs the same clicks' controls"""
    h = hi & sel
    k = int((m & h).sum())
    a = int(((side == his_side) & m & h).sum())
    fc = m[h].mean() if h.any() else 0.0
    ctl = (~hi) & np.isin(ci_ctl, ci_click[h])
    fq = m[ctl].mean() if ctl.any() else 0.0
    return k, a, fc, fq, int(h.sum()), int(ctl.sum())


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    F = build()
    sp = S.Rare(K.load())
    cond, call = matrices(sp, F)
    hi = (F.kind == "his").to_numpy()
    his_side = F.side.to_numpy()
    click = F.click.to_numpy()
    ck = np.sort(F.loc[hi, "click"].unique())
    cut = ck[int(len(ck) * 2 / 3)]
    early_c, later_c = ck[ck < cut], ck[ck >= cut]
    E = np.isin(click, early_c)
    L = np.isin(click, later_c)
    pr(f"backtest/his_tactics_him.py - his clicks {hi.sum()} ({len(early_c)} early choose / {len(later_c)} later read), "
       f"controls {(~hi).sum()}")
    pr(f"  early clicks to {F[hi & E].day.max()}, later clicks from {F[hi & L].day.min()}")

    def show(rule, label):
        side, m = fires(cond, call, rule)
        res = []
        for nm, sel in (("early", E), ("later", L)):
            k, a, fc, fq, nh, nc = score(side, m, his_side, hi, click, click, sel)
            res.append((k, a, fc, fq))
        (k1, a1, f1, q1), (k2, a2, f2, q2) = res
        pr(f"  {label}: early agrees {a1}/{k1}, fires {f1 * 100:.0f}% of clicks vs {q1 * 100:.0f}% of controls | "
           f"later agrees {a2}/{k2}, fires {f2 * 100:.0f}% vs {q2 * 100:.0f}%")
        return res

    # PART A
    pr("\nPART A - the 200 money combinations of s158 at his clicks")
    if TOP.exists():
        top = pd.read_pickle(TOP)
        pv, rows = [], []
        for r, _ in top:
            side, m = fires(cond, call, r)
            k, a, fc, fq, nh, nc = score(side, m, his_side, hi, click, click, L)
            ka, aa, fca, fqa, _, _ = score(side, m, his_side, hi, click, click, E | L)
            p = stats.binomtest(a, k, 0.5, alternative="greater").pvalue if k else 1.0
            pv.append(p)
            rows.append((r, ka, aa, fca, fqa, k, a))
        ps = np.array(pv)
        order = np.argsort(ps)
        adj = np.maximum.accumulate((len(ps) - np.arange(len(ps))) * ps[order])
        nsig = int((np.minimum(adj, 1) < 0.05).sum())
        fired_all = np.array([x[1] for x in rows])
        agree_all = np.array([x[2] for x in rows])
        fc_all = np.array([x[3] for x in rows])
        fq_all = np.array([x[4] for x in rows])
        pr(f"  fire at his clicks: median {np.median(fc_all) * 100:.1f}% vs controls {np.median(fq_all) * 100:.1f}%; "
           f"combinations that fire at >= 3 of his clicks: {(fired_all >= 3).sum()} of 200")
        tot_k, tot_a = fired_all.sum(), agree_all.sum()
        pr(f"  side agreement, all clicks, pooled over the 200: {tot_a}/{tot_k} = {tot_a / max(tot_k, 1) * 100:.1f}%")
        pr(f"  on LATER clicks: combinations agreeing above chance at Holm p < 0.05: {nsig} of 200")
        best = sorted(rows, key=lambda x: -(x[2] - x[1] / 2) / np.sqrt(max(x[1], 1) / 4))[:5]
        for r, ka, aa, fca, fqa, k, a in best:
            pr(f"   {sp.name(r[:3])} | exit {r[3]}: all clicks {aa}/{ka}, fires {fca * 100:.0f}% vs {fqa * 100:.0f}%; later {a}/{k}")
    else:
        pr("  (top-200 file not yet written - run backtest.his_tactics_search first)")

    # PART B
    pr("\nPART B - imitation search on the early clicks, read on the later clicks")
    rules = [(c, f, cs) for c in range(len(R.CALLS)) for f in (-1, 1) for cs in [()] + [(j,) for j in range(sp.ncond)]]

    he = np.flatnonzero(hi & E)
    ctl = (~hi) & E
    pre = []
    for r in rules:
        side, m = fires(cond, call, r)
        fe = m[he]
        if fe.sum() < 6:
            continue
        fc, fq = fe.mean(), m[ctl].mean()
        nh, nq = len(he), ctl.sum()
        pp = (fe.sum() + m[ctl].sum()) / (nh + nq)
        zl = (fc - fq) / np.sqrt(pp * (1 - pp) * (1 / nh + 1 / nq)) if 0 < pp < 1 else 0.0
        pre.append((r, he[fe], side[he[fe]], max(zl, 0.0), fc, fq))

    def search(hs, sel=None):
        best = []
        for r, idx, sd, zl, fc, fq in pre:
            k = len(idx)
            a = int((sd == hs[idx]).sum())
            best.append(((a - k / 2) / np.sqrt(k / 4) + zl, r, k, a, fc, fq))
        best.sort(key=lambda x: -x[0])
        return best

    B = search(his_side, E)
    pr(f"  rules with >= 6 fires on early clicks: {len(B)}")
    lat_k, lat_a = 0, 0
    for sc, r, k, a, fc, fq in B[:20]:
        side, m = fires(cond, call, r)
        k2, a2, f2, q2, _, _ = score(side, m, his_side, hi, click, click, L)
        lat_k += k2
        lat_a += a2
        if B.index((sc, r, k, a, fc, fq)) < 8:
            pr(f"   score {sc:.2f} {sp.name(r)}: early {a}/{k}, fires {fc * 100:.0f}% vs {fq * 100:.0f}% | later {a2}/{k2}, "
               f"fires {f2 * 100:.0f}% vs {q2 * 100:.0f}%")
    pr(f"  best 20 on LATER clicks, pooled: {lat_a}/{lat_k} = {lat_a / max(lat_k, 1) * 100:.1f}% agree "
       f"(binomial p {stats.binomtest(lat_a, lat_k, 0.5, alternative='greater').pvalue if lat_k else 1:.3f}; correlated rules)")
    rng = np.random.default_rng(158)
    null = []
    days = F.day.to_numpy()
    for i in range(200):
        hs = his_side.copy()
        for c in early_c:
            if rng.random() < 0.5:
                hs[click == c] *= -1
        nb = search(hs, E)
        null.append(nb[0][0] if nb else 0)
        if i % 50 == 0:
            print(f"    null {i}/200", flush=True)
    null = np.array(null)
    pr(f"  best early score {B[0][0]:.2f} vs shuffled-sides null: median {np.median(null):.2f}, 95th {np.quantile(null, 0.95):.2f}, "
       f"p = {(null >= B[0][0]).mean():.3f}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
