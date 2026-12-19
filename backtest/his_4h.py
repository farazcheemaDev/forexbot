"""s126 - THE 4-HOUR CHART AND ITS LEVELS: does his side follow the 4h trend or 4h support / resistance? (2026-12-10)

THE USER (2026-12-10), after talking to him: "there is no private source; he said he watches the 4-hour chart and then the 1-minute,
he checks levels (support and resistance) and the news ... basically he watches everything". Every earlier direction test read the chart
from 15 s to 60 min back (s36, s81, s86, s119); none read the 4-HOUR chart or 4-hour levels. This does.

DATA  HistData NSXUSD 1-minute bars (DST-gap fixed; his broker's price = this + a constant), 2010-11..2026-09; his 46 statement NASDAQ
  entries (clock: UTC+4 to the EU change, UTC+5 after - his_tape.entries). Only bars CLOSED at or before his click are used, plus the
  forming 4-hour bar up to the click (built from closed minutes).
4-HOUR BARS  his platform's 4h candles start on its server clock, which we do not know, so all four phases are run: 4h bins starting at
  00/04/08... UTC + k hours, k = 0, 1, 2, 3 (k = 1 is a UTC+3 server, k = 2 a UTC+2 one).
FEATURES (each gives a side, +1 buy / -1 sell)
  F1 last CLOSED 4h candle's colour (close > open -> buy)
  F2 4h trend: last closed 4h close vs the EMA(20) of 4h closes
  F3 the FORMING 4h candle so far (price now vs its open)
  F4 4h range position: price in the top third of the last 20 closed 4h bars' range -> sell (resistance), bottom third -> buy (support);
     middle third -> no call
  F5 4h swing levels: the nearest confirmed 4h fractal high above and low below (2 bars each side, last 60 bars); closer to the high ->
     sell, closer to the low -> buy (support / resistance by swings)
  F2 and F4 / F5 also COMBINED as the textbook read: trade the 4h trend's way only at the matching level (F2 = buy and F5 = buy, or both
  sell) - F6; no call otherwise.
MEASURES  (a) at his clicks: share of calls equal to his side (binomial vs 50%; Holm over 6 features x 4 phases = 24);
  (b) as rules: at every 30th minute of 09:30-16:00 New York, 2019-01..2026-09, the +-7 race on 1-minute bars (high / low; a bar touching
  both = dropped), win share of the call, by year-half (2019-22 / 2023-26).

REGISTERED BEFORE THE FIRST RUN (2026-12-10)
  H1  No feature agrees with his side >= 70% in any phase; none passes Holm.                                        (80%)
  H2  As rules, every feature wins 47-53% of +-7 races on both spans.                                               (85%)
  H3  F2 (4h trend) agrees with his side 55-65% in the k = 1 / 2 phases - a lean, not a signal.                     (35%)

RESULT (2026-12-10, at his clicks; the rule part B was too slow and was stopped - not needed once part A came out at chance):
  his side vs the 4-hour chart, 46 statement entries, all four 4h phases (k = 0..3):
    F1 last 4h candle 43-50%   F2 4h trend (EMA20) 43-54%   F3 forming 4h candle 48-53%   F4 4h range third 50-52% (30-31 calls)
    F5 4h swing levels (support / resistance) 44-46% (41 calls)   F6 trend at a matching level 38-53% (15-20 calls)
  smallest raw p 0.454, Holm 1.00. H1 right; H3 wrong (F2 43-54%, not 55-65%); H2 not run. He may well LOOK at the 4-hour chart and its
  levels, but his side does not follow them: the 4h trend, the 4h candles and 4h support / resistance agree with him about half the time.

    python -m backtest.his_4h
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

LOG = ROOT / "logs" / "his_4h.txt"
FEATS = ("F1 last 4h candle", "F2 4h trend (EMA20)", "F3 forming 4h candle", "F4 4h range third", "F5 4h swing levels", "F6 trend at level")
RACE = 7.0


def minutes():
    d = pd.read_parquet(ROOT / "strategy_analysis" / "data" / "histdata" / "NSXUSD.parquet")
    d["open_t"] = pd.to_datetime(d.t, unit="ms")
    return d.set_index("open_t")[["o", "h", "l", "c"]].sort_index()


def four_hour(m: pd.DataFrame, k: int):
    """4h bars with bins starting at k o'clock UTC (mod 4). Returns bars (index = bin start) and the bin start of each minute."""
    off = pd.Timedelta(hours=k)
    start = ((m.index - off).floor("4h") + off)
    b = m.groupby(start).agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"))
    return b, start


def bar_features(b: pd.DataFrame):
    """Per 4h bar i, the features known once bar i has CLOSED (used when the click is inside bar i + 1)."""
    o, h, l, c = (b[x].to_numpy() for x in "ohlc")
    n = len(b)
    ema = pd.Series(c).ewm(span=20, adjust=False).mean().to_numpy()
    rh = pd.Series(h).rolling(20).max().to_numpy()
    rl = pd.Series(l).rolling(20).min().to_numpy()
    fh = np.full(n, False)
    fl = np.full(n, False)
    for i in range(2, n - 2):
        fh[i] = h[i] > max(h[i - 2], h[i - 1], h[i + 1], h[i + 2])
        fl[i] = l[i] < min(l[i - 2], l[i - 1], l[i + 1], l[i + 2])
    return dict(o=o, h=h, l=l, c=c, ema=ema, rh=rh, rl=rl, fh=fh, fl=fl)


def calls(F, j, price, fo):
    """Feature calls for a moment inside 4h bar j + 1 (j = last closed bar); price = last closed minute close; fo = forming bar open."""
    out = {}
    out[FEATS[0]] = 1 if F["c"][j] > F["o"][j] else (-1 if F["c"][j] < F["o"][j] else 0)
    out[FEATS[1]] = 1 if F["c"][j] > F["ema"][j] else -1
    out[FEATS[2]] = 1 if price > fo else (-1 if price < fo else 0)
    lo, hi = F["rl"][j], F["rh"][j]
    if np.isfinite(lo) and hi > lo:
        q = (price - lo) / (hi - lo)
        out[FEATS[3]] = -1 if q >= 2 / 3 else (1 if q <= 1 / 3 else 0)
    else:
        out[FEATS[3]] = 0
    lo_i = max(0, j - 60)
    conf = np.arange(lo_i, j - 1)                                    # a fractal at i is confirmed once i + 2 has closed (i + 2 <= j)
    highs = F["h"][conf][F["fh"][conf]]
    lows = F["l"][conf][F["fl"][conf]]
    above = highs[highs > price]
    below = lows[lows < price]
    if len(above) and len(below):
        out[FEATS[4]] = -1 if (above.min() - price) < (price - below.max()) else 1
    else:
        out[FEATS[4]] = 0
    out[FEATS[5]] = out[FEATS[1]] if out[FEATS[1]] == out[FEATS[4]] else 0
    return out


def moment_calls(m, k, times):
    b, start = four_hour(m, k)
    F = bar_features(b)
    bstart = b.index.to_numpy()
    mopen = m.index.to_numpy()
    mclose = m.c.to_numpy()
    mo = m.o.to_numpy()
    res = []
    for T in times:
        T = np.datetime64(T, "ns")
        iclosed = np.searchsorted(mopen, T - np.timedelta64(60, "s"), "right") - 1          # last minute with open + 60 s <= T
        if iclosed < 0:
            res.append(None)
            continue
        jcur = np.searchsorted(bstart, T, "right") - 1                                    # the 4h bar containing T
        j = jcur - 1
        if j < 80:
            res.append(None)
            continue
        first_min = np.searchsorted(mopen, bstart[jcur], "left")
        fo = mo[first_min] if first_min <= iclosed else mclose[iclosed]
        res.append(calls(F, j, mclose[iclosed], fo))
    return res


def races_on_minutes(m, times):
    """+1 / -1 / nan: which of +7 / -7 the 1-minute highs / lows reach first in the 10 minutes after each time (entry = last close)."""
    mopen = m.index.to_numpy()
    H, L, C = m.h.to_numpy(), m.l.to_numpy(), m.c.to_numpy()
    out = []
    for T in times:
        T = np.datetime64(T, "ns")
        i = np.searchsorted(mopen, T - np.timedelta64(60, "s"), "right") - 1
        if i < 0 or i + 11 >= len(C):
            out.append(np.nan)
            continue
        p = C[i]
        r = np.nan
        for q in range(i + 1, i + 11):
            if (mopen[q] - T) > np.timedelta64(11, "m"):
                break
            u, d_ = H[q] >= p + RACE, L[q] <= p - RACE
            if u and d_:
                break
            if u:
                r = 1.0
                break
            if d_:
                r = -1.0
                break
        out.append(r)
    return np.array(out)


def main():
    import backtest.his_tape as TP
    m = minutes()
    x = TP.entries()
    clicks = x.utc.to_numpy()
    side = x.s.to_numpy()
    L = [f"backtest/his_4h.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; HistData NSXUSD minutes; his {len(x)} statement NASDAQ entries", "",
         "A. AT HIS CLICKS: calls equal to his side / calls made (no-call when the feature is flat or between levels)",
         f"   {'feature':<26}" + "".join(f"{'k=' + str(k):>16}" for k in range(4))]
    cells, ps = [], []
    CS = {k: moment_calls(m, k, clicks) for k in range(4)}
    for f in FEATS:
        row = f"   {f:<26}"
        for k in range(4):
            cs = CS[k]
            v = [(c[f], s) for c, s in zip(cs, side) if c is not None and c[f] != 0]
            n = len(v)
            a = sum(1 for c, s in v if c == s)
            p = stats.binomtest(a, n, 0.5).pvalue if n else 1.0
            cells.append((f, k, a, n))
            ps.append(p)
            row += f"{a:>5}/{n:<3}{(a / n * 100 if n else np.nan):>5.0f}%  "
        L.append(row)
    o = np.argsort(ps)
    adj = np.empty(len(ps))
    run = 0.0
    for r, i in enumerate(o):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        adj[i] = run
    best = int(np.argmin(ps))
    L.append(f"   smallest raw p {ps[best]:.3f} ({cells[best][0]}, k={cells[best][1]}), Holm {adj[best]:.2f}")
    # B: rules
    L += ["", "B. AS RULES: +-7 race win share of the feature's call at every 30th minute of 09:30-16:00 New York, by span (k = 1 and k = 2)"]
    ny = pd.date_range("2019-01-01", "2026-09-28", freq="30min", tz="America/New_York")
    ny = ny[(ny.dayofweek < 5) & (((ny.hour == 9) & (ny.minute >= 30)) | ((ny.hour >= 10) & (ny.hour < 16)))]
    times = ny.tz_convert("UTC").tz_localize(None).to_numpy()
    out = races_on_minutes(m, times)
    yrs = pd.DatetimeIndex(times).year
    rule = {}
    for k in (1, 2):
        cs = moment_calls(m, k, times)
        for f in FEATS:
            c = np.array([cc[f] if cc is not None else 0 for cc in cs], float)
            ok = (c != 0) & np.isfinite(out)
            parts = []
            for lab, sp in (("2019-22", yrs <= 2022), ("2023-26", yrs >= 2023)):
                mm = ok & sp
                w = float(np.mean(c[mm] == out[mm])) if mm.sum() else np.nan
                parts.append((lab, int(mm.sum()), w))
                rule[(f, k, lab)] = w
            L.append(f"   k={k} {f:<26}" + "   ".join(f"{lab}: {w * 100:5.1f}% of {n:>6}" for lab, n, w in parts))
    h1 = all(a / n < 0.70 for f, k, a, n in cells if n) and adj.min() >= 0.05
    h2 = all(0.47 <= v <= 0.53 for v in rule.values() if np.isfinite(v))
    f2 = [a / n for f, k, a, n in cells if f == FEATS[1] and k in (1, 2) and n]
    h3 = all(0.55 <= v <= 0.65 for v in f2)
    L += ["", "PREDICTIONS",
          f"  H1 no feature >= 70% with his side, none passes Holm -> {'RIGHT' if h1 else 'WRONG'}",
          f"  H2 every feature wins 47-53% as a rule on both spans -> {'RIGHT' if h2 else 'WRONG'}",
          f"  H3 F2 agrees 55-65% at k = 1 / 2 ({', '.join(f'{v * 100:.0f}%' for v in f2)}) -> {'RIGHT' if h3 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
