"""s134 - The break-following rules from s133 on EVERY tick day, not only his sittings (2026-12-11)

s133 found that inside his ~49 sittings five "follow the break" readings won 56-57% of +-7 races at control moments:
  A7 beyond the latest confirmed 4h swing high (buy) / low (sell)     D1 above (buy) / below (sell) yesterday's close
  D4 beyond yesterday's high (buy) / low (sell)                       B8 beyond the latest 1m swing high / low (2 h, 3-bar fractal)
  C4 the 1m crossed a 4h level (4h swing or yesterday's high / low) in the last 15 min and is beyond it -> follow
Same code (his_chart_link.Charts.at, closed minutes only, 4h on the UTC+3 app clock). Moments: every 2 minutes of every Exness tick
day 2026-01..11 (09:30 New York onwards, as far as the tick cache runs), each rule's call -> the +-7 race on the tick MID and on the
QUOTE (buy at the ask, sell at the bid: the half-spread is paid), and points a trade after the spread (+-7 minus the half-spread,
as s131). Split: inside his sittings (within 20 min of a click) vs every other moment; first half of the days vs second half.
Baselines: BUY at every moment (the drift) and the call's mirror. Day-clustered t of (race win - 0.5) on the mid.

REGISTERED BEFORE THE RUN (2026-12-11)
  R1 on the moments OUTSIDE his sittings every rule wins the mid race 48-54%: the 56-57% was his sittings, not the rule.   (70%)
  R2 after the spread every rule loses points a trade on both halves.                                                      (85%)
  R3 no rule has day-clustered t >= 3 on the mid race outside his sittings.                                               (75%)

RESULT (2026-12-11, logs/break_rules_all_days.txt; 224 tick days, ~20,000-53,000 calls a rule): R1, R2, R3 RIGHT - DEAD.
Outside his sittings every rule wins the mid race 48.3-50.3% (the buy-every-moment baseline 49.4%), on both halves; after the
half-spread every rule loses -1.85..-2.14 points a trade; day-clustered t is 0 or negative (-0.6..-4.3). Even inside his sittings,
read every 2 minutes, they are 47-52%: s133's 56-57% came from its control moments (near his clicks, same second) and was noise.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from backtest.his_chart_link import Charts
from backtest.his_decompose import trades, ticks

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "break_rules_all_days.txt"
RULES = {"A7": "4h structure break", "D1": "vs yesterday's close", "D4": "beyond yesterday's high/low", "B8": "1m structure break",
         "C4": "1m broke a 4h level", "BUY": "buy every moment (drift)"}


def races(ts, mid, spr, t, s):
    """(mid race, quote race, points after the half-spread) for side s entered at second t; NaN if undecided / not covered."""
    i = np.searchsorted(ts, t, "right") - 1
    j = np.searchsorted(ts, t + 600, "right")
    if i < 0 or j - i < 5 or ts[-1] < t + 120:
        return np.nan, np.nan, np.nan
    pm = s * (mid[i + 1:j] - mid[i])
    out = []
    for p in (pm, pm - spr[i] / 2):
        up, dn = np.flatnonzero(p >= 7), np.flatnonzero(p <= -7)
        out.append(np.nan if not len(up) and not len(dn) else (1.0 if len(up) and (not len(dn) or up[0] < dn[0]) else 0.0))
    pts = np.nan if np.isnan(out[1]) else (7.0 if out[1] else -7.0) - spr[i] / 2
    return out[0], out[1], pts


def main():
    ch, TK, X = Charts(), ticks(), trades()
    clicks = {}
    for r in X.itertuples():
        clicks.setdefault(pd.Timestamp(r.d).normalize(), []).append(int(pd.Timestamp(r.utc).tz_localize("UTC").timestamp()))
    days = sorted(d for d in TK if pd.Timestamp("2026-01-05") <= pd.Timestamp(d) <= pd.Timestamp("2026-11-30"))
    half = {d: (0 if k < len(days) / 2 else 1) for k, d in enumerate(days)}
    rows = []
    for d in days:
        ts, mid, spr = TK[d][:3]
        t0 = int(pd.Timestamp(d).tz_localize("America/New_York").normalize().tz_convert("UTC").timestamp()) + 34200
        cl = clicks.get(pd.Timestamp(d).normalize(), [])
        for t in np.arange(60, ts[-1] - 700, 120):
            T = int(t0 + t)
            got = ch.at(T)
            if got is None:
                continue
            c = got[0]
            sit = any(abs(T - x) <= 1200 for x in cl)
            for k in RULES:
                q = 1 if k == "BUY" else c[k]
                if not q:
                    continue
                rm, rq, pt = races(ts, mid, spr, t, q)
                rows.append((d, half[d], sit, k, q, rm, rq, pt))
    R = pd.DataFrame(rows, columns=["d", "half", "sit", "rule", "side", "mid", "quote", "pts"])
    out = [f"backtest/break_rules_all_days.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC - {len(days)} tick days, moments every 2 min",
           "", f"   {'rule':<32}{'where':<16}{'calls':>7}{'mid race':>10}{'day t':>7}{'quote race':>12}{'pts/trade':>11}{'  half1 / half2 mid race':>26}"]

    def line(g, k, where):
        g = g.dropna(subset=["mid"])
        if not len(g):
            return
        dm = g.groupby("d").mid.mean() - 0.5
        t = dm.mean() / (dm.std() / np.sqrt(len(dm))) if len(dm) > 2 else np.nan
        h = [g[g.half == z].mid.mean() * 100 for z in (0, 1)]
        out.append(f"   {k + ' ' + RULES[k]:<32}{where:<16}{len(g):>7}{g.mid.mean() * 100:>9.1f}%{t:>7.1f}{g.quote.mean() * 100:>11.1f}%"
                   f"{g.pts.mean():>+11.2f}{h[0]:>15.1f}% / {h[1]:.1f}%")
    for k in RULES:
        g = R[R.rule == k]
        line(g[g.sit], k, "his sittings")
        line(g[~g.sit], k, "all other")
        if k != "BUY":
            gb = g[~g.sit]
            out.append(f"   {'':<32}{'  of which':<16} buy calls {gb[gb.side > 0].mid.mean() * 100:.1f}% ({(gb.side > 0).sum()}), "
                       f"sell calls {gb[gb.side < 0].mid.mean() * 100:.1f}% ({(gb.side < 0).sum()})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    sys.exit(main())
