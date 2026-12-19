"""A SECOND LOOK AT HIS CHARTS: quiet tape at the day's extreme -> fade the day? (2026-11-27)

THE USER (2026-11-27): "are you sure, look again, check for patterns". Sorting his 42 tick-day entries by the last 60 s (scratch look,
his_micro_shape.py pages): in QUIET tape (the 60-s move within +-3 points; 12 entries) he mostly traded AGAINST the day near its extreme
- sold near the day's high on an up day / bought near the low on a down day (#2, #9, #17, #28, #43-#46; 8 of 12) - and all 11 resolved
won the +-7 race; in ACTIVE tape that ran his way (14 entries) he mostly went WITH the day near the extreme it was pushing (median position
0.85 of the day's range his way, with the day's move 71%). FOUND BY LOOKING AT HIS TRADES: his own trades fitting it proves nothing.
Only the market can say whether these are rules.

RULES at every 1-minute close + 14 s, 10:00-15:45 New York, Exness USTECm mid (seen days 2026-01..09, fresh 09-15 .. 11-20):
  day move = price minus the 09:30 price; day range = 09:30 .. now; position = (price - low) / (high - low); rng60 = the last 60 s range.
  Q  QUIET FADE   rng60 <= 6 points, |day move| >= 50 points, price in the top 15% of the range on an up day -> SELL (bottom 15% on a down
                  day -> BUY).
  A  ACTIVE FOLLOW rng60 >= 15 points, the last 60 s moved >= 5 points with the day (|day move| >= 50), price in the top 15% of the range
                  on an up day -> BUY (mirror).
  Measure: the +-7 race on the mid, 10 minutes (his own measure); one moment a minute, so neighbouring minutes overlap - day-clustered se.

REGISTERED BEFORE THE FIRST RUN (2026-11-27)
  Q1  The quiet fade wins 46-55% of races on both day sets. (85%)
  Q2  The active follow wins 46-55% on both day sets. (85%)
  Bar for a LEAD: 58%+ on BOTH day sets with at least 100 moments each (his record would need ~88%).

RESULT (2026-11-27, logs/his_quiet_extreme.txt) - WHAT HIS TRADES SHOWED IS NOT A RULE IN THE MARKET. Q2 right; Q1 wrong only because the
  fresh quiet-fade cell (66 moments on 6 days, day se 17 points) read 60.6%; no LEAD. Quiet fade at the day's extreme: 48.7% of 191
  races on 28 seen days - the days his own 11-of-11 quiet fades came from - and 60.6% of 66 on 6 fresh days (noise at that size).
  Active follow at the extreme: 48.3% of 2,735 (seen), 48.2% of 900 (fresh). The same kind of moment he won 11 of 11 times wins about half
  the time when every such moment is counted.

    python -m backtest.his_quiet_extreme
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.his_level_memory import TICKS  # noqa: E402
from backtest.his_race_curve import race2  # noqa: E402

FRESH = ROOT / "strategy_analysis" / "data" / "fresh" / "ustec_tick_days_fresh.pkl"
LOG = ROOT / "logs" / "his_quiet_extreme.txt"


def asof(ts, mid, t):
    i = np.searchsorted(ts, t, "right") - 1
    return mid[i] if i >= 0 else np.nan


def scan(ts, mid):
    out = {"Q": [], "A": []}
    if len(ts) < 1000 or ts[0] > 60:
        return out
    open_px = asof(ts, mid, 0.0)
    for t in np.arange(30 * 60 + 14, 375 * 60 + 14, 60.0):
        j = np.searchsorted(ts, t, "right")
        if j < 10:
            continue
        seg = mid[:j]
        hi, lo = seg.max(), seg.min()
        p = mid[j - 1]
        if hi - lo <= 0:
            continue
        pos = (p - lo) / (hi - lo)
        dm = p - open_px
        k = np.searchsorted(ts, t - 60, "left")
        w = mid[k:j]
        if len(w) < 2:
            continue
        r60, m60 = w.max() - w.min(), p - asof(ts, mid, t - 60)
        if abs(dm) < 50:
            continue
        up = dm > 0
        at_ext = pos >= 0.85 if up else pos <= 0.15
        if not at_ext:
            continue
        if r60 <= 6:
            s = -1 if up else 1
            out["Q"].append(race2(ts, mid, t, s, 600, 7, 7))
        if r60 >= 15 and (m60 >= 5 if up else m60 <= -5):
            s = 1 if up else -1
            out["A"].append(race2(ts, mid, t, s, 600, 7, 7))
    return out


def main():
    L = [f"backtest/his_quiet_extreme.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; +-7 race, 10 min, Exness mid", ""]
    res = {}
    for tag, path in (("seen", TICKS), ("fresh", FRESH)):
        days = {k: v for k, v in pickle.loads(Path(path).read_bytes()).items() if v is not None}
        per = {"Q": [], "A": []}
        for D, dd in sorted(days.items()):
            o = scan(dd[0], dd[1])
            for k in per:
                v = [w for w in o[k] if w is not None]
                if v:
                    per[k].append(v)
        res[tag] = per
        for k, lab in (("Q", "QUIET FADE"), ("A", "ACTIVE FOLLOW")):
            v = per[k]
            allw = np.array([w for d in v for w in d], float)
            if not len(allw):
                L.append(f"   {tag:<6}{lab:<15} n 0")
                continue
            byd = np.array([np.mean(d) for d in v])
            se = byd.std(ddof=1) / np.sqrt(len(byd)) if len(byd) > 2 else np.nan
            L.append(f"   {tag:<6}{lab:<15} n {len(allw):>5}  won {allw.mean() * 100:5.1f}%  day-mean {byd.mean() * 100:5.1f}% "
                     f"(se {se * 100:4.1f})  days {len(byd)}")
    def wr(tag, k):
        a = [w for d in res[tag][k] for w in d]
        return (np.mean(a) if a else np.nan), len(a)
    q1 = all(0.46 <= wr(t, "Q")[0] <= 0.55 for t in res if wr(t, "Q")[1])
    q2 = all(0.46 <= wr(t, "A")[0] <= 0.55 for t in res if wr(t, "A")[1])
    lead = [k for k in ("Q", "A") if all(wr(t, k)[0] >= 0.58 and wr(t, k)[1] >= 100 for t in res)]
    L += ["", "PREDICTIONS",
          f"  Q1 quiet fade 46-55% on both day sets -> {'RIGHT' if q1 else 'WRONG'}",
          f"  Q2 active follow 46-55% on both day sets -> {'RIGHT' if q2 else 'WRONG'}",
          f"  LEAD (58%+ on both sets, n >= 100): {lead if lead else 'none'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
