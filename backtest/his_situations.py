"""s136 - Is he MIXING chart setups by situation? (2026-12-11)

THE USER (2026-12-11): "I believe your testing parameters aren't right." The power check: with 57 trades, a single reading he follows
60-70% of the time is mostly missed, and a trader who picks a different setup in each situation looks like ~67% on any one rule.
So: split his trades by SITUATION and test the setup that fits each situation inside it; then the whole mix as one rule.

SITUATIONS AND THEIR SETUPS (fixed before the run; readings from his_chart_link.Charts at closed minutes, 4h on the app clock)
  LEVEL     price within 0.25 x 4h ATR of a 4h swing level or yesterday's high / low
            setup: fade it (buy at a level below, sell at one above) - unless the 1m crossed it in the last 15 min (then follow
            the break: "BREAK" sub-situation)
  TREND DAY not at a level, and today's move so far is at least half of today's range so far (|price - today's open| >=
            0.5 x (today's high - today's low)): follow the day's direction
  RANGE DAY not at a level, the rest: fade the position in today's range (upper half -> sell, lower half -> buy)
MIX RULE = the setup of whatever situation the moment is in.
TESTS (a) per situation: his trades there, his agreement with its setup vs the same at same-sitting control moments in the same
  situation, his race wins there; (b) the mix rule's agreement with his side vs controls; (c) the mix rule as a TRADE every 2
  minutes on all 224 Exness tick days: +-7 race on the mid and quote, points after the half-spread, both halves.

REGISTERED (2026-12-11, before the run)
  M1 the mix agrees with his side 45-62%, not beyond the controls at p < 0.05                                              (70%)
  M2 no situation's setup beats the controls at p < 0.05 (Holm not needed to fail it)                                       (70%)
  M3 as a trade the mix wins 48-52% of mid races on both halves and loses after the spread                                  (85%)

RESULT (2026-12-11, logs/his_situations.txt; 57 trades, 1,140 same-sitting controls, 224 tick days): M1, M2, M3 RIGHT.
  By situation his agreement with the fitting setup: at a level fade 4 of 13 (31%, controls 47%, p 0.28 - he went the other way,
  through or with the push, 9 of 13), after a break follow 6 of 9 (controls 53%, p 0.51), trend day follow 6 of 14 (controls 50%),
  range day fade 14 of 21 (controls 69% - ordinary). The mix agrees 53% (controls 56%, p 0.69). As a trade on 224 days 49.9% of mid
  races (47.9-50.6% by situation, both halves), -1.91 points a trade. He wins in every situation (9/10, 6/7, 10/12, 14/17): his edge
  does not depend on the chart situation. Part 1 the same day (the five readings closest to his description, scored alone, no
  correction): p 0.58-1.00 - the multiple-testing penalty did not hide anything.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_chart_link import Charts
from backtest.his_decompose import trades, ticks
from backtest.break_rules_all_days import races

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_situations.txt"
SITS = ("LEVEL", "BREAK", "TREND DAY", "RANGE DAY")


def situation(ch, T):
    got = ch.at(T)
    if got is None:
        return None
    c, v = got
    i = int(np.searchsorted(ch.mt, T - 60, "right") - 1)
    g = ch.gday[i]
    t0 = int(np.searchsorted(ch.gday[: i + 1], g, "left"))
    p = v["price"]
    hi, lo = ch.H[t0:i + 1].max(), ch.L[t0:i + 1].min()
    atr = v["4h_atr"]
    lv = [x for x in (v["4h_res"], v["4h_sup"], v["y_high"], v["y_low"]) if np.isfinite(x)]
    near = [x for x in lv if abs(x - p) <= 0.25 * atr]
    p15 = ch.C[i - 15]
    if near:
        x = min(near, key=lambda z: abs(z - p))
        if min(p15, p) < x < max(p15, p):
            return "BREAK", (1 if p > x else -1)
        return "LEVEL", (1 if x < p else -1)
    mv = p - v["today_open"]
    if hi > lo and abs(mv) >= 0.5 * (hi - lo):
        return "TREND DAY", int(np.sign(mv))
    return "RANGE DAY", (-1 if p > (hi + lo) / 2 else 1)


def main():
    ch, TK, X = Charts(), ticks(), trades()
    rng = np.random.default_rng(136)
    H, Cn = [], []
    for r in X.itertuples():
        T = int(pd.Timestamp(r.utc).tz_localize("UTC").timestamp())
        s = situation(ch, T)
        if s is None:
            continue
        v = TK.get(r.d)
        won = np.nan
        if v is not None:
            t0 = int(pd.Timestamp(r.d).tz_localize("America/New_York").normalize().tz_convert("UTC").timestamp()) + 34200
            won = races(v[0], v[1], v[2], T - t0, r.s)[0]
        H.append(dict(sit=s[0], call=s[1], side=r.s, won=won))
        for m in rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False):
            sc = situation(ch, T + 60 * int(m))
            if sc:
                Cn.append(dict(sit=sc[0], call=sc[1], side=r.s))
    H, Cn = pd.DataFrame(H), pd.DataFrame(Cn)
    out = [f"backtest/his_situations.py - {len(H)} trades, {len(Cn)} same-sitting controls", "",
           "A. BY SITUATION: his trades, his agreement with that situation's setup, controls in the same situation, his race wins",
           f"   {'situation':<11}{'setup':<34}{'his trades':>11}{'agree':>12}{'controls':>10}{'p':>7}{'race won':>10}"]
    setup = {"LEVEL": "fade the level", "BREAK": "follow the break of the level", "TREND DAY": "follow the day's direction",
             "RANGE DAY": "fade the day's range (upper sell)"}
    for st in SITS:
        h, c = H[H.sit == st], Cn[Cn.sit == st]
        if not len(h):
            out.append(f"   {st:<11}{setup[st]:<34}{0:>11}")
            continue
        ag = int((h.call == h.side).sum())
        cr = (c.call == c.side).mean() if len(c) else 0.5
        p = stats.binomtest(ag, len(h), min(max(cr, 1e-6), 1 - 1e-6)).pvalue
        w = h.won.dropna()
        out.append(f"   {st:<11}{setup[st]:<34}{len(h):>11}{ag:>6} = {ag / len(h) * 100:3.0f}%{cr * 100:>9.0f}%{p:>7.2f}"
                   f"{int(w.sum()):>6}/{len(w)}")
    ag = int((H.call == H.side).sum())
    cr = (Cn.call == Cn.side).mean()
    out += ["", f"B. THE MIX (each moment's setup) vs his side: {ag} of {len(H)} = {ag / len(H) * 100:.0f}%, controls {cr * 100:.0f}%,"
                f" p {stats.binomtest(ag, len(H), cr).pvalue:.2f}"]
    # C. the mix as a trade on every tick day
    clicks = {}
    for r in X.itertuples():
        clicks.setdefault(pd.Timestamp(r.d).normalize(), []).append(int(pd.Timestamp(r.utc).tz_localize("UTC").timestamp()))
    days = sorted(d for d in TK if pd.Timestamp("2026-01-05") <= pd.Timestamp(d) <= pd.Timestamp("2026-11-30"))
    rows = []
    for k_, d in enumerate(days):
        ts, mid, spr = TK[d][:3]
        t0 = int(pd.Timestamp(d).tz_localize("America/New_York").normalize().tz_convert("UTC").timestamp()) + 34200
        cl = clicks.get(pd.Timestamp(d).normalize(), [])
        for t in np.arange(60, ts[-1] - 700, 120):
            T = int(t0 + t)
            if any(abs(T - x) <= 1200 for x in cl):
                continue
            s = situation(ch, T)
            if s is None:
                continue
            rm, rq, pt = races(ts, mid, spr, t, s[1])
            rows.append((d, 0 if k_ < len(days) / 2 else 1, s[0], rm, rq, pt))
    R = pd.DataFrame(rows, columns=["d", "half", "sit", "mid", "quote", "pts"]).dropna(subset=["mid"])
    out += ["", f"C. THE MIX AS A TRADE, every 2 min on {len(days)} tick days (his sittings left out)",
            f"   {'situation':<11}{'calls':>8}{'mid race':>10}{'quote race':>12}{'pts/trade':>11}{'   half1 / half2 mid':>22}"]
    for st in SITS + ("ALL",):
        g = R if st == "ALL" else R[R.sit == st]
        if not len(g):
            continue
        h1, h2 = (g[g.half == z].mid.mean() * 100 for z in (0, 1))
        out.append(f"   {st:<11}{len(g):>8}{g.mid.mean() * 100:>9.1f}%{g.quote.mean() * 100:>11.1f}%{g.pts.mean():>+11.2f}{h1:>13.1f}% / {h2:.1f}%")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    sys.exit(main())
