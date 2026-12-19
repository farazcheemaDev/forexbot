"""s152b - The one cluster the rule search turned up, checked hard (2026-12-12)

FOUND AFTER LOOKING (his_rule_search.py, 2026-12-11): the registered selection failed on TEST (51.7%), but the money objective's top
100 rules (ranked on TRAIN only) read a median 55.7% on test, 36% of them above 57%. They are mostly one rule:
  CORE = A7 (4h structure break: beyond the latest 4h swing high -> buy, below the swing low -> sell)
         & 4h ATR in its lowest fifth (train quintile) & BIG5 in its top fifth (the last big 5-minute move is long ago)
This file is POST HOC: it was chosen after the test days were seen. Its job is to find out whether it is a few days or a real effect.
CHECKS  (1) CORE and its parts on train / val / test: races, distinct days, day-clustered t, best-3-days-removed. (2) The races are
  37 s apart and overlap: one race per day per side (the first firing) as well. (3) FRESH days never in any file: 2026-11-23 ..
  2026-12-04, Exness ticks pulled from MT5 (the minute bars end 2026-12-04).
REGISTERED (2026-12-12, before the checks)
  K1 CORE fires on few distinct days (<= 15 test days) and its test edge falls under 55% once its best 3 days are removed   (70%)
  K2 one race per day: the test win is within 45-60% (too few to say)                                                        (75%)
  K3 fresh days: 0-6 days fire; nothing can be concluded                                                                     (70%)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

import backtest.his_rule_search as R
from backtest.his_burst_phase import grid, T_END, day_state
from backtest.his_chart_link import Charts

LOG = R.ROOT / "logs" / "his_rule_check.txt"


def build():
    if R.CACHE.exists():
        return pd.read_pickle(R.CACHE)
    X, TK = R.trades(), R.ticks()
    C = Charts()
    days = sorted(TK)
    split = {d: ("train" if i < 0.6 * len(days) else "val" if i < 0.8 * len(days) else "test") for i, d in enumerate(days)}
    clicks = {}
    for r in X.itertuples():
        clicks.setdefault(r.d, []).append((int(r.t), int(r.s)))
    MR = []
    for d in days:
        rows = day_rows(C, TK[d][0], TK[d][1], d, [x for x, _ in clicks.get(d, [])])
        for r in rows:
            r["split"] = split[d]
        MR += rows
    M = pd.DataFrame(MR)
    pd.to_pickle((M, None), R.CACHE)
    return M, None


def day_rows(C, ts, mid, d, cl):
    g = grid(ts, mid)
    st = day_state(g)
    sec = np.floor(ts).astype(np.int64)
    cnt = np.bincount(sec[(sec >= 0) & (sec < len(g))], minlength=len(g)).astype(float)
    d0 = R.ny0(d)
    out = []
    for t in range(1800, T_END - 700, 37):
        if any(abs(t - x) <= 1200 for x in cl):
            continue
        row = R.moment(C, g, cnt, st, d0, t)
        if row is None:
            continue
        row.update(day=str(d)[:10], t=t, lab=R.race_lab(g, t))
        out.append(row)
    return out


def fresh_rows(C):
    import MetaTrader5 as mt5
    assert mt5.initialize(), mt5.last_error()
    rows = []
    for d in pd.bdate_range("2026-11-23", "2026-12-04"):
        a = pd.Timestamp(f"{d.date()} 09:30", tz="America/New_York").tz_convert("UTC")
        tk = mt5.copy_ticks_range("USTECm", a.to_pydatetime(), (a + pd.Timedelta(hours=10)).to_pydatetime(), mt5.COPY_TICKS_ALL)
        if tk is None or len(tk) < 1000:
            continue
        ts = (tk["time_msc"] / 1000.0) - a.value / 1e9
        mid = (tk["bid"] + tk["ask"]) / 2
        r = day_rows(C, ts, mid, d, [])
        for x in r:
            x["split"] = "fresh"
        rows += r
    mt5.shutdown()
    return pd.DataFrame(rows)


def report(pr, F, label, side, mask):
    m = mask & (side != 0) & (F.lab.to_numpy() != 0)
    if not m.any():
        pr(f"  {label:<40} no firing")
        return
    win = (side[m] == F.lab.to_numpy()[m]).astype(float)
    days = F.day.to_numpy()[m]
    dd = pd.Series(win).groupby(days).agg(["mean", "size"])
    t = (dd["mean"].mean() - 0.5) / (dd["mean"].std() / np.sqrt(len(dd))) if len(dd) > 2 else np.nan
    drop = dd.sort_values("mean", ascending=False).iloc[3:]
    w3 = (drop["mean"] * drop["size"]).sum() / max(drop["size"].sum(), 1)
    # one race per day per side
    first = pd.DataFrame({"d": days, "s": side[m], "w": win}).groupby(["d", "s"]).first()
    pr(f"  {label:<40} {win.mean() * 100:5.1f}% of {len(win):>5} races on {len(dd):>3} days (day t {t:+.2f});"
       f" without best 3 days {w3 * 100:5.1f}%; one race a day/side {first.w.mean() * 100:5.1f}% of {len(first)}")


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    M, _ = build()
    C = Charts()
    Fr = fresh_rows(C)
    tr = M[M.split == "train"]
    q = {v: np.nanquantile(tr[v].to_numpy(float), [0.2, 0.8]) for v in ("4h_atr", "BIG5")}
    pr("backtest/his_rule_check.py - POST HOC check of CORE = A7 & 4h ATR lowest fifth & BIG5 top fifth (edges from train)")
    pr(f"  4h ATR lowest fifth: <= {q['4h_atr'][0]:.1f} points;  BIG5 top fifth: >= {q['BIG5'][1]:.0f} s since the biggest 5-min move")
    for name, F in (("train", M[M.split == "train"]), ("val", M[M.split == "val"]), ("test", M[M.split == "test"]), ("FRESH 11-23..12-04", Fr)):
        if not len(F):
            pr(f"\n{name}: no data")
            continue
        a7 = F.A7.to_numpy()
        lowv = F["4h_atr"].to_numpy(float) <= q["4h_atr"][0]
        calm = F.BIG5.to_numpy(float) >= q["BIG5"][1]
        pr(f"\n{name}: {len(F)} moments on {F.day.nunique()} days; days with 4h ATR in the lowest fifth: {F[lowv].day.nunique()}")
        report(pr, F, "A7 alone", a7, np.ones(len(F), bool))
        report(pr, F, "A7 & low 4h ATR", a7, lowv)
        report(pr, F, "A7 & calm (BIG5)", a7, calm)
        report(pr, F, "CORE: A7 & low 4h ATR & calm", a7, lowv & calm)
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
