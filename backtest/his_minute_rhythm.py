"""s147 - Do other people's orders bunch up at a fixed delay after each 1-minute close, and is he ahead of them? (2026-12-11)

THE COUNCIL (First Principles, 2026-12-11): he clicks 10-16 s after a 1-minute close; maybe retail market orders arrive in a burst
some seconds after each close and his push is that burst landing just after him. Never measured.
DATA  (a) CME trades with the aggressor side in his 31 windows (~42 min each, 2026-01..09): NQ (full size) and MNQ (micro - the
  retail-sized contract), Databento, already on disk; the NQ mid on a 1-s grid for candle direction. (b) Exness USTECm ticks on all
  225 tick days (09:30-19:30 New York) - a far larger sample of the same rhythm.
PARTS
  A  activity by second of the minute (0..59): trades per second, relative to the mean - NQ, MNQ (windows) and Exness ticks (all days)
  B  CHASE: in the 5-s bins after each 1-minute close, the signed aggressive volume (MNQ, NQ) and the Exness mid move IN THE DIRECTION
     OF THE CANDLE THAT JUST CLOSED (positive = people chase the close)
  C  at HIS clicks (statement clicks inside the windows): signed aggressive flow his way in the 15 s before and the 30 s after,
     MNQ and NQ, vs control moments at the same second of the minute in the same window
REGISTERED (2026-12-11, before the run)
  M1 activity has no bump at 10-20 s after the close larger than 15% of the mean (55%)
  M2 no chase: the Exness move in the closed candle's direction is within +-0.3 points in every 5-s bin of the first 30 s (65%)
  M3 the flow after his clicks is his way (it moves price), but not more than at same-second controls of similar price move (60%)

RESULT (2026-12-11, logs/his_minute_rhythm.txt; 1,310 CME minutes in his windows, 225 Exness tick days)
  A: there IS a rhythm, but at 0-10 s, not 10-16 s: trades per second run 1.37x (NQ) / 1.34x (MNQ) / 1.27x (Exness) the minute's
     mean in the first 5 s after a close, 1.12 / 1.12 / 1.08 at 5-10 s, back to ~1.0 by 10-15 s and below 1 later. M1 right.
  B: people CHASE the close with market orders - MNQ aggressive flow in the direction of the candle that just closed +13 / +16 lots
     in the first two 5-s bins (t 3.2 / 3.8), NQ +2 / +3.5 (t 2.1 / 2.9), gone by 15-20 s - but price barely moves: Exness -0.02 /
     +0.03 points (M2 right). The chase is absorbed.
  C: before his click no flow his way (rank 0.52-0.53); in the 30 s after it aggressive flow is strongly his way (MNQ +203 lots vs
     +6, NQ +36 vs +4, rank 0.62-0.63, p 0.002-0.006) - the push itself (s77: made like any move of that size).
  READING: he clicks 10-16 s after the close, exactly when the post-close chase burst has died down and been absorbed; the push
  that follows is new aggressive flow his way, starting after him. Recall s130: his side agrees with the closed candle (the
  chasers' direction) 48% - he is neither with nor against the chase as a rule.
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_decompose import ticks
from backtest.his_fair_value import on_grid

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_minute_rhythm.txt"


def main():
    out = []
    pr = lambda *a: (print(*a), out.append(" ".join(str(x) for x in a)))
    rng = np.random.default_rng(147)
    nqt = pickle.loads((DATA / "nq_trades_windows.pkl").read_bytes())
    mnq = pickle.loads((DATA / "mnq_trades_his.pkl").read_bytes())
    nqd = pickle.loads((DATA / "nq_bbo1s.pkl").read_bytes())
    import backtest.his_tape as TP
    xe = TP.entries()
    # A + B on the CME windows
    act = {"NQ": np.zeros(60), "MNQ": np.zeros(60)}
    nmin = 0
    chase = {"NQ": [[] for _ in range(12)], "MNQ": [[] for _ in range(12)]}
    his_flow = {k: {"pre": [], "post": [], "cpre": [], "cpost": []} for k in ("NQ", "MNQ")}
    for key, s in nqd.items():
        a, b = pd.Timestamp(key[0]), pd.Timestamp(key[1])
        grid = pd.date_range(a, b, freq="1s")
        mid = on_grid(s, grid)
        t0s = int(a.value // 10**9)
        secs = np.arange(len(grid)) + t0s
        books = {}
        for nm, src in (("NQ", nqt), ("MNQ", mnq)):
            d = src.get(key)
            if d is None:
                continue
            sec = (d.ns.to_numpy() // 10**9).astype(np.int64)
            i = sec - t0s
            ok = (i >= 0) & (i < len(grid))
            cnt = np.bincount(i[ok], minlength=len(grid)).astype(float)
            sv = np.bincount(i[ok], weights=(d["size"].to_numpy() * d["aggr"].to_numpy())[ok], minlength=len(grid))
            books[nm] = (cnt, sv)
        # minute boundaries inside the window
        first = int(np.ceil(t0s / 60) * 60)
        for m0 in range(first + 60, secs[-1] - 60, 60):
            i0 = m0 - t0s
            if i0 - 60 < 0 or i0 + 60 > len(grid) or not np.isfinite(mid[[i0 - 60, i0]]).all():
                continue
            cd = np.sign(mid[i0 - 1] - mid[i0 - 60])
            nmin += 1
            for nm, (cnt, sv) in books.items():
                act[nm] += cnt[i0:i0 + 60] / max(cnt[i0:i0 + 60].mean(), 1e-9)
                if cd:
                    for k in range(12):
                        chase[nm][k].append(cd * sv[i0 + 5 * k:i0 + 5 * k + 5].sum())
        # C: his clicks
        cl = xe[(xe.utc >= a) & (xe.utc <= b)]
        for r in cl.itertuples():
            ic = int((pd.Timestamp(r.utc) - a).total_seconds())
            for nm, (cnt, sv) in books.items():
                if ic - 15 < 0 or ic + 30 > len(grid):
                    continue
                his_flow[nm]["pre"].append(int(r.s) * sv[ic - 15:ic].sum())
                his_flow[nm]["post"].append(int(r.s) * sv[ic:ic + 30].sum())
                for m in rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False):
                    j = ic + 60 * int(m)
                    if 15 <= j <= len(grid) - 30:
                        his_flow[nm]["cpre"].append(int(r.s) * sv[j - 15:j].sum())
                        his_flow[nm]["cpost"].append(int(r.s) * sv[j:j + 30].sum())
    pr(f"backtest/his_minute_rhythm.py - CME windows: {nmin} whole minutes; Exness: {len(ticks())} tick days")
    pr("\nA. ACTIVITY BY SECOND AFTER THE 1-MINUTE CLOSE (trades per second / the minute's mean; 1.00 = average)")
    pr(f"   {'seconds':>9}{'NQ':>7}{'MNQ':>7}{'Exness':>8}")
    TK = ticks()
    ex_act = np.zeros(60)
    ex_ch = [[] for _ in range(12)]
    for d, v in TK.items():
        ts, mid = v[0], v[1]
        sec = np.floor(ts).astype(np.int64)
        cnt = np.bincount(sec, minlength=36060).astype(float)[:36060]
        g = mid[np.clip(np.searchsorted(ts, np.arange(36060), "right") - 1, 0, None)]
        for m0 in range(60, 36000 - 60, 60):
            c = cnt[m0:m0 + 60]
            if c.sum() < 30:
                continue
            ex_act += c / c.mean()
            cd = np.sign(g[m0 - 1] - g[m0 - 60])
            if cd:
                for k in range(12):
                    ex_ch[k].append(cd * (g[m0 + 5 * k + 4] - g[m0 + 5 * k - 1]))
    ex_act /= max(sum(1 for _ in ex_ch[0]), 1)
    A_nq, A_mnq = act["NQ"] / nmin, act["MNQ"] / nmin
    ex_act = ex_act / ex_act.mean()
    for a_, b_ in ((0, 5), (5, 10), (10, 15), (15, 20), (20, 25), (25, 30), (30, 40), (40, 50), (50, 60)):
        pr(f"   {f'{a_}-{b_}':>9}{A_nq[a_:b_].mean():>7.2f}{A_mnq[a_:b_].mean():>7.2f}{ex_act[a_:b_].mean():>8.2f}")
    pr("\nB. CHASE: flow / move in the direction of the candle that just closed, per 5-s bin after the close")
    pr(f"   {'bin s':>7}{'MNQ signed lots':>17}{'t':>6}{'NQ signed lots':>16}{'t':>6}{'Exness pts':>12}{'t':>6}")
    for k in range(8):
        row = f"   {f'{5 * k}-{5 * k + 5}':>7}"
        for nm in ("MNQ", "NQ"):
            x = np.array(chase[nm][k])
            row += f"{x.mean():>17.2f}{x.mean() / (x.std() / np.sqrt(len(x))):>6.1f}" if nm == "MNQ" else f"{x.mean():>16.2f}{x.mean() / (x.std() / np.sqrt(len(x))):>6.1f}"
        e = np.array(ex_ch[k])
        row += f"{e.mean():>+12.3f}{e.mean() / (e.std() / np.sqrt(len(e))):>6.1f}"
        pr(row)
    pr("\nC. AGGRESSIVE FLOW HIS WAY around his clicks vs same-second moments (signed lots)")
    for nm in ("MNQ", "NQ"):
        f = his_flow[nm]
        for w, c in (("pre", "cpre"), ("post", "cpost")):
            h, cc = np.array(f[w]), np.array(f[c])
            rk = np.mean([(cc < x).mean() + 0.5 * (cc == x).mean() for x in h])
            pr(f"   {nm:<4} {'15 s before' if w == 'pre' else '30 s after':<12} his {h.mean():+8.1f} (n {len(h)})  controls {cc.mean():+8.1f}"
               f"  rank {rk:.2f}  p {stats.mannwhitneyu(h, cc).pvalue:.3f}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
