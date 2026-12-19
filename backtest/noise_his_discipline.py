"""HIS DISCIPLINE ON A REAL EDGE: the NASDAQ noise rule's entries with his exits and his caps (2026-11-27)

THE USER (2026-11-27): "all the other edges we have tried we haven't really tested them on his discipline - scalping strategies and stuff";
he keeps ~10% a month because more is more risk. His habits (s30, s58, s67): small fixed targets (+7 points), cut a stuck trade, at most a
few trades a sitting, stop when green, stop for the month at ~+10%. Tested before: his monthly +10% stop on the noise rule (noise_book.py:
about neutral, CAGR +13.7% vs +14.2% at x3); his package on coin-flip sides (s65 / s81 / s110: lose the spread). NOT tested: his TRADE
discipline wrapped around a side that has an edge. The noise rule is the one intraday NASDAQ side that survived (nq_noise.py: +2.27 bp a day
on CME NQ 2010-2026, Sharpe 0.73).

ENTRIES  exactly fx_intraday_pub.noise() bound-only: every :00 / :30 from 10:00, long above max(open, prev close) x (1 + sigma), short below
         min(...) x (1 - sigma), sigma = 14-day mean |close / open - 1| at that minute; fill at the next minute's open; flat at 16:00.
EXITS    E0 the rule's own (held while the signal holds; this must reproduce nq_noise's +2.27 bp a day)
         HIS-SIZED, in bp of price so 2010 and 2026 are comparable (+7 / -15 points at NASDAQ ~25,000 = 2.8 / 6.0 bp):
         E1 +2.8 bp target, NO stop (his own), else the rule's exit / the close
         E2 +2.8 / -6.0 bp hard stop                  E3 +4 / -6 bp
         BIGGER, same shape: E4 +10 / -20 bp           E5 +20 / -40 bp
         E6 the rule's exit with a -6 bp hard stop added (his 'cut it' only)
         After a target or a stop the rule may enter again at its next :00 / :30 check (a new trade), like him looking for the next one.
CAPS     C1 none; C2 his day: at most 3 trades, stop after the first losing trade, stop once the day is +2 targets.
         Inside a minute that touches both the target and the stop, the stop comes first.
COST     1.27 bp a trade (0.77 spread + 0.5 slippage, as nq_noise). A $300 account at x5 (the 0.05-lot minimum) through noise_book.account,
         with and without his monthly +10% stop.
SPLIT    tune = first 60% of sessions, holdout = the rest (as nq_noise).

REGISTERED BEFORE THE FIRST RUN (2026-11-27)
  D1  Every target-bracket exit (E1-E5) nets less a day than the rule's own exit (E0) on BOTH halves. (75%)
  D2  His-sized brackets (E1-E3) win 55%+ of trades and still net below zero a day (the 1.27 bp cost is ~45% of a 2.8 bp target). (75%)
  D3  His day cap (C2) moves E0 by under 0.3 bp a day (the rule makes ~0.8 trades a day; the cap rarely binds). (70%)
  D4  E6 (only his 'cut it' stop) nets less than E0 on the holdout (momentum trades need room). (65%)
  D5  No variant beats E0 on both halves with a paired t >= 2. (85%)

RESULT (2026-11-27, logs/noise_his_discipline.txt) - HIS TRADE DISCIPLINE DESTROYS A REAL EDGE; HIS MONTHLY STOP IS THE ONE PIECE THAT DOES
  NOT. D1-D5 all right. E0 reproduces nq_noise exactly (+2.27 bp a day, 0.81 trades, 37% won).
  His-sized exits on the SAME entries: +2.8 bp no stop -3.67 bp a day (92% won), +2.8 / -6 -5.46 (64% won), +4 / -6 -4.83, every one
  negative on both halves with paired t -5.7 .. -9.7 against E0; bigger brackets lose less (+10 / -20 -1.77, +20 / -40 +0.15) but every one
  is below the rule's own exit on both halves. Cutting losers only (-6 bp stop) -0.23 a day. Why: the rule makes its money on a few days
  that run (37% of trades win); a small target caps exactly those, and taking 3-4 trades a day instead of 0.8 multiplies the 1.27 bp cost.
  His day cap (3 trades, stop after a loss) on the rule's own exit: +2.03 vs +2.27 bp a day (tune +0.33, holdout -1.10, t -1.3); at x5 the
  fall 65% -> 51% for the typical year $352 vs $365 - about what betting smaller does.
  POST HOC, not registered (scratch check on top of this file): his monthly +10% stop on E0 at x5 - CAGR tune +8.0 -> +10.2%, holdout
  +49.3 -> +56.0%, Sharpe 0.40 -> 0.47 / 1.15 -> 1.35, worst month unchanged (-25.9 / -21.1%); at x3 tune +6.3 -> +9.6%, holdout flat;
  +15% similar, +5% mixed. noise_book.py (B4) found it neutral at x3. A small, unconfirmed lift: the one part of his discipline that does
  not hurt a real edge.

    python -m backtest.noise_his_discipline
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.fx_intraday_pub import TUNE, noise, tstat  # noqa: E402
from backtest.nq_noise import build_sessions, load_nq  # noqa: E402

LOG = ROOT / "logs" / "noise_his_discipline.txt"
COST = 1.27e-4
EXITS = {"E0 rule's own": (None, None), "E1 +2.8 bp, no stop": (2.8, None), "E2 +2.8 / -6 bp": (2.8, 6.0), "E3 +4 / -6 bp": (4.0, 6.0),
         "E4 +10 / -20 bp": (10.0, 20.0), "E5 +20 / -40 bp": (20.0, 40.0), "E6 rule + -6 bp stop": ("rule", 6.0)}


def session_trades(O, H, Lo, C, ub_base, lb_base, sig, tgt, stp, capped):
    """One session. Returns the list of net returns (fraction, cost taken) of the trades taken."""
    Lm = C.shape[0]
    checks = list(range(30, Lm - 1, 30))
    trades, pos, entry, ent_m, day = [], 0, np.nan, -1, 0.0

    def want_at(m):
        c = C[m]
        ub, lb = ub_base * (1 + sig[m]), lb_base * (1 - sig[m])
        return 1 if c > ub else (-1 if c < lb else 0)

    def close_at(px):
        nonlocal pos, day
        r = pos * (px / entry - 1) - COST
        trades.append(r)
        day += r
        pos = 0

    def stopped():
        if not capped:
            return False
        return len(trades) >= 3 or (trades and trades[-1] < 0) or day >= 2 * (tgt if isinstance(tgt, float) else 2.8) * 1e-4

    nxt = 0
    for m in range(30, Lm):
        # manage an open bracket position minute by minute (from the fill minute on)
        if pos != 0 and tgt not in (None, "rule") or (pos != 0 and stp is not None):
            if m >= ent_m:
                hi, lo = H[m], Lo[m]
                worst = (lo if pos > 0 else hi)
                best = (hi if pos > 0 else lo)
                if stp is not None and pos * (worst / entry - 1) <= -stp * 1e-4:
                    close_at(entry * (1 - pos * stp * 1e-4))
                elif isinstance(tgt, float) and pos * (best / entry - 1) >= tgt * 1e-4:
                    close_at(entry * (1 + pos * tgt * 1e-4))
        if nxt < len(checks) and m == checks[nxt]:
            nxt += 1
            w = want_at(m)
            if pos != 0 and (tgt is None or tgt == "rule" or (isinstance(tgt, float) and stp is None)):
                # the rule's own exit / flip still applies (E0, E6, and E1's 'else the rule's exit')
                if w != pos:
                    close_at(O[m + 1])
            if pos == 0 and w != 0 and not stopped():
                pos, entry, ent_m = w, O[m + 1], m + 1
    if pos != 0:
        close_at(C[-1])
    return trades


def run(A, prev, tgt, stp, capped):
    O, H, Lo, C = A["o"], A["h"], A["l"], A["c"]
    n, Lm = C.shape
    op = O[:, :1]
    sig = pd.DataFrame(np.abs(C / op - 1)).rolling(14).mean().shift(1).to_numpy()
    day, nt, wins = np.zeros(n), np.zeros(n), np.zeros(n)
    for i in range(n):
        if not np.isfinite(sig[i, 0]) or not np.isfinite(prev[i]):
            continue
        ub_base, lb_base = max(op[i, 0], prev[i]), min(op[i, 0], prev[i])
        tr = session_trades(O[i], H[i], Lo[i], C[i], ub_base, lb_base, sig[i], tgt, stp, capped)
        day[i], nt[i], wins[i] = sum(tr), len(tr), sum(1 for x in tr if x > 0)
    return day, nt, wins


def paired(base, var, cut):
    d = var - base
    return d.mean() * 1e4, tstat(d), d[:cut].mean() * 1e4, tstat(d[:cut]), d[cut:].mean() * 1e4, tstat(d[cut:])


def main():
    from backtest.noise_book import account, report
    d = load_nq()
    A, dates, prev, _ = build_sessions(d)
    cut = int(len(dates) * TUNE)
    g, _, n0 = noise(A, prev)
    ref = g - COST * n0
    L = [f"backtest/noise_his_discipline.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; NQ cash sessions {len(dates)} "
         f"({dates[0]:%Y-%m}..{dates[-1]:%Y-%m}), tune = first {cut}; cost {COST * 1e4:.2f} bp a trade",
         f"   reference: fx_intraday_pub.noise() on these sessions {ref.mean() * 1e4:+.2f} bp a day", "",
         f"   {'exit':<24}{'cap':<6}{'bp/day':>8}{'t':>6}{'tune':>7}{'hold':>7}{'trades/d':>9}{'won':>6}{'diff vs E0':>11}{'t':>6}"
         f"{'tune d':>7}{'t':>6}{'hold d':>7}{'t':>6}"]
    res = {}
    for name, (tgt, stp) in EXITS.items():
        for capped in (False, True):
            day, nt, w = run(A, prev, tgt, stp, capped)
            res[(name, capped)] = (day, nt, w)
    base = res[("E0 rule's own", False)][0]
    for (name, capped), (day, nt, w) in res.items():
        p = paired(base, day, cut)
        L.append(f"   {name:<24}{'his' if capped else '-':<6}{day.mean() * 1e4:>+8.2f}{tstat(day):>+6.1f}{day[:cut].mean() * 1e4:>+7.2f}"
                 f"{day[cut:].mean() * 1e4:>+7.2f}{nt.mean():>9.2f}{w.sum() / max(nt.sum(), 1) * 100:>5.0f}%{p[0]:>+11.2f}{p[1]:>+6.1f}"
                 f"{p[2]:>+7.2f}{p[3]:>+6.1f}{p[4]:>+7.2f}{p[5]:>+6.1f}")
    L += ["", "   $300 at x5 (the 0.05-lot minimum), every 12-month start; HIS = no new trade for the rest of a month once it is +10%:",
          f"   {'':<34}{'typical':>7}{'bad':>8}{'worst':>8}{'CAGR':>8}{'fall':>7}{'worst mo':>9}{'worst day':>9}{'mo up':>7}{'Sharpe':>7}"]
    idx = dates
    lev = pd.Series(5.0, index=idx)
    for name in ("E0 rule's own", "E1 +2.8 bp, no stop", "E2 +2.8 / -6 bp", "E4 +10 / -20 bp", "E6 rule + -6 bp stop"):
        for capped in (False, True):
            r = pd.Series(res[(name, capped)][0], index=idx)
            for his in (None, 0.10):
                lab = f"{name[:2]} {'his day' if capped else 'no cap'}{' + month +10%' if his else ''}"
                s, *_ = report(lab, account(r, lev, r, his=his), 300.0)
                L.append(s)
    # predictions
    br = ["E1 +2.8 bp, no stop", "E2 +2.8 / -6 bp", "E3 +4 / -6 bp", "E4 +10 / -20 bp", "E5 +20 / -40 bp"]
    d1 = all(paired(base, res[(b, False)][0], cut)[2] < 0 and paired(base, res[(b, False)][0], cut)[4] < 0 for b in br)
    d2 = all(res[(b, False)][2].sum() / res[(b, False)][1].sum() >= 0.55 and res[(b, False)][0].mean() < 0 for b in br[:3])
    d3 = abs(res[("E0 rule's own", True)][0].mean() - base.mean()) * 1e4 < 0.3
    d4 = paired(base, res[("E6 rule + -6 bp stop", False)][0], cut)[4] < 0
    d5 = not any(paired(base, day, cut)[2] > 0 and paired(base, day, cut)[4] > 0 and paired(base, day, cut)[3] >= 2
                 and paired(base, day, cut)[5] >= 2 for (k, c), (day, _, _) in res.items() if k != "E0 rule's own" or c)
    L += ["", "PREDICTIONS",
          f"  D1 every target bracket nets less than E0 on both halves -> {'RIGHT' if d1 else 'WRONG'}",
          f"  D2 his-sized brackets win 55%+ and net below zero -> {'RIGHT' if d2 else 'WRONG'}",
          f"  D3 his day cap moves E0 by < 0.3 bp a day -> {'RIGHT' if d3 else 'WRONG'}",
          f"  D4 E6 nets less than E0 on the holdout -> {'RIGHT' if d4 else 'WRONG'}",
          f"  D5 no variant beats E0 on both halves with paired t >= 2 -> {'RIGHT' if d5 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
