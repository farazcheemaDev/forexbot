"""s176 - NEWS AROUND HIS CLICKS, and the month's big releases as a bias (2026-12-12)

THE USER (2026-12-12): "around every click or some time before his clicks, was there any news, or some news that came at the start of the
month that affects NASDAQ?" s24 / s28 / s49 / s50 tested news FOOTPRINTS (releases, Fed speakers, Trump, headline wires) at the same
clock time on other days: nothing. New here: the list click by click, and the month's big releases as a DIRECTION (does he trade the way
NASDAQ reacted to the last big release?).
CALENDAR  ForexFactory (strategy_analysis/data/ff_calendar.csv, to 2026-09-30; FF now answers 403 to scripts, not bypassed), USD events.
  BIG = Non-Farm Employment Change, CPI m/m / Core CPI m/m, Federal Funds Rate / FOMC Statement, Core PCE Price Index m/m, ISM
  Manufacturing PMI, ISM Services PMI, Advance GDP q/q.
CLICKS  trades() up to 2026-09-30 (corrected clocks).
  1 the list: each click, the last High-impact USD event before it and the next after (minutes).
  2 proximity: share of clicks within 60 min after / before a High USD event vs the same New York clock time on every other weekday of the
    calendar period (not his click days).
  3 day of the month: his click days by business day of the month vs all business days.
  4 the month's news as a direction: REACTION = sign of USTECm (Exness 1-min bars) from the last close before the release to 60 min
    after. His side vs the reaction of the latest BIG release before his click; and the same as a RULE on the Exness tick days (every 37-s
    moment 10:00-19:18 New York, side = that reaction, +-7 race), first / second half of the days.
REGISTERED (2026-12-12, before the run)
  N1 his clicks fall within 60 min after a High USD release at 0.67-1.5x the rate of the same clock time on other days        (70%)
  N2 his side agrees with the latest BIG release's 60-min reaction 40-60% of the time                                         (75%)
  N3 following that reaction as a rule wins 47-53% on both halves                                                             (85%)
RESULT (2026-12-12, logs/his_news_month.txt) - N1, N2, N3 right. 46 clicks inside the calendar (to 2026-09-30).
  1-2: news does not sit right before or after his clicks: 3 of 46 within 60 min after a High USD release (x1.36 vs the same clock time
  on other weekdays, p 0.49), 0 within 60 min before. On release days he clicks 1.5-4.5 h after the morning number (ADP 40 min, Flash
  PMI 17 min are the closest).
  3 (NOT registered; the user's own idea, printed before I looked): his trading DAYS bunch in the first five business days of the month -
  on all his clicks 14 of 36 distinct days (39%) vs 23% of business days (binomial p 0.029, one look among several); 13 of his 28 days
  before 2026-08-10 but 1 of 8 after (his drift, s108). It is not 'release days' as such: 50% of his days had a High USD release vs 45%
  of all business days (p 0.72).
  4: his side vs the latest big release's 60-min NASDAQ reaction 25/45 = 56% (p 0.55; 9 of 14 within a day of it); following that
  reaction as a rule: 51.0% / 49.2% of the races on the two halves.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import backtest.mt5_1m as M1
from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid
from backtest.his_candle_patterns import race

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_news_month.txt"
END = pd.Timestamp("2026-09-30 23:59")
BIG = ("Non-Farm Employment Change", "CPI m/m", "Core CPI m/m", "Federal Funds Rate", "FOMC Statement", "Core PCE Price Index m/m",
       "ISM Manufacturing PMI", "ISM Services PMI", "Advance GDP q/q")


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    cal = pd.read_csv(ROOT / "strategy_analysis/data/ff_calendar.csv", parse_dates=["utc"], keep_default_na=False)
    usd = cal[cal.currency == "USD"]
    hi = usd[usd.impact.str.lower() == "high"].sort_values("utc").reset_index(drop=True)
    big = usd[usd.name.isin(BIG)].sort_values("utc").drop_duplicates("utc").reset_index(drop=True)
    X = trades().sort_values("utc", kind="stable").reset_index(drop=True)
    X = X[(X.utc <= END) & (X.utc >= hi.utc.min())].reset_index(drop=True)
    bars = M1.load("USTECm")[["t", "o", "c"]]
    bt = bars.t.to_numpy() // 1000
    bc, bo = bars.c.to_numpy(), bars.o.to_numpy()

    def px_before(ts):
        i = np.searchsorted(bt, ts, "left") - 1
        return bc[i] if i >= 0 else np.nan

    def px_at(ts):
        i = np.searchsorted(bt, ts, "right") - 1
        return bc[i] if i >= 0 else np.nan

    big["react"] = [np.sign(px_at(int(u.timestamp()) + 3600) - px_before(int(u.timestamp()))) for u in big.utc]
    big["move"] = [px_at(int(u.timestamp()) + 3600) - px_before(int(u.timestamp())) for u in big.utc]
    hut = hi.utc.to_numpy()
    pr(f"backtest/his_news_month.py - {len(X)} of his clicks inside the calendar ({hi.utc.min().date()} .. 2026-09-30); High USD events "
       f"{len(hi)}, BIG releases {len(big)}")
    pr("\n1  CLICK BY CLICK (New York time; last High-impact USD event before, next after)")
    rows = []
    for r in X.itertuples():
        u = np.datetime64(r.utc)
        i = np.searchsorted(hut, u, "right") - 1
        prev = hi.iloc[i] if i >= 0 else None
        nxt = hi.iloc[i + 1] if i + 1 < len(hi) else None
        mb = (r.utc - prev.utc).total_seconds() / 60 if prev is not None else np.nan
        ma = (nxt.utc - r.utc).total_seconds() / 60 if nxt is not None else np.nan
        j = np.searchsorted(big.utc.to_numpy(), u, "right") - 1
        b = big.iloc[j] if j >= 0 else None
        ny = r.utc.tz_localize("UTC").tz_convert("America/New_York")
        rows.append(dict(ny=ny, s=r.s, mb=mb, ma=ma, prev=prev["name"] if prev is not None else "", nxt=nxt["name"] if nxt is not None else "",
                         big=b["name"] if b is not None else "", big_age_d=(r.utc - b.utc).total_seconds() / 86400 if b is not None else np.nan,
                         react=b.react if b is not None else np.nan, bmove=b.move if b is not None else np.nan))
        same_day = prev is not None and prev.utc.date() == r.utc.date()
        pr(f"  {ny:%Y-%m-%d %a %H:%M:%S}  {'BUY ' if r.s > 0 else 'SELL'}  last: {prev['name'][:28] if prev is not None else '-':<28} "
           f"{mb:8.0f} min before{' (same day)' if same_day else ''}  | next: {nxt['name'][:24] if nxt is not None else '-':<24} {ma:7.0f} min after")
    R = pd.DataFrame(rows)
    # 2 proximity vs same clock time other weekdays
    days = pd.bdate_range(hi.utc.min().normalize(), END.normalize())
    his_days = set(X.utc.dt.date)
    ctl_a = ctl_b = n_c = 0
    for r in X.itertuples():
        ny = r.utc.tz_localize("UTC").tz_convert("America/New_York")
        for d in days:
            if d.date() in his_days:
                continue
            t = pd.Timestamp(f"{d.date()} {ny:%H:%M:%S}", tz="America/New_York").tz_convert("UTC").tz_localize(None)
            u = np.datetime64(t)
            i = np.searchsorted(hut, u, "right") - 1
            n_c += 1
            ctl_a += i >= 0 and (t - pd.Timestamp(hut[i])).total_seconds() <= 3600
            ctl_b += i + 1 < len(hut) and (pd.Timestamp(hut[i + 1]) - t).total_seconds() <= 3600
    ha, hb = (R.mb <= 60).sum(), (R.ma <= 60).sum()
    qa, qb = ctl_a / n_c, ctl_b / n_c
    pr(f"\n2  PROXIMITY (vs the same New York clock time on {len(days) - len(his_days)} other weekdays)")
    pr(f"  within 60 min AFTER a High USD event: his {ha}/{len(R)} ({ha / len(R) * 100:.0f}%) vs {qa * 100:.1f}%  ratio "
       f"{ha / len(R) / qa:.2f}  p {stats.binomtest(int(ha), len(R), qa).pvalue:.3f}")
    pr(f"  within 60 min BEFORE a High USD event: his {hb}/{len(R)} ({hb / len(R) * 100:.0f}%) vs {qb * 100:.1f}%  ratio "
       f"{hb / len(R) / qb:.2f}  p {stats.binomtest(int(hb), len(R), qb).pvalue:.3f}")
    # 3 day of month
    bd = pd.Series(days)
    bdom = bd.groupby(bd.dt.to_period("M")).cumcount() + 1
    dom_map = dict(zip(bd.dt.date, bdom))
    hd = pd.Series(sorted(his_days)).map(dom_map).dropna()
    pr("\n3  BUSINESS DAY OF THE MONTH (his distinct click days vs all business days)")
    for lo, hi_ in ((1, 5), (6, 10), (11, 15), (16, 23)):
        a = ((hd >= lo) & (hd <= hi_)).mean()
        b_ = ((bdom >= lo) & (bdom <= hi_)).mean()
        pr(f"  business days {lo:2d}-{hi_:2d}: his days {a * 100:5.1f}%  all days {b_ * 100:5.1f}%")
    # 4 month's news as a direction
    ok = R.react.notna() & (R.react != 0)
    ag = (R.s[ok] == R.react[ok]).mean()
    pr("\n4  THE LATEST BIG RELEASE'S 60-MIN NASDAQ REACTION vs his side")
    pr(f"  his side agrees with it {int((R.s[ok] == R.react[ok]).sum())}/{int(ok.sum())} = {ag * 100:.0f}%  binomial p "
       f"{stats.binomtest(int((R.s[ok] == R.react[ok]).sum()), int(ok.sum()), 0.5).pvalue:.3f}")
    for nm in BIG:
        m = ok & (R.big == nm)
        if m.sum():
            pr(f"    latest = {nm:<26} {int(m.sum()):2d} clicks, agree {int((R.s[m] == R.react[m]).sum())}")
    fresh = ok & (R.big_age_d <= 1)
    if fresh.sum():
        pr(f"  clicks within a day of the big release: {int(fresh.sum())}, agree {int((R.s[fresh] == R.react[fresh]).sum())}")
    TK = ticks()
    import backtest.his_rule_search as RR
    Mm, _ = pd.read_pickle(RR.CACHE)
    key = {str(d)[:10]: d for d in TK}
    dd = sorted(d for d in Mm.day.unique() if d in key and d <= "2026-09-30")
    half = set(dd[: len(dd) // 2])
    bu = big.utc.to_numpy()
    W1, W2 = [], []
    for day, G in Mm.groupby("day"):
        if day not in dd:
            continue
        g = grid(TK[key[day]][0], TK[key[day]][1])
        o = pd.Timestamp(day + " 09:30", tz="America/New_York").tz_convert("UTC").tz_localize(None)
        for t in G.t.to_numpy():
            u = np.datetime64(o + pd.Timedelta(seconds=int(t)))
            j = np.searchsorted(bu, u, "right") - 1
            if j < 0 or (pd.Timestamp(u) - pd.Timestamp(bu[j])).total_seconds() < 3600:
                continue
            s = big.react.iloc[j]
            if s == 0 or s != s:
                continue
            r_ = race(g, int(t), int(s))
            if r_ == r_:
                (W1 if day in half else W2).append(r_)
    pr(f"  AS A RULE (follow the latest big release's reaction, from 60 min after it), Exness days to 2026-09-30: first half "
       f"{np.mean(W1) * 100:.1f}% of {len(W1)}, second half {np.mean(W2) * 100:.1f}% of {len(W2)}")
    pr("\n  PREDICTIONS")
    pr(f"   N1 within 60 min after a High USD release at 0.67-1.5x -> {'RIGHT' if 0.67 <= ha / len(R) / qa <= 1.5 else 'WRONG'}")
    pr(f"   N2 side agrees with the big release's reaction 40-60% -> {'RIGHT' if 0.4 <= ag <= 0.6 else 'WRONG'}")
    pr(f"   N3 as a rule 47-53% on both halves -> {'RIGHT' if 0.47 <= np.mean(W1) <= 0.53 and 0.47 <= np.mean(W2) <= 0.53 else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
