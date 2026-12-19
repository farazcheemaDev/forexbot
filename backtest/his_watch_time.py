"""Does his read need watching time? (s228, 2026-12-19)

Clue from s223: on the 2 Feb gold frenzy (37 trades in ~48 min) his edge vanished; on calm days it held. Test on his 70
NASDAQ clicks: +-7 race (Exness USTECm 1-s grid, entry + 2 s, his side) by the time since his PREVIOUS close in the same
day (first click of a sitting = 'fresh'), by position in the sitting, after a previous win vs loss, and by size.
Same-sitting controls (every 15 s within +-20 min, his side) give each bucket's own baseline.
PREDICTION (before the run): quick re-entries (< 60 s after a close) win less than fresh clicks; difference 10-25 points,
not significant on ~70 clicks.
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from backtest.scalper_ideas4 import race_t, ATLAS, N, H
from backtest.his_decompose import trades

T = trades().sort_values("utc", kind="stable").reset_index(drop=True)
rows = []
for d, g in T.groupby("d"):
    f = ATLAS / f"{pd.Timestamp(d).date()}.npz"
    if not f.exists():
        continue
    m = pd.Series(np.load(f)["nq_mid"]).ffill().bfill().to_numpy()
    prev_close, prev_win, nth = None, None, 0
    for r in g.itertuples():
        k = int(np.floor(5.5 * 3600 + r.t)) - 1
        if not (1800 <= k < N - H - 5):
            continue
        w, _ = race_t(m, np.array([k]), np.array([r.s]), lag=2)
        sit = np.arange(k - 1200, k + 1201, 15); sit = sit[(np.abs(sit - k) >= 60) & (sit >= 1800) & (sit < N - H - 5)]
        cw, _ = race_t(m, sit, np.full(len(sit), r.s), lag=2)
        gap = np.inf if prev_close is None else r.t - prev_close
        nth = 1 if gap > 1800 else nth + 1
        rows.append(dict(d=d, gap=gap, nth=nth, prev_win=prev_win if gap <= 1800 else None, lots=r.lots, s=r.s,
                         won=w[0], ctl=np.nanmean(cw)))
        prev_close, prev_win = r.t + r.hold, w[0]
R = pd.DataFrame(rows)
L = [f"backtest/his_watch_time.py; {len(R)} NASDAQ clicks on the grids, race {np.nanmean(R.won)*100:.0f}% vs same-sitting {R.ctl.mean()*100:.0f}%", ""]
def show(lab, mask):
    q = R[mask]
    L.append(f"  {lab:38s} n {len(q):2d} | his {np.nanmean(q.won)*100:5.1f}% | same-sitting {q.ctl.mean()*100:5.1f}%")
L.append("BY TIME SINCE HIS PREVIOUS CLOSE (same day)")
show("fresh (no trade in the last 30 min)", R.gap > 1800)
show("5-30 min after a close", (R.gap > 300) & (R.gap <= 1800))
show("1-5 min after a close", (R.gap > 60) & (R.gap <= 300))
show("< 60 s after a close (quick re-entry)", R.gap <= 60)
L.append("BY POSITION IN THE SITTING")
for n in (1, 2, 3):
    show(f"trade #{n}" if n < 3 else "trade #3 or later", R.nth == n if n < 3 else R.nth >= 3)
L.append("AFTER HIS PREVIOUS RACE IN THE SITTING")
show("after a win", R.prev_win == 1.0); show("after a loss", R.prev_win == 0.0)
L.append("BY SIDE"); show("sells", R.s < 0); show("buys", R.s > 0)
Path(ROOT / "logs" / "his_watch_time.txt").write_text("\n".join(L) + "\n", encoding="utf-8"); print("\n".join(L))

# --- added after the first run (post hoc): volatility at the click, and repeats of the sitting's first side
vol, same = [], []
for d, g in T.groupby("d"):
    f = ATLAS / f"{pd.Timestamp(d).date()}.npz"
    if not f.exists():
        continue
    m = pd.Series(np.load(f)["nq_mid"]).ffill().bfill().to_numpy()
    d90 = np.r_[np.full(90, np.nan), np.abs(m[90:] - m[:-90])]
    first = None; lastt = -1e9
    for r in g.itertuples():
        k = int(np.floor(5.5 * 3600 + r.t)) - 1
        if not (1800 <= k < N - H - 5):
            continue
        first = r.s if r.t - lastt > 1800 else first
        lastt = r.t + r.hold
        vol.append(np.nanmedian(d90[k - 1800:k + 1:15])); same.append(r.s == first)
R["X"] = vol; R["same_as_first"] = same
L.append(""); L.append("POST HOC: BY VOLATILITY AT THE CLICK (median 90-s move over the past 30 min, NQ points; terciles)")
for lab, (a, b) in zip(("calm", "middle", "wild"), ((0, 1/3), (1/3, 2/3), (2/3, 1))):
    lo, hi = R.X.quantile(a), R.X.quantile(b)
    show(f"{lab} ({lo:.1f}-{hi:.1f} pts)", (R.X >= lo) & (R.X <= hi))
L.append("POST HOC: LATER TRADES IN A SITTING")
show("same side as the sitting's first trade", (R.nth > 1) & R.same_as_first)
show("opposite side to the first trade", (R.nth > 1) & ~R.same_as_first)
Path(ROOT / "logs" / "his_watch_time.txt").write_text("\n".join(L) + "\n", encoding="utf-8"); print("\n".join(L[-8:]))

# --- post hoc 2: the same volatility split with the race scaled to the market's own move size (X = median 90-s move)
ws = []
for d, g in T.groupby("d"):
    f = ATLAS / f"{pd.Timestamp(d).date()}.npz"
    if not f.exists():
        continue
    m = pd.Series(np.load(f)["nq_mid"]).ffill().bfill().to_numpy()
    d90 = np.r_[np.full(90, np.nan), np.abs(m[90:] - m[:-90])]
    for r in g.itertuples():
        k = int(np.floor(5.5 * 3600 + r.t)) - 1
        if not (1800 <= k < N - H - 5):
            continue
        X = np.nanmedian(d90[k - 1800:k + 1:15])
        w, _ = race_t(m, np.array([k]), np.array([r.s]), X=X, lag=2)
        sit = np.arange(k - 1200, k + 1201, 15); sit = sit[(np.abs(sit - k) >= 60) & (sit >= 1800) & (sit < N - H - 5)]
        cw, _ = race_t(m, sit, np.full(len(sit), r.s), X=X, lag=2)
        ws.append((w[0], np.nanmean(cw)))
R["wX"], R["cX"] = [a for a, b in ws], [b for a, b in ws]
L.append(""); L.append("POST HOC 2: VOLATILITY TERCILES WITH THE RACE SCALED TO X (his / same-sitting)")
for lab, (a, b) in zip(("calm", "middle", "wild"), ((0, 1/3), (1/3, 2/3), (2/3, 1))):
    lo, hi = R.X.quantile(a), R.X.quantile(b)
    q = R[(R.X >= lo) & (R.X <= hi)]
    L.append(f"  {lab:7s} n {len(q):2d} | his {np.nanmean(q.wX)*100:5.1f}% | same-sitting {q.cX.mean()*100:5.1f}%")
Path(ROOT / "logs" / "his_watch_time.txt").write_text("\n".join(L) + "\n", encoding="utf-8"); print("\n".join(L[-4:]))
