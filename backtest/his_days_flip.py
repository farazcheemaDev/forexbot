"""Queue items 6 and 7 (his_strategy s131, 2026-12-10).

PART A - WHICH DAYS HE TRADES. His NASDAQ sitting days (2026) vs every other weekday, each read at the SAME New York
clock time as his first click that day (control days use a random one of his first-click times): the overnight gap,
yesterday's range, the range of the day so far, the last 60 min's range and move, the 4h trend (close vs 20-bar mean of
4h bars), all relative to a 20-day average. Then, after the fact (not usable live): the rest of the day's range and
whether the day trended (|close - open| / range).

PART B - PROBE AND FLIP AS A RULE. At a moment every 2 minutes of 09:30-16:00 New York on every tick day (2026-01..11):
enter a random side at the quote; if the mid moves 2 / 3 points against within 10 s, close (pay the spread) and enter the
other way. Score the final position by the +-7 race on the quote (spread paid on every entry). Against: the same random
entry held without a flip. His own flips (s129: 89% won after a reversal) say a wrong start is information.

PREDICTIONS: D1 no day feature separates his days at Holm < 0.05; D2 (after the fact) his days have larger ranges -
he trades busy days; F1 the flip rule wins the race within 2 points of the no-flip rule and loses money on both.

RESULT (2026-12-10, logs/his_days_flip.txt): A - his 29 sitting days are ordinary on every feature read before his first
click (ranks 0.46-0.58, Holm >= 0.91) and after the fact (rest-of-day range 0.48, trendiness 0.57, p 0.27). D1 right, D2
wrong (not busier days). B - flipping after a 2-3 point move against within 10 s lifts the race from 43% to 52-53% (a real
10-second continuation) but the probe's loss and second spread make it worse money: -2.8..-3.0 vs -1.9 points a trade.
F1 half wrong (the race moved 9 points), right on money.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_decompose import trades, ticks, holm

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_days_flip.txt"


def ny_minutes():
    import backtest.mt5_1m as M
    d = pd.read_parquet(M.OUT / "USTECm.parquet")
    idx = pd.to_datetime(d.t, unit="ms", utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    return pd.DataFrame({"o": d.o.values, "h": d.h.values, "l": d.l.values, "c": d.c.values}, index=idx).sort_index()


def day_feats(m, day, tsec):
    """Features at clock time 09:30 + tsec on day (NY), using only bars before it."""
    T = day + pd.Timedelta(hours=9, minutes=30) + pd.Timedelta(seconds=float(tsec))
    hist = m[m.index < T]
    if len(hist) < 5000:
        return None
    dd = hist.groupby(hist.index.normalize())
    rng = (dd.h.max() - dd.l.min())
    if day not in rng.index or len(rng) < 22:
        return None
    prev = rng[rng.index < day]
    avg = prev.iloc[-20:].mean()
    cash = hist[(hist.index >= day + pd.Timedelta(hours=9, minutes=30))]
    prior_close = hist[hist.index < day + pd.Timedelta(hours=-8)].c.iloc[-1] if (hist.index < day - pd.Timedelta(hours=8)).any() else np.nan
    today = hist[hist.index >= day - pd.Timedelta(hours=6)]          # from 18:00 the evening before
    last60 = hist.iloc[-60:]
    b4 = hist.c.resample("4h", origin="epoch").last().dropna()
    f = dict(gap=abs((cash.o.iloc[0] if len(cash) else today.o.iloc[0]) - prior_close) / avg,
             yday_range=prev.iloc[-1] / avg,
             range_so_far=(today.h.max() - today.l.min()) / avg,
             last60_range=(last60.h.max() - last60.l.min()) / avg,
             last60_move=abs(last60.c.iloc[-1] - last60.o.iloc[0]) / avg,
             trend4h=abs(b4.iloc[-1] - b4.iloc[-20:].mean()) / avg)
    rest = m[(m.index >= T) & (m.index < day + pd.Timedelta(hours=16))]
    full = m[(m.index >= day + pd.Timedelta(hours=9, minutes=30)) & (m.index < day + pd.Timedelta(hours=16))]
    if len(rest) > 10 and len(full) > 100:
        f["AFTER rest_of_day_range"] = (rest.h.max() - rest.l.min()) / avg
        f["AFTER cash_day_trendiness"] = abs(full.c.iloc[-1] - full.o.iloc[0]) / (full.h.max() - full.l.min())
    return f


def part_a(pr):
    X = trades()
    m = ny_minutes()
    first = X.groupby("d").t.min()
    his_days = set(pd.Timestamp(d).normalize() for d in first.index)
    alld = sorted(set(m.index.normalize()))
    alld = [d for d in alld if d.dayofweek < 5 and pd.Timestamp("2026-02-01") <= d <= pd.Timestamp("2026-11-20")]
    rng = np.random.default_rng(131)
    H, C = [], []
    for d in alld:
        if d in his_days:
            f = day_feats(m, d, first[first.index.map(lambda z: pd.Timestamp(z).normalize()) == d].iloc[0])
            if f:
                H.append(f)
        else:
            f = day_feats(m, d, rng.choice(first.values))
            if f:
                C.append(f)
    H, C = pd.DataFrame(H), pd.DataFrame(C)
    pr(f"A. WHICH DAYS: his sitting days {len(H)}, other weekdays {len(C)} (2026-02..11; each read at his first-click clock time)")
    pr("   feature (relative to the 20-day average daily range)   his days median   other days median   rank   p")
    ps, ls = [], []
    for k in H.columns:
        a, b = H[k].dropna(), C[k].dropna()
        rk = np.mean([(b < v).mean() for v in a])
        p = stats.mannwhitneyu(a, b).pvalue
        ls.append((k, f"   {k:<44} {a.median():8.2f}        {b.median():8.2f}       {rk:.2f}  {p:.3f}"))
        if not k.startswith("AFTER"):
            ps.append(p)
    adj = iter(holm(ps))
    for k, ln in ls:
        pr(ln + ("" if k.startswith("AFTER") else f"  Holm {next(adj):.2f}"))


def part_b(pr):
    C = ticks()
    rng = np.random.default_rng(1312)
    res = {(k, mode): [] for k in (2, 3) for mode in ("hold", "flip")}
    flips = {2: 0, 3: 0}
    nent = 0
    for d, v in C.items():
        if not (pd.Timestamp("2026-01-01") <= pd.Timestamp(d) <= pd.Timestamp("2026-11-20")):
            continue
        ts, mid, spr = v[:3]
        for t in np.arange(60, 23400 - 700, 120):
            i = np.searchsorted(ts, t, "right") - 1
            if i < 0:
                continue
            s = rng.choice([-1, 1])
            j10 = np.searchsorted(ts, t + 10, "right")
            j6 = np.searchsorted(ts, t + 610, "right")
            if j6 - i < 20:
                continue
            nent += 1
            for k in (2, 3):
                for mode in ("hold", "flip"):
                    side, t_in, k_in, cost = s, t, i, spr[i]
                    if mode == "flip":
                        w = s * (mid[i + 1:j10] - mid[i])
                        hit = np.flatnonzero(w <= -k)
                        if len(hit):
                            k_in = i + 1 + hit[0]
                            side, t_in = -s, ts[k_in]
                            cost = spr[i] + spr[k_in] + k        # the first position closed k points down plus its spread
                            flips[k] += 1
                    je = np.searchsorted(ts, t_in + 600, "right")
                    p = side * (mid[k_in + 1:je] - mid[k_in]) - spr[k_in] / 2
                    up, dn = np.flatnonzero(p >= 7), np.flatnonzero(p <= -7)
                    if len(up) and (not len(dn) or up[0] < dn[0]):
                        out = 7.0
                    elif len(dn):
                        out = -7.0
                    else:
                        continue
                    extra = (cost - spr[k_in]) if mode == "flip" and side != s else 0.0
                    res[(k, mode)].append((out > 0, out - spr[k_in] / 2 - extra))
    pr(f"\nB. PROBE AND FLIP as a rule: {nent} random entries (every 2 min, 09:30-16:00 NY, {len(C)} tick days); race +-7 on the quote")
    for k in (2, 3):
        for mode in ("hold", "flip"):
            r = np.array(res[(k, mode)], float)
            pr(f"   flip after -{k} in 10 s | {mode:<4}: race won {r[:, 0].mean() * 100:5.1f}% of {len(r)}, points a trade after spreads {r[:, 1].mean():+.2f}"
               + (f"  (flipped {flips[k] / 2 / max(nent,1) * 100 * 2:.0f}% of entries)" if mode == "flip" else ""))


def main():
    out = []
    pr = lambda *a: (print(*a), out.append(" ".join(str(x) for x in a)))
    part_a(pr)
    part_b(pr)
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
