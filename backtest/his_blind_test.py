"""THE BLIND CHART TEST: CAN I (THE AI), READING THE CHARTS LIKE A TRADER, CALL HIS SIDE? (2026-12-14)

THE USER (2026-12-14): "what if instead of a python script an AI analyses and tries to predict how he does it" -> "yes build and run the
blind test".
DESIGN   40 of his NASDAQ clicks since 2026-01 (random, seed 2026; 2026-12-14 left out - I saw that sitting with its sides) and 40 SKIPPED
         moments, one from the same sitting as each click (2-20 min away, the same second of the minute, >= 60 s from any click). Each
         moment becomes one picture, cut off at the moment (the forming candles built from ticks up to that instant, nothing after):
           top    4-hour candles, the last 30 (UTC 4h boundaries, Exness MT5)
           middle 1-minute candles, the last 60 minutes
           bottom the 1-second mid, the last 120 s
         No dates, no times, no side. 80 pictures, shuffled, numbered 01..80 (strategy_analysis/data/blind/). The key (which picture is
         his, his side, the race on ticks for a buy) is written to strategy_analysis/data/blind/key.csv, which I DO NOT OPEN until my calls
         are written to logs/his_blind_calls.csv (id, call B/S, confidence 1-3, a few words why).
SCORE    (1) my calls vs HIS side at his 40 moments; (2) my calls vs what the market did (the +-7 race on ticks, 600 s) at all 80;
         (3) his side's race at his 40 (the yardstick). Binomial against 50%.
BAR      a find = my calls match his side >= 60% (p < 0.05, i.e. >= 26 of 40) AND my calls win the race >= 58% at the 40 skipped moments.
REGISTERED (2026-12-14, before any picture is drawn)
  B1 my calls match his side 40-60% (no find)                                                                               (85%)
  B2 my calls win the race 40-60% at the skipped moments                                                                    (85%)
  B3 my high-confidence calls do no better than my low-confidence ones                                                      (70%)

RESULT (2026-12-14, logs/his_blind_test.txt, my calls logs/his_blind_calls.csv) - NO FIND. B1 RIGHT, B2 WRONG (high), B3 untestable
  (I gave no confidence-3 call).
  80 pictures (40 his, 40 skipped), called blind, written to file before the key was opened. My call = HIS side 19 of 40 (48%, p 0.88).
  My calls won the +-7 race at his moments 18 of 39 (46%) while HIS side won 35 of 39 (90%) at the same moments; at the skipped moments
  my calls won 27 of 40 (68%, raw p 0.038 - one of three looks, and the pictures cluster in ~15 days, so the effective sample is
  smaller: a lean, not a find). My reading was mostly 'go with the 1-minute trend / fade the bounce in a 4h downtrend'; at his moments
  that reading agreed with him half the time and lost; at ordinary moments it did a bit better than a coin. Confidence 2 calls matched
  his side 8 of 13, confidence 1 11 of 27 (small).

    python -m backtest.his_blind_test --build     (draws the pictures; prints NOTHING about sides)
    python -m backtest.his_blind_test --score     (after logs/his_blind_calls.csv exists)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "strategy_analysis" / "data" / "blind"
KEY = DIR / "key.csv"
CALLS = ROOT / "logs" / "his_blind_calls.csv"
LOG = ROOT / "logs" / "his_blind_test.txt"
N = 40


def moments():
    from backtest.his_decompose import trades
    X = trades()
    X["utc"] = pd.to_datetime(X.utc)
    X = X[(X.utc >= "2026-01-01") & (X.utc.dt.date != pd.Timestamp("2026-12-14").date())].sort_values("utc").reset_index(drop=True)
    rng = np.random.default_rng(2026)
    pick = np.sort(rng.choice(len(X), size=min(N, len(X)), replace=False))
    allc = X.utc.to_numpy()
    rows = []
    for i in pick:
        u, s = X.utc[i], int(X.s[i])
        rows.append(dict(kind="his", utc=u, side=s))
        cands = []
        for k in range(2, 21):
            for sg in (1, -1):
                c = u + pd.Timedelta(minutes=sg * k)
                if np.min(np.abs((allc - np.datetime64(c)) / np.timedelta64(1, "s"))) >= 60:
                    cands.append(c)
        rows.append(dict(kind="skip", utc=cands[rng.integers(len(cands))], side=0))
    return pd.DataFrame(rows)


_B = None


def bars():
    """Exness USTECm 1-minute MID bars built from every tick (backtest/mt5_1m.py; 2026-01-01 .. 2026-12-11)."""
    global _B
    if _B is None:
        d = pd.read_parquet(ROOT / "strategy_analysis" / "data" / "mt5_1m" / "USTECm.parquet")
        _B = pd.DataFrame({"t": pd.to_datetime(d.t, unit="ms"), "open": d.o, "high": d.h, "low": d.l, "close": d.c})
    return _B


def data_at(mt5, u):
    B = bars()
    m = B[(B.t < u) & (B.t >= u - pd.Timedelta(days=8))].copy()
    tk = mt5.copy_ticks_range("USTECm", (u - pd.Timedelta(minutes=3)).tz_localize("UTC").to_pydatetime(),
                              (u + pd.Timedelta(seconds=620)).tz_localize("UTC").to_pydatetime(), mt5.COPY_TICKS_ALL)
    if len(m) < 100 or tk is None or len(tk) < 50:
        return None
    cur = u.floor("min")
    m = m[m.t < cur]                                                   # closed minutes only
    t = pd.to_datetime(tk["time_msc"], unit="ms")
    mid = (tk["bid"] + tk["ask"]) / 2
    keep = (tk["bid"] > 0) & (tk["ask"] > 0)
    t, mid = t[keep], mid[keep]
    before = t <= u
    if before.sum() < 10:
        return None
    # forming minute from ticks in [cur, u]
    fm = mid[(t >= cur) & before]
    if len(fm):
        m = pd.concat([m, pd.DataFrame([dict(t=cur, open=fm[0], high=fm.max(), low=fm.min(), close=fm[-1])])], ignore_index=True)
    m = m[["t", "open", "high", "low", "close"]]
    # 4h on UTC 4-hour boundaries from the minutes (closed minutes + the forming one: nothing after u)
    h4 = m.set_index("t").resample("4h", origin="epoch").agg(dict(open="first", high="max", low="min", close="last")).dropna().tail(30)
    m1 = m.tail(60)
    tb = (t[before] - u).total_seconds().to_numpy()
    sec = np.arange(-120, 1)
    k = np.searchsorted(tb, sec, "right") - 1
    g = np.where(k >= 0, mid[before][np.clip(k, 0, None)], np.nan)
    # the race for a BUY from the moment, on ticks
    after = ~before
    p0 = mid[before][-1]
    path = mid[after] - p0
    up, dn = np.flatnonzero(path >= 7), np.flatnonzero(path <= -7)
    race_buy = np.nan if (not len(up) and not len(dn)) else float(len(up) > 0 and (not len(dn) or up[0] < dn[0]))
    return h4, m1, sec, g, race_buy


def candles(ax, df):
    for i, r in enumerate(df.itertuples()):
        c = "#1a9850" if r.close >= r.open else "#d73027"
        ax.vlines(i, r.low, r.high, color=c, lw=0.8)
        ax.add_patch(__import__("matplotlib.patches", fromlist=["Rectangle"]).Rectangle(
            (i - 0.35, min(r.open, r.close)), 0.7, max(abs(r.close - r.open), 0.25), color=c))
    ax.set_xlim(-1, len(df))
    ax.set_xticks([])


def build():
    import MetaTrader5 as mt5
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    DIR.mkdir(parents=True, exist_ok=True)
    M = moments()
    assert mt5.initialize(), mt5.last_error()
    got = []
    try:
        for r in M.itertuples():
            d = data_at(mt5, pd.Timestamp(r.utc))
            got.append(d)
    finally:
        mt5.shutdown()
    M["ok"] = [d is not None for d in got]
    order = np.random.default_rng(77).permutation(len(M))
    key = []
    n = 0
    for j in order:
        d = got[j]
        if d is None:
            continue
        n += 1
        h4, m1, sec, g, race_buy = d
        fig, ax = plt.subplots(3, 1, figsize=(9, 8.2), gridspec_kw=dict(height_ratios=[1, 1.15, 0.85]))
        candles(ax[0], h4)
        ax[0].set_title("4-hour candles (last 30; the last one still forming)", fontsize=10)
        candles(ax[1], m1)
        ax[1].set_title("1-minute candles (last 60 minutes; the last one forming up to this second)", fontsize=10)
        ax[2].plot(sec, g, color="#333", lw=1)
        ax[2].set_xlim(-120, 2)
        ax[2].set_title("1-second price, last 120 seconds (0 = now)", fontsize=10)
        for a in ax:
            a.yaxis.tick_right()
            a.tick_params(labelsize=8)
            a.grid(alpha=0.2)
        fig.suptitle(f"Picture {n:02d}: buy or sell NOW?", fontsize=12)
        fig.tight_layout()
        fig.savefig(DIR / f"img_{n:02d}.png", dpi=80)
        plt.close(fig)
        r = M.iloc[j]
        key.append(dict(id=n, kind=r.kind, utc=str(r.utc), side=int(r.side), race_buy=race_buy))
    pd.DataFrame(key).to_csv(KEY, index=False)
    print(f"built {n} pictures in {DIR.relative_to(ROOT)} (key written, not shown)")


def score():
    from scipy.stats import binomtest
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    K = pd.read_csv(KEY)
    C = pd.read_csv(CALLS)
    D = K.merge(C, on="id")
    D["c"] = np.where(D.call.str.upper().str.startswith("B"), 1, -1)
    D["race_mine"] = np.where(D.c > 0, D.race_buy, 1 - D.race_buy)
    D["race_his"] = np.where(D.side > 0, D.race_buy, 1 - D.race_buy)
    h, s = D[D.kind == "his"], D[D.kind == "skip"]
    m = int((h.c == h.side).sum())
    pr(f"backtest/his_blind_test.py --score: {len(D)} pictures called ({len(h)} his, {len(s)} skipped)")
    pr(f"\n  (1) my call = HIS side: {m} of {len(h)} = {m / len(h):.0%}   p {binomtest(m, len(h)).pvalue:.3f}")
    for nm, g in (("his moments", h), ("skipped moments", s), ("all", D)):
        g = g[g.race_mine.notna()]
        w = int(g.race_mine.sum())
        pr(f"  (2) my calls won the +-7 race at {nm:<16}: {w} of {len(g)} = {w / len(g):.0%}   p {binomtest(w, len(g)).pvalue:.3f}")
    g = h[h.race_his.notna()]
    pr(f"  (3) HIS side won the race at his moments: {int(g.race_his.sum())} of {len(g)} = {g.race_his.mean():.0%}")
    pr("\n  by my confidence:")
    for cf, g in D.groupby("confidence"):
        hh = g[g.kind == "his"]
        rr = g[g.race_mine.notna()]
        pr(f"   confidence {cf}: {len(g)} calls; = his side {int((hh.c == hh.side).sum())}/{len(hh)}; race won {int(rr.race_mine.sum())}/{len(rr)}")
    sk = s[s.race_mine.notna()]
    find = m >= 26 and sk.race_mine.mean() >= 0.58
    hi = D[D.confidence >= 3]
    lo = D[D.confidence <= 1]
    pr("\n  PREDICTIONS")
    pr(f"   B1 my calls match his side 40-60% -> {'RIGHT' if 0.4 <= m / len(h) <= 0.6 else 'WRONG'} ({m / len(h):.0%})")
    pr(f"   B2 my calls win 40-60% at skipped moments -> {'RIGHT' if 0.4 <= sk.race_mine.mean() <= 0.6 else 'WRONG'} ({sk.race_mine.mean():.0%})")
    if len(hi) and len(lo):
        a = (hi.race_mine.mean(), lo.race_mine.mean())
        pr(f"   B3 high-confidence no better than low -> {'RIGHT' if a[0] <= a[1] + 0.1 else 'WRONG'} (race {a[0]:.0%} vs {a[1]:.0%})")
    pr(f"\n  VERDICT: {'A FIND - the charts carry his side' if find else 'NO FIND - reading the charts blind, I cannot call his side'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if "--build" in sys.argv:
        build()
    elif "--score" in sys.argv:
        score()
    else:
        sys.exit(__doc__)
