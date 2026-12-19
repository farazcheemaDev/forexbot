"""s169 - THE AVERAGE CHART around his clicks vs the moments he did not take (2026-12-12)

THE USER (2026-12-12): "did we compare charts like this - his clicks and usual?" Not as one picture: s104 drew each trade, the tests
compared numbers. This overlays the AVERAGE price path, lined up to his side (up = his way), around his clicks against the same
sittings' other moments (2-20 min away, same second of the minute, >= 60 s from any click - 'if he had clicked then, the same way').
DATA  all his NASDAQ clicks from trades() (61, pre-market included; corrected clocks; the two of 2026-12-09), Exness USTECm ticks
  pulled from MT5 around each click (-25 min .. +25 min), mid as of each second.
PANELS  (1) minutes: -60 .. +15 min; (2) seconds: -120 .. +300 s. Mean +- 2 se; faint lines = his single clicks.
NUMBERS  his-way move his clicks vs controls at -60 min, -15 min, -5 min, -60 s, -10 s, -3 s, +10 s, +90 s, +5 min, +15 min (Welch t).
Descriptive (his clicks are in sample); the pictures show where the two paths separate.
RESULT (2026-12-12, logs/his_chart_compare.txt / .png; 60 clicks, 2,184 same-sitting moments) - THE PATHS SEPARATE ONLY AFTER THE CLICK.
  Before: his clicks vs the others at -60 / -15 / -5 min, -60 / -10 / -3 s: +2.8, +1.5, -2.7, -1.9, -1.6, +0.1 points (all |t| <= 1.5).
  The average shape (not significant, wide bands): the price stood ~5-10 points further his way 20-60 min earlier (an hour-long
  pullback against him), turned his way over the last ~5 min (-3.0 at -5 min) and the last ~40 s (-1.6 at -10 s), with a tiny dip in
  the last 3 s. After: +2.3 at +10 s (t 4.3), +8.1 at +90 s (t 3.3), then +5.8 / +10.1 at 5 / 15 min (t 0.9 / 0.8, the controls drift
  up too). The same-sitting moments are flat throughout.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_decompose import trades

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_chart_compare.txt"
PNG = ROOT / "logs" / "his_chart_compare.png"
PRE, POST = 3600, 900


def pull(mt5, utc, pre=PRE + 1300, post=POST + 1300):
    a = (utc - pd.Timedelta(seconds=pre)).tz_localize("UTC").to_pydatetime()
    b = (utc + pd.Timedelta(seconds=post)).tz_localize("UTC").to_pydatetime()
    tk = mt5.copy_ticks_range("USTECm", a, b, mt5.COPY_TICKS_ALL)
    if tk is None or len(tk) < 100:
        return None
    t = (pd.to_datetime(tk["time_msc"], unit="ms") - utc).total_seconds().to_numpy()
    mid = (tk["bid"] + tk["ask"]) / 2
    sec = np.arange(-pre, post + 1)
    k = np.searchsorted(t, sec, "right") - 1
    g = np.where(k >= 0, mid[np.clip(k, 0, None)], np.nan)
    return sec, g


def main():
    import MetaTrader5 as mt5
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    X = trades().sort_values("utc", kind="stable").reset_index(drop=True)
    assert mt5.initialize(), mt5.last_error()
    H, C = [], []
    try:
        for d, G in X.groupby(X.utc.dt.date):
            cl = [(pd.Timestamp(r.utc), int(r.s)) for r in G.itertuples()]
            for utc, s in cl:
                p = pull(mt5, utc)
                if p is None:
                    continue
                sec, g = p
                z = int(np.searchsorted(sec, 0))
                if not np.isfinite(g[z]):
                    continue

                def path(c):
                    seg = g[c - PRE:c + POST + 1]
                    return s * (seg - g[c]) if len(seg) == PRE + POST + 1 and np.isfinite(seg).mean() > 0.95 else None

                ph = path(z)
                if ph is not None:
                    H.append(ph)
                for k in list(range(-20, -1)) + list(range(2, 21)):
                    c = z + 60 * k
                    tc = utc + pd.Timedelta(seconds=60 * k)
                    if min(abs((tc - u).total_seconds()) for u, _ in cl) < 60:
                        continue
                    if c - PRE < 0 or c + POST >= len(g):
                        continue
                    pc = path(c)
                    if pc is not None:
                        C.append(pc)
    finally:
        mt5.shutdown()
    H, C = np.array(H), np.array(C)
    x = np.arange(-PRE, POST + 1)
    pr(f"backtest/his_chart_compare.py - {len(H)} of his clicks, {len(C)} same-sitting moments (his side); points his way")
    pr(f"  {'when':>8}  {'his clicks':>12}  {'other moments':>14}  {'difference':>11}  {'t':>6}")
    for lab, s_ in (("-60 min", -3600), ("-15 min", -900), ("-5 min", -300), ("-60 s", -60), ("-10 s", -10), ("-3 s", -3),
                    ("+10 s", 10), ("+90 s", 90), ("+5 min", 300), ("+15 min", 900)):
        i = s_ + PRE
        a, b = H[:, i], C[:, i]
        a, b = a[np.isfinite(a)], b[np.isfinite(b)]
        t = stats.ttest_ind(a, b, equal_var=False)
        pr(f"  {lab:>8}  {a.mean():+12.2f}  {b.mean():+14.2f}  {a.mean() - b.mean():+11.2f}  {t.statistic:+6.2f}")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 2, figsize=(15, 5))
    for ax, (lo, hi, unit, div) in zip(axs, ((-3600, 900, "minutes", 60), (-120, 300, "seconds", 1))):
        sl = slice(lo + PRE, hi + PRE + 1, 60 if div == 60 else 1)
        xx = x[sl] / div
        for row in H:
            ax.plot(xx, row[sl], color="#2a7", alpha=0.08, lw=0.7)
        for M, col, lab in ((H, "#1a6", f"his clicks (n {len(H)})"), (C, "#555", f"same sitting, not taken (n {len(C)})")):
            m = np.nanmean(M[:, sl], 0)
            se = np.nanstd(M[:, sl], 0, ddof=1) / np.sqrt(np.isfinite(M[:, sl]).sum(0))
            ax.plot(xx, m, color=col, lw=2, label=lab)
            ax.fill_between(xx, m - 2 * se, m + 2 * se, color=col, alpha=0.15)
        ax.axvline(0, color="k", lw=0.8)
        ax.axhline(0, color="k", lw=0.5)
        ax.set_ylim(-40, 40)
        ax.set_xlabel(f"{unit} from the click")
        ax.set_ylabel("points his way (Exness mid)")
        ax.legend(loc="upper left", fontsize=8)
    axs[0].set_title("1-minute view: 60 min before to 15 min after")
    axs[1].set_title("second view: 2 min before to 5 min after")
    fig.suptitle("Average chart around his clicks vs the same sittings' moments he did not take (lined up to his side)", fontsize=10)
    fig.tight_layout()
    fig.savefig(PNG, dpi=120)
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
