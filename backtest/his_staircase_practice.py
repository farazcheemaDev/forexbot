"""PRACTISE ONE OF HIS SETUPS - the staircase pullback in a 15-30-minute trend - with a hard -15 stop and a cap (2026-11-27)

THE USER (2026-11-27): "Use his picture book (s104) as a study guide - pick just one of his setups (e.g. staircase pullback in a 15-30m
trend), practice on 1-minute replay with a hard -15 pt stop, cap yourself and deduce a strategy from it."
The picture book's biggest family (~20 of his 42 statement NASDAQ trades): the 15-30-minute move climbs in steps, a candle or two pull
back, he joins the move again ~14 s after a 1-minute close. Earlier tests of the same family: s65 (his_style_bot, +7 / -30, all cells lose),
s81 (his_setup_sweep, the +-7 race 49-50% at every strength), s104 (staircase follow at a 60-bar edge 47-50%). New here: the user's bracket
(+7 his target, a HARD -15 stop, 10-minute cap), a self-imposed daily cap the way he trades (leave green), a PRACTICE / LIVE split the way a
person would train on replay - choose on 2010-2017, freeze, then trade 2018-2026 and the Exness tick days unseen - and the costs of both venues.

THE SETUP at the close of minute m (09:45-15:45 New York), side d (+1 long / -1 short), using bars <= m only:
  r        = median 1-minute range (high - low) of the 60 bars before (the day's own volatility unit)
  TREND    d * (close[m-1] - close[m-1-W]) >= K * r                          (a real 15 / 30-minute move; W, K practised)
  STAIRS   >= 55% of those W bars close in d, and no single bar moves more than 35% of the trend (steps, not one climax bar)
  PULLBACK the W-bar extreme in d was made in the last 8 bars; bar m-1 closed against d; the pull from that extreme is 15-50% of the
           W-bar range and price stays on d's side of the range's midpoint
  RESUME   bar m closes in d, beyond bar m-1's close                          -> enter d at about close[m] + 14 s
TRADE    fill pays the cost's half; out at +7 points on the exit side, a HARD -15 (stop first if one bar touches both), else at the close of
         the 10th bar. One position at a time.
CAP ("cap yourself", his own habits s30 / s58): at most 3 trades a day, stop for the day after the first loss, stop once the day is +14.
COSTS    Exness USTECm 2.16 points round trip (his spread; on the tick days the REAL quote is used); NQ futures 0.75 points (a tick of
         slippage + commission), reported beside it.
VENUES   NQ 1-minute bars 2010-06 .. 2026-10 (Databento, front contract by minute volume); Exness USTECm ticks: 181 seen days (2026-01..09,
         ustec_tick_days.pkl) and 49 fresh days (2026-09-15 .. 11-20, fresh/ustec_tick_days_fresh.pkl), entry at close + 14 s on the quote.
PRACTICE W in {15, 30} x K in {6, 10} = 4 versions, picked on NQ 2010-2017 by the capped net a trade at 2.16; frozen for everything after.
CONTROLS the SAME moments with the side flipped; and EVERY window minute with a random side (any trade, same exits, same cap).
THE MATHS before any number: target and stop are measured on the EXIT price against the FILL, so every win is +7 and every loss -15
         net: break-even is 15 / 22 = 68.2% won. The cost lowers the win rate instead: with no edge the price must travel 7 + c before
         -15 + c, so a driftless market wins (15 - c) / 22 = 58.4% at 2.16 and 64.8% at 0.75. A cap that stops after a loss cannot
         change the average trade (optional stopping).

REGISTERED BEFORE THE FIRST RUN (2026-11-27)
  S1  The setup's win rate is within 4 points of the random-side control on every venue (~58% at Exness, ~65% at futures cost),
      under the 68.2% break-even everywhere. (75%)
  S2  On the LIVE periods the setup minus the flipped side is within +-0.5 points a trade at 2.16. (70%)
  S3  The frozen version nets below 0 a trade at 2.16 on NQ 2018-26, the seen tick days and the fresh tick days. (85%)
  S4  The cap moves the average trade by under 0.4 points and changes no sign; it shrinks the number of trades by half or more. (70%)
  S5  At the futures cost (0.75) the frozen version on NQ 2018-26 is within +-0.6 points of zero a trade with |day-clustered t| < 2. (70%)
  S6  (post hoc, not evidence) the frozen setup's conditions hold at under a quarter of his 42 tick-day clicks.

RESULT (2026-11-27, logs/his_staircase_practice.txt) - PRACTISED, FROZEN, TRADED UNSEEN: THE STAIRCASE PULLBACK HAS NO SIDE. S6 right;
  S1-S5 WRONG as worded, mostly my own arithmetic: the 10-minute cap leaves many trades unresolved (won = net > 0, not +7 first), the
  fixed 7 / 15 points are a much bigger move in 2010-17 (NQ 2,000-6,000) than now, and the setup is so rare (~35 a year) that the
  daily cap almost never binds (trades 299 capped vs 358 uncapped).
  Practice 2010-17: all 4 versions lose at both costs (-1.33..-2.21 at 2.16; -0.15..-0.82 at 0.75); frozen W 30, K 10.
  Live NQ 2018-26 (2,166 days): 299 trades, -2.25 pts a trade at 2.16 (day-t -3.95), -0.95 at 0.75 (t -1.74); GROSS about -0.1 to -0.2,
  i.e. no direction; the flipped side -3.47 / -1.77 and random -2.71 / -1.21 - the setup is a hair better than random because its
  bracket is less often hit against it, not because it is right; 4 of 9 years positive at the futures cost (+0.5..+1.0), 5 negative.
  Exness ticks: seen 16 trades +0.24 (day-t +0.08), fresh 7 trades -10.62 (1 of 7 won); far too few to read. It never fires at the
  minute before his clicks (0 of 46): his pullback trades are not this mechanical setup.

    python -m backtest.his_staircase_practice
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.his_brooks import ohlc  # noqa: E402
from backtest.his_level_memory import TICKS  # noqa: E402

NQ_DIR = ROOT / "strategy_analysis" / "data" / "nq_1m"
FRESH = ROOT / "strategy_analysis" / "data" / "fresh" / "ustec_tick_days_fresh.pkl"
LOG = ROOT / "logs" / "his_staircase_practice.txt"
TGT, STP, HOLD = 7.0, 15.0, 10
C_EX, C_FUT = 2.16, 0.75
M0, M1 = 15, 375                       # minutes since 09:30 New York (09:45 .. 15:45)
VERSIONS = [(15, 6.0), (15, 10.0), (30, 6.0), (30, 10.0)]
STAIR_SHARE, MAX_BAR, EXT_RECENT, PB_LO, PB_HI = 0.55, 0.35, 8, 0.15, 0.50
CAP_N, CAP_UP = 3, 14.0
RNG = np.random.default_rng(27)


# ---------------------------------------------------------------- the setup
def setup(o, h, l, c, m: int, W: int, K: float) -> int:
    """+1 / -1 if the staircase pullback fires at the close of minute m (bars <= m), else 0."""
    if m - 1 - W < 60 or m >= len(c):
        return 0
    seg_h, seg_l = h[m - 60 - W:m - W], l[m - 60 - W:m - W]
    rng = seg_h - seg_l
    if np.isnan(rng).mean() > 0.2:
        return 0
    r = np.nanmedian(rng)
    if not np.isfinite(r) or r <= 0:
        return 0
    a, b = m - W, m          # trend window = bars a .. m-1 (W bars), closes c[a-1] .. c[m-1]
    cw = c[a - 1:b]
    if np.isnan(cw).any() or np.isnan(c[m]) or np.isnan(o[m]):
        return 0
    move = cw[-1] - cw[0]
    for d in (1, -1):
        if d * move < K * r:
            continue
        steps = np.diff(cw) * d
        if (steps > 0).mean() < STAIR_SHARE or steps.max() > MAX_BAR * d * move:
            continue
        hw, lw = h[a:b], l[a:b]
        hi, lo = np.nanmax(hw), np.nanmin(lw)
        span = hi - lo
        if span <= 0:
            continue
        ext_at = int(np.nanargmax(hw)) if d > 0 else int(np.nanargmin(lw))
        if ext_at < W - EXT_RECENT:
            continue
        if d * (c[m - 1] - c[m - 2]) >= 0:                       # bar m-1 closed against d
            continue
        pull = (hi - c[m - 1]) / span if d > 0 else (c[m - 1] - lo) / span
        mid = (hi + lo) / 2
        if not (PB_LO <= pull <= PB_HI) or d * (c[m - 1] - mid) <= 0:
            continue
        if d * (c[m] - o[m]) > 0 and d * (c[m] - c[m - 1]) > 0:   # resume
            return d
    return 0


# ---------------------------------------------------------------- trades on NQ bars
def nq_trade(o, h, l, c, m: int, d: int, cost: float):
    """Enter at the open of bar m+1; returns (net points, exit bar) or None."""
    j = m + 1
    if j + HOLD > len(c) or np.isnan(o[j]):
        return None
    f = o[j] + d * cost / 2
    for k in range(j, j + HOLD):
        if np.isnan(h[k]):
            continue
        best = (h[k] if d > 0 else l[k]) - d * cost / 2
        worst = (l[k] if d > 0 else h[k]) - d * cost / 2
        if d * (worst - f) <= -STP:
            return -STP, k
        if d * (best - f) >= TGT:
            return TGT, k
    last = c[j + HOLD - 1]
    if np.isnan(last):
        return None
    return d * (last - d * cost / 2 - f), j + HOLD - 1


# ---------------------------------------------------------------- trades on Exness ticks
def tick_trade(ts, mid, sp, t: float, d: int):
    """Enter at the quote at second t (since 09:30); exits on the quote; returns (net points, exit second) or None."""
    i = np.searchsorted(ts, t, "right") - 1
    if i < 0:
        return None
    f = mid[i] + d * sp[i] / 2
    j1 = np.searchsorted(ts, t + HOLD * 60, "right")
    if j1 <= i + 1:
        return None
    ex = mid[i + 1:j1] - d * sp[i + 1:j1] / 2
    p = d * (ex - f)
    up, dn = np.flatnonzero(p >= TGT), np.flatnonzero(p <= -STP)
    u = up[0] if len(up) else 10**12
    v = dn[0] if len(dn) else 10**12
    if u == v == 10**12:
        return float(p[-1]), float(ts[j1 - 1])
    if v <= u:
        return float(p[v]), float(ts[i + 1 + v])
    return float(p[u]), float(ts[i + 1 + u])


# ---------------------------------------------------------------- one day, with or without the cap
def run_day(signals, trade, capped: bool):
    """signals: list of (m, d) in time order; trade(m, d) -> (net, exit minute) or None. One position at a time."""
    out, free_at, n, day = [], -1, 0, 0.0
    for m, d in signals:
        if m <= free_at:
            continue
        if capped and (n >= CAP_N or day >= CAP_UP or (out and out[-1] < 0)):
            break
        r = trade(m, d)
        if r is None:
            continue
        net, ex = r
        out.append(net)
        n += 1
        day += net
        free_at = ex
    return out


def summary(rows: list, label: str) -> str:
    """rows: list of (day, [nets])."""
    nets = [x for _, v in rows for x in v]
    if not nets:
        return f"  {label:<38} n     0"
    a = np.array(nets)
    by = np.array([sum(v) / len(v) for _, v in rows if v])
    days_w = [len(v) for _, v in rows if v]
    # day-clustered t of the per-trade mean
    tot = np.array([sum(v) for _, v in rows if v])
    nn = np.array(days_w, float)
    mu = tot.sum() / nn.sum()
    resid = tot - mu * nn
    se = np.sqrt((resid ** 2).sum()) / nn.sum() if len(nn) > 1 else np.nan
    t = mu / se if se and se > 0 else np.nan
    return (f"  {label:<38} n {len(a):>6}  won {np.mean(a > 0) * 100:5.1f}%  net {mu:+6.2f} pts a trade (day-t {t:+5.2f})  "
            f"per day {tot.mean():+6.2f}  days {len(tot)}")


def stats(rows):
    nets = [x for _, v in rows for x in v]
    tot = np.array([sum(v) for _, v in rows if v])
    nn = np.array([len(v) for _, v in rows if v], float)
    if not len(nn):
        return np.nan, np.nan, 0, np.nan
    mu = tot.sum() / nn.sum()
    resid = tot - mu * nn
    se = np.sqrt((resid ** 2).sum()) / nn.sum() if len(nn) > 1 else np.nan
    return mu, (np.mean(np.array(nets) > 0) if nets else np.nan), len(nets), mu / se if se else np.nan


# ---------------------------------------------------------------- data
def nq_days():
    """{day: (o, h, l, c)} minute arrays since 09:30 New York, 390 minutes, front contract by minute volume."""
    out = {}
    for f in sorted(NQ_DIR.glob("NQ_*.parquet")):
        d = pd.read_parquet(f, columns=["ts_event", "open", "high", "low", "close", "volume"])
        d = d.sort_values(["ts_event", "volume"], kind="stable").drop_duplicates("ts_event", keep="last")
        loc = d.ts_event.dt.tz_convert("America/New_York")
        mins = loc.dt.hour * 60 + loc.dt.minute - (9 * 60 + 30)
        keep = (mins >= 0) & (mins < 390) & (loc.dt.dayofweek < 5)
        d, mins, day = d[keep], mins[keep].to_numpy(), loc[keep].dt.strftime("%Y-%m-%d").to_numpy()
        arr = d[["open", "high", "low", "close"]].to_numpy(float)
        order = np.argsort(day, kind="stable")
        day, mins, arr = day[order], mins[order], arr[order]
        cuts = np.flatnonzero(np.r_[True, day[1:] != day[:-1], True])
        for a, b in zip(cuts[:-1], cuts[1:]):
            if b - a < 300:                                     # half days / holes
                continue
            O = np.full((4, 390), np.nan)
            O[:, mins[a:b]] = arr[a:b].T
            out[day[a]] = tuple(O)
    return out


def tick_days(path):
    cache = pickle.loads(Path(path).read_bytes())
    out = {}
    for day, dd in cache.items():
        if dd is None:
            continue
        ts, mid, sp = dd[0], dd[1], dd[2]
        o, h, l, c = ohlc(ts, mid)
        out[pd.Timestamp(day).strftime("%Y-%m-%d")] = (ts, mid, sp, o, h, l, c)
    return out


# ---------------------------------------------------------------- runners
def nq_run(days, keys, W, K, cost, capped, mode="setup"):
    rows = []
    for day in keys:
        o, h, l, c = days[day]
        sig = []
        for m in range(M0, min(M1, len(c) - HOLD - 1)):
            if mode == "random":
                if not np.isnan(c[m]):
                    sig.append((m, int(RNG.choice([-1, 1]))))
                continue
            s = setup(o, h, l, c, m, W, K)
            if s:
                sig.append((m, s if mode == "setup" else -s))
        trade = lambda m, d: nq_trade(o, h, l, c, m, d, cost)  # noqa: E731
        rows.append((day, run_day(sig, trade, capped)))
    return rows


def tick_run(days, W, K, capped, mode="setup"):
    rows = []
    for day, (ts, mid, sp, o, h, l, c) in sorted(days.items()):
        sig = []
        for m in range(M0, min(M1, len(c) - 1)):
            if mode == "random":
                if not np.isnan(c[m]):
                    sig.append((m, int(RNG.choice([-1, 1]))))
                continue
            s = setup(o, h, l, c, m, W, K)
            if s:
                sig.append((m, s if mode == "setup" else -s))

        def trade(m, d):
            r = tick_trade(ts, mid, sp, (m + 1) * 60 + 14.0, d)
            if r is None:
                return None
            return r[0], int(r[1] // 60)
        rows.append((day, run_day(sig, trade, capped)))
    return rows


def main():
    L = [f"backtest/his_staircase_practice.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; +{TGT:.0f} / -{STP:.0f} hard stop, "
         f"{HOLD}-min cap; cap = {CAP_N} trades a day, stop after a loss, stop at +{CAP_UP:.0f}", ""]
    nq = nq_days()
    keys = sorted(nq)
    prac = [k for k in keys if k < "2018-01-01"]
    live = [k for k in keys if k >= "2018-01-01"]
    L.append(f"NQ days: practice {len(prac)} ({prac[0]} .. {prac[-1]}), live {len(live)} ({live[0]} .. {live[-1]})")
    L += ["", "1. PRACTICE (NQ 2010-2017), the four versions, capped, at the Exness cost 2.16 and the futures cost 0.75:"]
    best, best_mu = None, -1e9
    for W, K in VERSIONS:
        for cost in (C_EX, C_FUT):
            rows = nq_run(nq, prac, W, K, cost, True)
            L.append(summary(rows, f"W {W} K {K:>4.0f} cost {cost}"))
            if cost == C_EX:
                mu = stats(rows)[0]
                if np.isfinite(mu) and mu > best_mu:
                    best, best_mu = (W, K), mu
    W, K = best
    L += ["", f"   FROZEN: W {W}, K {K:.0f} (best capped net a trade at 2.16 in practice: {best_mu:+.2f})", ""]

    L.append("2. LIVE, NQ 2018-2026 (frozen version):")
    res = {}
    for cost in (C_EX, C_FUT):
        for capped in (True, False):
            for mode in ("setup", "flip", "random"):
                rows = nq_run(nq, live, W, K, cost, capped, mode)
                res[("nq", cost, capped, mode)] = stats(rows)
                L.append(summary(rows, f"cost {cost} {'capped' if capped else 'uncapped'} {mode}"))
        L.append("")
    by_year = []
    for y in range(2018, 2027):
        ks = [k for k in live if k.startswith(str(y))]
        if ks:
            mu, wr, n, t = stats(nq_run(nq, ks, W, K, C_FUT, True))
            by_year.append(f"    {y}: n {n:>4}  won {wr * 100 if n else 0:5.1f}%  net {mu:+5.2f} at 0.75")
    L += ["   by year, capped, futures cost:"] + by_year + [""]

    for name, path in (("SEEN TICK DAYS (2026-01..09)", TICKS), ("FRESH TICK DAYS (2026-09-15..11-20)", FRESH)):
        td = tick_days(path)
        L.append(f"3. {name}, {len(td)} days, Exness USTECm quote (real spread), entry at close + 14 s:")
        tag = "seen" if "SEEN" in name else "fresh"
        for capped in (True, False):
            for mode in ("setup", "flip", "random"):
                rows = tick_run(td, W, K, capped, mode)
                res[(tag, capped, mode)] = stats(rows)
                L.append(summary(rows, f"{'capped' if capped else 'uncapped'} {mode}"))
        L.append("")
        if tag == "seen":
            seen = td

    # S6: his clicks
    try:
        import backtest.his_tape as TP
        x = TP.entries()
        hit = tot = 0
        for r in x.itertuples():
            day = pd.Timestamp(r.d).strftime("%Y-%m-%d")
            if day not in seen:
                continue
            ts, mid, sp, o, h, l, c = seen[day]
            m = int(r.t // 60) - 1
            tot += 1
            hit += int(setup(o, h, l, c, m, W, K) == r.s)
        L.append(f"4. (post hoc) the frozen setup fires on his side at the minute before {hit} of his {tot} tick-day clicks.")
    except Exception as e:  # noqa: BLE001
        L.append(f"4. his clicks: not scored ({type(e).__name__}: {e})")
        hit, tot = 0, 1

    def g(k):
        return res[k]
    wr_all = [g(("nq", C_EX, True, "setup"))[1], g(("seen", True, "setup"))[1], g(("fresh", True, "setup"))[1]]
    ctl = [g(("nq", C_EX, True, "random"))[1], g(("seen", True, "random"))[1], g(("fresh", True, "random"))[1]]
    s1 = all(abs(w - q) <= 0.04 and w < 0.682 for w, q in zip(wr_all, ctl) if np.isfinite(w))
    diffs = [g(("nq", C_EX, True, "setup"))[0] - g(("nq", C_EX, True, "flip"))[0],
             g(("seen", True, "setup"))[0] - g(("seen", True, "flip"))[0],
             g(("fresh", True, "setup"))[0] - g(("fresh", True, "flip"))[0]]
    s2 = all(abs(x) <= 0.5 for x in diffs if np.isfinite(x))
    s3 = all(v < 0 for v in (g(("nq", C_EX, True, "setup"))[0], g(("seen", True, "setup"))[0], g(("fresh", True, "setup"))[0]))
    capd = g(("nq", C_EX, True, "setup")); unc = g(("nq", C_EX, False, "setup"))
    s4 = abs(capd[0] - unc[0]) < 0.4 and np.sign(capd[0]) == np.sign(unc[0]) and capd[2] <= unc[2] / 2
    f = g(("nq", C_FUT, True, "setup"))
    s5 = abs(f[0]) <= 0.6 and abs(f[3]) < 2
    L += ["", "PREDICTIONS",
          f"  S1 setup within 4 pts of random, under 68.2% ({', '.join(f'{w * 100:.1f}% vs {q * 100:.1f}%' for w, q in zip(wr_all, ctl))}) -> "
          f"{'RIGHT' if s1 else 'WRONG'}",
          f"  S2 setup minus flipped side within +-0.5 ({', '.join(f'{x:+.2f}' for x in diffs)}) -> {'RIGHT' if s2 else 'WRONG'}",
          f"  S3 frozen version below 0 at 2.16 on NQ live, seen and fresh ticks -> {'RIGHT' if s3 else 'WRONG'}",
          f"  S4 cap moves the average < 0.4 ({capd[0]:+.2f} vs {unc[0]:+.2f}), no sign change, trades halved ({capd[2]} vs {unc[2]}) -> "
          f"{'RIGHT' if s4 else 'WRONG'}",
          f"  S5 futures cost NQ live within +-0.6 and |t| < 2 ({f[0]:+.2f}, t {f[3]:+.2f}) -> {'RIGHT' if s5 else 'WRONG'}",
          f"  S6 (post hoc) setup at under a quarter of his clicks ({hit} of {tot}) -> {'RIGHT' if hit < tot / 4 else 'WRONG'}",
          "",
          f"Break-even win rate {STP / (TGT + STP) * 100:.1f}%; a driftless price wins {(STP - C_EX) / (TGT + STP) * 100:.1f}% at 2.16, "
          f"{(STP - C_FUT) / (TGT + STP) * 100:.1f}% at 0.75."]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
