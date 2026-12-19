"""s154c - The rare-setup lead on the PAST: 16 years of NASDAQ futures minute bars, plus the newest Exness days (2026-12-12)

THE USER (2026-12-12): "can you test on past and stuff". The exact rule (his_rare_search.py) needs second data (the 10-s move, tick
pace), and Exness ticks start 2026-01. So:
  (A) EXACT rule on the newest days (2026-12-07 .. 12-10, Exness ticks; minute bars refreshed to 12-10).
  (B) a MINUTE PROXY of the same rule on Databento NQ futures 2010-06 .. 2025-12 (real volume) and, as a calibration, on Exness 2026:
        C2     the last closed 4h bar's close vs its EMA20 (bins on the app clock, 01/05/09 UTC) AND the 15-minute momentum agree
        dyh    yesterday's (Globex day) high minus the price, relative to the price: in its 2nd-3rd fifth
        v1     the decision minute's own move / the std of 1-minute moves over the last hour (signed): in its 1st-3rd fifth
        big5   minutes since the session's biggest 5-minute move: in its 1st-2nd fifth
        pace   the decision minute's volume / the mean of the 5 minutes before (log): top fifth
      fifths computed within each calendar year (the price level moves 10x over 16 years). Decide at a minute's close, enter there.
      10:00 - 19:18 New York, the 16:50 - 18:25 window left out (close, break, reopen); at most 3 trades a day, 30+ min apart;
      no decision within 20 minutes of a contract roll.
      Outcome: +-2.8 bp of price (= +-7 points at 25,000) on the following minute bars, up to 10 minutes; a bar touching both
      levels counts as a LOSS (pessimistic); unresolved -> exit at the 10th close. Costs: 0.9 bp round trip (Exness-like) and 0.3 bp
      (futures-like).
REGISTERED (2026-12-12, before the run)
  E1 the proxy on Exness 2026 wins 55-65% of resolved races (weaker than the exact rule's 61-74%: the proxy is coarse)   (60%)
  E2 NQ 2010-2025: the proxy wins 50-56% pooled; fewer than 12 of 16 years above 50%                                   (70%)
  E3 after 0.9 bp the pooled mean is negative                                                                           (75%)
  E4 the exact rule on 2026-12-07..12-10: fewer than 8 trades, cannot conclude                                           (75%)

RESULT (2026-12-12, logs/his_rare_past.txt) - THE PAST CANNOT BE TESTED WITH MINUTE BARS. (A) exact rule, 2026-12-07..12-10: 2 of 3
  (all fresh days now 7 of 10). (B) the minute proxy FAILS ITS CALIBRATION: on Exness 2026 - the very period where the exact rule
  wins 61-74% - the proxy wins 38.8% and its mirror 42.9% (both under 50% from the pessimistic same-bar rule at +-7 points, but the
  rule is not even better than its mirror). So the proxy is not the rule: the second-level parts (the 10-s move, tick pace) carry it.
  On NQ 2010-2025 the proxy reads 46.8% vs mirror 42.9%, 6 of 16 years above 50% - uninformative about the exact rule. E1 wrong,
  E2-E4 right as stated. A real past test needs second-level NASDAQ data (e.g. Databento NQ trades), which costs money.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_rare_past.txt"
R_BP = 2.8e-4
K4 = 1


def bars_nq():
    from backtest.nq_noise import load_nq
    d = load_nq()
    d = d[d.ts_event < "2026-01-01"]
    t = (d.ts_event.astype("int64") // 10**9).to_numpy()
    return pd.DataFrame({"t": t, "o": d.open.to_numpy(float), "h": d.high.to_numpy(float), "l": d.low.to_numpy(float),
                         "c": d.close.to_numpy(float), "v": d.volume.to_numpy(float), "inst": d.instrument_id.to_numpy()})


def bars_exness():
    m = pd.read_parquet(ROOT / "strategy_analysis" / "data" / "mt5_1m" / "USTECm.parquet").sort_values("t")
    return pd.DataFrame({"t": (m.t.to_numpy() // 1000).astype(np.int64), "o": m.o.to_numpy(float), "h": m.h.to_numpy(float),
                         "l": m.l.to_numpy(float), "c": m.c.to_numpy(float), "v": m.v.to_numpy(float), "inst": 0})


def features(B: pd.DataFrame) -> pd.DataFrame:
    B = B.drop_duplicates("t").sort_values("t").reset_index(drop=True)
    t, o, h, l, c, v = (B[k].to_numpy() for k in ("t", "o", "h", "l", "c", "v"))
    ny = pd.to_datetime(t, unit="s", utc=True).tz_convert("America/New_York")
    nymin = (ny.hour * 60 + ny.minute).to_numpy()
    gday = (ny + pd.Timedelta(hours=6)).normalize().tz_localize(None).to_numpy()
    nyday = ny.normalize().tz_localize(None).to_numpy()
    # 4h bars, last closed one at each minute
    st = (t - K4 * 3600) // 14400 * 14400 + K4 * 3600
    b4 = pd.DataFrame({"st": st, "c": c}).groupby("st").c.last()
    ema = b4.ewm(span=20, adjust=False).mean()
    a1_by_bar = np.sign(b4 - ema)
    keys = b4.index.to_numpy()
    j = np.searchsorted(keys, st) - 1                       # the bar BEFORE the current (forming) one
    A1 = np.where(j >= 25, a1_by_bar.to_numpy()[np.clip(j, 0, None)], 0)
    # yesterday's Globex high
    gh = pd.Series(h).groupby(gday).max()
    gk = gh.index.to_numpy()
    gi = np.searchsorted(gk, gday) - 1
    yhigh = np.where(gi >= 0, gh.to_numpy()[np.clip(gi, 0, None)], np.nan)
    c15 = np.r_[np.full(15, np.nan), c[:-15]]
    t15 = np.r_[np.full(15, -10**9), t[:-15]]
    B1 = np.where(t - t15 == 900, np.sign(c - c15), 0)
    C2 = np.where((A1 != 0) & (B1 == A1), A1, 0)
    r1 = np.r_[np.nan, np.diff(c)]
    sd = pd.Series(r1).rolling(60, min_periods=40).std().shift(1).to_numpy()
    v1 = (c - o) / sd
    m5 = pd.Series(v).rolling(5, min_periods=5).mean().shift(1).to_numpy()
    pace = np.log((v + 1) / (m5 + 1))
    # minutes since the session's biggest 5-minute move (session = New York day from 09:30)
    d5 = np.abs(c - np.r_[np.full(5, np.nan), c[:-5]])
    big5 = np.full(len(c), np.nan)
    sess = (nymin >= 570)
    for dday in np.unique(nyday):
        idx = np.flatnonzero((nyday == dday) & sess)
        if not len(idx):
            continue
        x = np.nan_to_num(d5[idx], nan=-1)
        run = np.maximum.accumulate(x)
        arg = np.zeros(len(idx), int)
        best = -1
        for k in range(len(idx)):
            if x[k] >= run[k] and x[k] > best:
                best, cur = x[k], k
            arg[k] = cur if best >= 0 else k
        big5[idx] = (t[idx] - t[idx[arg]]) / 60.0
    inst = B.inst.to_numpy()
    roll = np.zeros(len(c), bool)
    ch = np.flatnonzero(np.r_[False, inst[1:] != inst[:-1]])
    for k in ch:
        roll[max(k - 20, 0):k + 20] = True
    F = pd.DataFrame({"t": t, "c": c, "h": h, "l": l, "nymin": nymin, "nyday": nyday, "C2": C2, "dyh": (yhigh - c) / c,
                      "v1": v1, "big5": big5, "pace": pace, "roll": roll})
    F["year"] = pd.to_datetime(F.nyday).dt.year
    return F


def outcome(F, i):
    c, h, l, t = F.c.to_numpy(), F.h.to_numpy(), F.l.to_numpy(), F.t.to_numpy()
    return c, h, l, t


def run(F, label, pr):
    win = ((F.nymin >= 600) & (F.nymin <= 1158) & ~((F.nymin >= 1010) & (F.nymin <= 1105)) & ~F.roll & (F.C2 != 0)).to_numpy()
    q = {}
    for v in ("dyh", "v1", "big5", "pace"):
        q[v] = F[win].groupby("year")[v].quantile([0.2, 0.4, 0.6, 0.8]).unstack()
    def fifth(v):
        e = q[v].reindex(F.year).to_numpy()
        x = F[v].to_numpy()
        return np.where(np.isfinite(x), (x[:, None] > e).sum(1), -1)
    f_dyh, f_v1, f_b5, f_pace = fifth("dyh"), fifth("v1"), fifth("big5"), fifth("pace")
    rule = win & (f_dyh >= 1) & (f_dyh <= 2) & (f_v1 >= 0) & (f_v1 <= 2) & (f_b5 >= 0) & (f_b5 <= 1) & (f_pace == 4)
    alone = win
    c, h, l, t = F.c.to_numpy(), F.h.to_numpy(), F.l.to_numpy(), F.t.to_numpy()
    side_all = F.C2.to_numpy()
    days = F.nyday.to_numpy()

    def take(mask):
        idx = np.flatnonzero(mask)
        kept, last_day, last_t, n = [], None, -10**9, 0
        for i in idx:
            if days[i] != last_day:
                last_day, n, last_t = days[i], 0, -10**9
            if n < 3 and t[i] - last_t >= 1800:
                kept.append(i)
                n += 1
                last_t = t[i]
        return np.array(kept, int)

    def score(kept, flip=1):
        res, bp, yr = [], [], []
        for i in kept:
            s = side_all[i] * flip
            e = c[i]
            r = R_BP * e
            out, pnl = np.nan, None
            for k in range(1, 11):
                if i + k >= len(c) or t[i + k] - t[i] > 60 * k + 120:
                    break
                up = (h[i + k] - e) * s >= r if s > 0 else (e - l[i + k]) >= r
                dn = (e - l[i + k]) >= r if s > 0 else (h[i + k] - e) >= r
                if dn:
                    out, pnl = 0.0, -R_BP
                    break
                if up:
                    out, pnl = 1.0, R_BP
                    break
            if pnl is None:
                kk = min(i + 10, len(c) - 1)
                pnl = s * (c[kk] - e) / e
            res.append(out)
            bp.append(pnl * 1e4)
            yr.append(pd.Timestamp(days[i]).year)
        return np.array(res), np.array(bp), np.array(yr)

    for nm, mk, fl in (("RULE (proxy)", rule, 1), ("rule mirrored", rule, -1), ("C2 alone", alone, 1)):
        kept = take(mk)
        res, bp, yr = score(kept, fl)
        rr = res[np.isfinite(res)]
        pr(f"  {label} {nm:<15} trades {len(kept):>5}  race win {rr.mean() * 100:5.1f}% of {len(rr)} resolved  mean {bp.mean():+.2f} bp"
           f"  after 0.9 bp {bp.mean() - 0.9:+.2f}  after 0.3 bp {bp.mean() - 0.3:+.2f}")
        if nm == "RULE (proxy)":
            by = pd.DataFrame({"y": yr, "w": res, "bp": bp}).groupby("y").agg(win=("w", "mean"), n=("w", "size"), bp=("bp", "mean"))
            pr("     by year: " + ", ".join(f"{y} {r.win * 100:.0f}%/{int(r.n)} ({r.bp:+.1f}bp)" for y, r in by.iterrows()))
            pr(f"     years above 50%: {int((by.win > 0.5).sum())} of {len(by)}")


def exact_newest(pr):
    import backtest.his_rare_search as S
    import backtest.his_rare_check as C
    from backtest.his_rule_check import day_rows
    from backtest.his_chart_link import Charts
    import MetaTrader5 as mt5
    M = C.load()
    sp = S.Rare(M)
    rule = C.find_rule(sp)
    Ch = Charts()
    assert mt5.initialize(), mt5.last_error()
    rows, TKn = [], {}
    for d in pd.bdate_range("2026-12-07", "2026-12-10"):
        a = pd.Timestamp(f"{d.date()} 09:30", tz="America/New_York").tz_convert("UTC")
        tk = mt5.copy_ticks_range("USTECm", a.to_pydatetime(), (a + pd.Timedelta(hours=10)).to_pydatetime(), mt5.COPY_TICKS_ALL)
        if tk is None or len(tk) < 1000:
            continue
        ts = tk["time_msc"] / 1000.0 - a.value / 1e9
        rows += day_rows(Ch, ts, (tk["bid"] + tk["ask"]) / 2, d, [])
    mt5.shutdown()
    Fr = pd.DataFrame(rows)
    if not len(Fr):
        pr("  EXACT rule, 2026-12-07..12-10: no data")
        return
    Fr = Fr[~((Fr.t >= S.BREAK[0]) & (Fr.t <= S.BREAK[1]))]
    sp.S["new"] = sp._split(Fr)
    n, w = sp.score(rule, "new")
    pr(f"  EXACT rule on 2026-12-07..12-10 ({Fr.day.nunique()} days): {w} of {n} won (mid race)")


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    pr("backtest/his_rare_past.py - the rare-setup lead on the past (minute proxy) and the newest days (exact)")
    pr("\n(A) EXACT RULE, NEWEST DAYS")
    try:
        exact_newest(pr)
    except Exception as e:  # noqa: BLE001
        pr(f"  exact newest days failed: {type(e).__name__}: {e}")
    pr("\n(B) MINUTE PROXY")
    run(features(bars_exness()), "Exness 2026   ", pr)
    run(features(bars_nq()), "NQ 2010-2025  ", pr)
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
