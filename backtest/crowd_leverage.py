"""THE CROWD-SQUEEZE BOOK ALONE, WITH LEVERAGE: 1x / 2x / 3x / 5x / 10x on a $300 account, liquidation checked hour by hour (2026-12-13)

THE USER (2026-12-13): "run the crowd squeeze only heavy book with full leverage". The crowd book (news/positioning_hist.py, the live
news/crowd_paper.py's rule): every Monday and Thursday, the PIT top-40 ranked by the crowd's long / short account ratio; LONG the quarter
the crowd is most short, SHORT the quarter it is most long, 0.5 a side of each sleeve, held a week; two sleeves (Monday, Thursday), half the
account each; 12bp on turnover, funding charged. Backtest: +37% / +48% a year at 1x (t ~1.8-2.0); live paper +12.1% in 7 weeks.
LEVERAGE  every leg's weight x L (gross L x 1.0 per sleeve). Within a week a sleeve's equity = its week-open equity x (1 + L x (V - 1)),
  V = the basket's value per unit; the book's weekly result is positioning_hist.book's exactly (same legs, fee, funding).
LIQUIDATION  the account (both sleeves, cross margin) is marked every HOUR at each leg's WORST price in that hour (shorts at the hour's high,
  longs at its low - all at once, a pessimistic bound); if that worst value reaches 0 the account is gone. Also printed: the worst hour as
  a share of the account.
OUTPUT  per L: CAGR, typical / bad / worst 12 months on $300 (rolling 52 weeks), biggest fall (on the worst-hour path), worst week, share of
  weeks up, liquidated or not; the first 60% / last 40% of weeks separately.
REGISTERED (2026-12-13, before the run)
  L1 at 1x: CAGR +30..+60% a year, biggest fall 20-45%                                                              (65%)
  L2 the worst-hour path wipes the account out at 5x or below                                                         (55%)
  L3 the highest CAGR comes at 3x or less                                                                             (70%)
RESULT (2026-12-13, logs/crowd_leverage.txt) - L1, L2, L3 right. 242 + 243 weeks, 2022-01 .. 2026-09 (PIT, no hindsight haircut needed);
  the hourly path matches the backtest's weekly results (median gap 0.11 points).
    1x  $300 -> $1,587  CAGR +43%   typical 12 months $398, bad $339, worst $254; biggest fall 32%, worst week -10%, 57% of weeks up
    2x          $5,532        +87%   typical $502, bad $363, worst $198; fall 56%, worst week -20%
    3x         $13,372       +126%   typical $600, bad $345, worst $142; fall 73%, worst week -29%
    5x  LIQUIDATED 2025-10-10 (the crash hour) after reaching ~$1,400
   10x  LIQUIDATED 2022-05-11 (the LUNA week)
  By period (to 2024-11-04 / after): 1x +23% / +80%, 2x +44% / +177%, 3x +62% / +274% a year - most of the money is 2025-26 (the
  squeeze-heavy small coins). The worst-hour marks put every leg at its worst price at once: a pessimistic bound on liquidation.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from news import positioning_hist as ph
from backtest import pair_lab as pl

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "crowd_leverage.txt"
LEVS = (1, 2, 3, 5, 10)


def sleeve_weeks(wd, anchors, el, C, Fd, cff, piv, H):
    D = ph.panel(wd, anchors, el, C, Fd, cff, piv)
    _, ref = ph.book(D, "crowd", ph.SIGN["crowd"])
    weeks, prev_l, prev_s = [], set(), set()
    for a, g in D.groupby("a"):
        g = g.dropna(subset=["crowd"]).set_index("s")
        if len(g) < 16:
            continue
        ln, sn = ph.quarters(g["crowd"])
        fee = ph.turnover_fee(prev_l, prev_s, ln, sn)
        prev_l, prev_s = ln, sn
        d0 = a - pd.Timedelta(days=1)
        hrs = pd.date_range(a, a + pd.Timedelta(days=7), freq="h", inclusive="left")
        Vc = pd.Series(0.0, index=hrs)
        Vw = pd.Series(0.0, index=hrs)
        for s in ln | sn:
            w = 0.5 / len(ln) if s in ln else -0.5 / len(sn)
            p0 = C.at[d0, s]
            h = H.get(s)
            if h is None or not np.isfinite(p0):
                continue
            hh = h.set_index("time").reindex(hrs).ffill()
            cl = hh.close.fillna(p0).to_numpy() / p0 - 1
            adv = (hh.low if w > 0 else hh.high).fillna(hh.close).fillna(p0).to_numpy() / p0 - 1
            Vc += w * cl
            Vw += w * adv
        weeks.append(dict(a=a, fee=fee, Vc=Vc, Vw=Vw, ref=float(ref.get(a, np.nan))))
    return weeks


def simulate(S, L):
    """S = list of (sleeve, week dicts); account = two sleeves of half the start each, cross-margined."""
    E = {"mon": 150.0, "thu": 150.0}
    marks = []           # (hour, account close value, account worst value)
    wk_ret = []
    events = sorted([(w["a"], k, w) for k, ws in S.items() for w in ws], key=lambda x: x[0])
    # hourly timeline: for each hour, each sleeve's current week
    cur = {"mon": None, "thu": None}
    alive = True
    for idx, (a, k, w) in enumerate(events):
        # close the previous week of sleeve k at its exact backtest result
        if cur[k] is not None:
            pw = cur[k]
            E[k] = max(E[k] * (1 + L * pw["ref"]), 0.0)
            wk_ret.append((pw["a"], k, L * pw["ref"]))
        w = dict(w)
        w["E0"] = E[k]                       # the fee is inside the week's result (ref) and is taken off the hourly path below
        cur[k] = w
        # mark hours until the next event
        t_next = events[idx + 1][0] if idx + 1 < len(events) else a + pd.Timedelta(days=7)
        hrs = pd.date_range(a, t_next, freq="h", inclusive="left")
        for hr in hrs:
            vc = vw = 0.0
            for kk in ("mon", "thu"):
                c = cur[kk]
                if c is None:
                    vc += E[kk]
                    vw += E[kk]
                    continue
                if hr in c["Vc"].index:
                    vc += c["E0"] * (1 + L * (c["Vc"].at[hr] - c["fee"]))
                    vw += c["E0"] * (1 + L * (c["Vw"].at[hr] - c["fee"]))
                else:
                    vc += c["E0"] * (1 + L * c["ref"])
                    vw += c["E0"] * (1 + L * c["ref"])
            marks.append((hr, vc, vw))
            if vw <= 0:
                alive = False
                break
        if not alive:
            break
    M = pd.DataFrame(marks, columns=["t", "close", "worst"]).set_index("t")
    return M, alive, pd.DataFrame(wk_ret, columns=["a", "sleeve", "r"])


def stats(M, start=300.0):
    eq = M.close.resample("W").last().dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (max(eq.iloc[-1], 1e-9) / start) ** (1 / yrs) - 1 if yrs > 0 else np.nan
    roll = (eq / eq.shift(52)).dropna()
    peak = M.close.cummax()
    fall = 1 - (M.worst / peak).min()
    wk = eq.pct_change().dropna()
    return dict(end=eq.iloc[-1], cagr=cagr, typ=300 * roll.median() if len(roll) else np.nan,
                bad=300 * roll.quantile(0.25) if len(roll) else np.nan, worst12=300 * roll.min() if len(roll) else np.nan,
                fall=fall, worst_wk=wk.min(), up=(wk > 0).mean())


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    anchors, el, F, C, Fd, cff, piv = ph.inputs()
    H = pl.hourly_all()
    S = {k: sleeve_weeks(wd, anchors, el, C, Fd, cff, piv, H) for wd, k in ((0, "mon"), (3, "thu"))}
    gaps = [abs((w["Vc"].iloc[-1] - w["fee"]) - w["ref"]) for ws in S.values() for w in ws if np.isfinite(w["ref"])]
    pr(f"backtest/crowd_leverage.py - crowd book, {len(S['mon'])} Monday + {len(S['thu'])} Thursday weeks "
       f"({S['mon'][0]['a'].date()} .. {S['thu'][-1]['a'].date()}); hourly path vs the backtest's weekly result: median gap "
       f"{np.median(gaps) * 100:.2f} points (funding and the daily-vs-hourly close; the weekly results used are the backtest's)")
    allw = sorted({w["a"] for ws in S.values() for w in ws})
    cut = allw[int(len(allw) * 0.6)]
    pr(f"\n  {'lev':>4} {'$300 ->':>10} {'CAGR':>8} {'typical yr':>11} {'bad yr':>8} {'worst yr':>9} {'biggest fall':>13} {'worst week':>11} "
       f"{'weeks up':>9}  liquidated?")
    res = {}
    for L in LEVS:
        M, alive, W = simulate(S, L)
        st = stats(M)
        res[L] = (st, alive, M)
        pr(f"  {L:>3}x {st['end']:>10,.0f} {st['cagr'] * 100:>+7.0f}% {st['typ']:>11,.0f} {st['bad']:>8,.0f} {st['worst12']:>9,.0f} "
           f"{st['fall'] * 100:>12.0f}% {st['worst_wk'] * 100:>+10.0f}% {st['up'] * 100:>8.0f}%  "
           f"{'no' if alive else 'YES, ' + str(M.index[-1].date())}")
    pr(f"\n  BY PERIOD (first 60% of weeks to {cut.date()} / the rest): CAGR")
    for L in LEVS:
        M = res[L][2]
        a1 = M[M.index < cut]
        a2 = M[M.index >= cut]
        g = lambda X: (X.close.iloc[-1] / X.close.iloc[0]) ** (365.25 / max((X.index[-1] - X.index[0]).days, 1)) - 1 if len(X) > 24 and X.close.iloc[0] > 0 else np.nan
        pr(f"  {L:>3}x  {g(a1) * 100:+8.0f}%   {g(a2) * 100 if len(a2) else float('nan'):+8.0f}%")
    s1 = res[1][0]
    best = max((L for L in LEVS if res[L][1]), key=lambda L: res[L][0]["cagr"], default=None)
    wipe = [L for L in LEVS if not res[L][1]]
    pr("\n  PREDICTIONS")
    pr(f"   L1 1x CAGR +30..+60%, fall 20-45% -> {'RIGHT' if 0.3 <= s1['cagr'] <= 0.6 and 0.2 <= s1['fall'] <= 0.45 else 'WRONG'} "
       f"({s1['cagr'] * 100:+.0f}%, {s1['fall'] * 100:.0f}%)")
    pr(f"   L2 wiped out at 5x or below -> {'RIGHT' if any(L <= 5 for L in wipe) else 'WRONG'} (wiped: {wipe or 'none'})")
    pr(f"   L3 best CAGR at 3x or less -> {'RIGHT' if best is not None and best <= 3 else 'WRONG'} (best {best}x)")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
