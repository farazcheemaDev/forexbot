"""IS HE AHEAD OF THE WIRE? Public headline reposts in the seconds AFTER his clicks (2026-12-16)

THE USER (2026-12-16): "news does play a major role, if it is a Bloomberg terminal or whatever, it shapes him". s49 (his_headlines.py)
only counted headlines BEFORE his clicks. A terminal reader sees a headline seconds BEFORE the public channels repost it, so if he
trades the terminal, the reposts on FinancialJuice / WalterBloomberg / breakingmarketnews / marketfeed should land in the 0-120 s AFTER
his click far more often than after same-sitting control moments, and the move after his click (which starts in his second, s106) should
be a headline move.
DATA     the cached windows of his_headlines.py (his 48 NASDAQ clicks 2026-01-02..10-08 and the same sittings, +-20 min).
CONTROL  same-sitting moments every 30 s, >= 60 s from any click; also matched to his minute-of-the-hour mix (s49's lesson: he trades
         minutes :00-:04, when scheduled posts land).
UNIT     click and SITTING (clicks within 30 min).
REGISTERED (2026-12-16, before the run)  A1 every channel under 1.5x the minute-matched control in 0-30 s and 0-60 s after (75%)
RESULT (2026-12-16, logs/his_headlines_after.txt) - A1 RIGHT. After his 48 clicks a repost lands no more often than after control moments:
  any channel 10 s 0.87x, 30 s 0.88x, 60 s 0.81x, 120 s 0.94x (minute-matched); FinancialJuice / breakingmarketnews 0.48-0.86x; only
  WalterBloomberg 10 s reads 2.37x (2 clicks, p 0.21). 28 of 48 clicks have NO headline on any channel in the 60 s after; by sitting 16
  of 32 within 60 s. The move that starts in his second is market-wide (s106), and a headline big enough to move NASDAQ 7 points is
  reposted by these channels within seconds - so he is not trading terminal headlines in general. ONE exception: 2026-02-20 10:02:15 NY,
  his SELL (+$95) came 3 s before WalterBloomberg's 'SUPREME COURT ISSUES RULING' on the tariffs (rulings are released at 10:00 NY on
  decision days - a scheduled, watchable event), like 14 Dec's live CNBC interview: he sometimes trades live scheduled events.
ALL 70 CLICKS (2026-12-16, HIS_ALL70=1 -> logs/his_headlines_after_all70.txt; Oct-Dec windows fetched read-only through the VM:
  FinancialJuice + marketfeed only - WalterBloomberg and breakingmarketnews no longer serve public previews): any channel 10 s 0.64x,
  30 s 0.88x, 60 s 0.81x, 120 s 0.92x; 43 of 70 clicks have no headline in the 60 s after; by sitting 21 of 38 within 60 s.
  CORRECTION to the 14 Dec reading: FinancialJuice quoted Musalem every ~30 s from 13:25 to 13:30 UTC and never after - the CNBC
  interview ENDED about 08:30 New York; his 9 trades were 08:44-08:58, 14-28 minutes AFTER it, with no headline after 8 of 9. He was
  not trading the remarks. 9 Dec: USTR Greer's CNBC interview ended 18:30:16 UTC; his clicks 18:30:02 and 18:32:04 came at its end,
  after the remarks (18:25-18:29). Only 2026-02-20 (Supreme Court ruling, 3 s ahead of the wire) remains a live-event trade.
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from backtest.his_headlines import CACHE, CHANNELS, clicks, binom_p

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / ("his_headlines_after_all70.txt" if __import__("os").environ.get("HIS_ALL70") == "1" else "his_headlines_after.txt")


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    import os
    if os.environ.get("HIS_ALL70") == "1":                # all 70 clicks (his_decompose.trades) + the Oct-Dec headline windows
        from backtest.his_decompose import trades
        X = trades()
        X["utc"] = pd.to_datetime(X.utc).astype("datetime64[ns]")
        X = X[X.utc >= "2026-01-01"].sort_values("utc").reset_index(drop=True)
        C = pd.DataFrame(dict(utc=X.utc, side=np.where(X.s > 0, "BUY", "SELL"), net=X.banked))
        H = pd.concat([pd.read_json(CACHE / f, lines=True) for f in ("headlines.jsonl", "headlines_new.jsonl")])
        H = H.drop_duplicates(["ch", "id"])
    else:
        C = clicks()
        C = C[C.kind == "NASDAQ"].reset_index(drop=True)
        H = pd.read_json(CACHE / "headlines.jsonl", lines=True)
    clk = (C.utc.astype("int64") // 10**9).to_numpy()
    sit = np.r_[0, np.cumsum(np.diff(clk) > 1800)]
    ctrl = np.unique([t + o for t in clk for o in range(-1200, 1201, 30) if np.min(np.abs(clk - (t + o))) >= 60])
    moh = lambda x: (x // 60) % 60
    rng = np.random.default_rng(0)
    pool = {m: ctrl[moh(ctrl) == m] for m in range(60)}
    pr(f"backtest/his_headlines_after.py - {len(clk)} NASDAQ clicks in {sit.max() + 1} sittings; {len(ctrl)} same-sitting control moments;"
       f" headlines {len(H)}")
    pr("share with >= 1 headline in the window AFTER the moment (his vs control; minute-matched control in brackets)")
    for ch in CHANNELS + ["any"]:
        hts = np.sort(H.ts.to_numpy() if ch == "any" else H[H.ch == ch].ts.to_numpy())
        row = f"  {ch:20}"
        for w in (10, 30, 60, 120):
            has = lambda xs: (np.searchsorted(hts, xs + w, "right") - np.searchsorted(hts, xs, "left")) > 0
            sc, so = has(clk), has(ctrl)
            mm = np.mean([has(pool[m]).mean() if len(pool[m]) else so.mean() for m in moh(clk)])
            p0 = max(mm, 1e-6)
            row += f" | {w:3d}s {sc.mean():5.1%} vs {so.mean():5.1%} [{mm:5.1%}] {sc.mean() / p0:4.2f}x p {binom_p(int(sc.sum()), len(sc), p0):.3f}"
            if ch == "any" and w in (30, 60):
                ss = pd.Series(sc).groupby(sit).any()
                out.append(f"   _sit {w}s sittings {int(ss.sum())}/{len(ss)}")
        pr(row)
    pr("\nHEADLINES IN THE 60 s AFTER EACH CLICK (side, $, seconds after, channel: text)")
    for r, t in zip(C.itertuples(), clk):
        h = H[(H.ts >= t) & (H.ts <= t + 60)].sort_values("ts")
        pr(f"  {r.utc:%Y-%m-%d %H:%M:%S} UTC {r.side:4} {r.net:+8.2f}" + ("" if len(h) else "   (none)"))
        for x in h.itertuples():
            pr(f"      +{x.ts - t:3.0f}s {x.ch[:12]:12} {x.text[:110]}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
