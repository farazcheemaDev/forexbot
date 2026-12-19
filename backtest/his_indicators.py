"""s174 - INDICATORS at his clicks (RSI, MACD, Stochastic, Bollinger, EMAs, CCI, ROC), 1 / 5 / 15 min, taken vs skipped (2026-12-12)

THE USER (2026-12-12): "compare indicators like rsi macd at his clicks too". s30 (his_ta.py) read EMA / RSI / Stochastic / MACD / Bollinger
with the OLD clock (winter clicks an hour off, s35); s? his_rsi_long.py redid RSI only (45 clicks, 0 of 42 cells). This redoes them all on
the 60 corrected clicks, the same three checks as s173.
INDICATORS  from Exness USTECm 1-minute bars (mt5_1m, mid closes), resampled to 5 / 15 minutes; read on the LAST CLOSED candle before the
  moment (open + tf <= moment). Lined up to the side s (positive = his way):
  rsi14   s x (RSI(14) - 50)        rsi2    s x (RSI(2) - 50)       macd    s x MACD(12,26,9) histogram / ATR(14)
  stoch   s x (%K(14, 3) - 50)      bb      s x (%B(20, 2) - 0.5)   ema     s x (EMA9 - EMA21) / ATR(14)
  ema50   s x (close - EMA50) / ATR cci     s x CCI(20)              roc     s x (close - close 10 back) / ATR(14)
CLICKS / CONTROLS / RACE  as s173 (61 clicks, same sittings 2-20 min away, same second of the minute; +-7 race on the tick mid, 600 s).
TESTS
  A  rank of each click's value among its own sitting's controls (his side); mean rank, Wilcoxon vs 0.5, Holm over 27.
  B  taken vs skipped: the same sittings' moments (both sides) in the top / bottom third of each indicator (thirds from all days): race.
  C  all days: every 37-s moment of the Exness tick days (his sittings out), top / bottom third as a rule, both halves of the days.
REGISTERED (2026-12-12, before the run)
  I1 no indicator separates his clicks from the same sittings' moments at Holm p < 0.05                            (75%)
  I2 every top / bottom-third cell of the skipped moments (n >= 30) wins 45-55%                                     (80%)
  I3 every top / bottom-third cell on all days wins 47-53% on both halves                                           (85%)
RESULT (2026-12-12, logs/his_indicators.txt) - NO INDICATOR. I1, I2, I3 right.
  A: 27 indicator readings on 61 corrected clicks vs 2,222 same-sitting moments: smallest Holm 0.17. The leans all point one way: the
  5-MINUTE readings are LESS stretched his way at his clicks (EMA50 distance and RSI(14) rank 0.41, Bollinger 0.43, CCI 0.44, RSI(2)
  0.41, ROC 0.42; raw p 0.006-0.03) - he joins when the 5-minute chart is not yet extended (matches s173: fewer three-5-min runs).
  B: his clicks win 85-100% in every top / bottom third; the same thirds skipped in the same sittings 46-54%. C: on 221 days (322,962
  moment-sides) every third wins 49.0-51.0% on both halves (including RSI overbought / oversold, MACD, Stochastic, Bollinger, EMA cross).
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
from backtest.his_chart_compare import pull
from backtest.his_momentum_taken import holm
from backtest.his_candle_patterns import race

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_indicators.txt"
TFS = (1, 5, 15)
IND = ["rsi14", "rsi2", "macd", "stoch", "bb", "ema", "ema50", "cci", "roc"]


def rsi(c, n):
    d = np.diff(c, prepend=c[0])
    up = pd.Series(np.clip(d, 0, None)).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
    dn = pd.Series(np.clip(-d, 0, None)).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
    return 100 - 100 / (1 + up / np.where(dn > 0, dn, 1e-12))


def table(tf):
    d = M1.load("USTECm")[["t", "o", "h", "l", "c"]].copy()
    d["k"] = d.t // (tf * 60000) * tf * 60000
    b = d.groupby("k").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last")).reset_index()
    c, h, l = b.c.to_numpy(), b.h.to_numpy(), b.l.to_numpy()
    ema = lambda x, n: pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()
    pc = np.r_[c[0], c[:-1]]
    atr = pd.Series(np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
    macd = ema(c, 12) - ema(c, 26)
    hist = macd - ema(macd, 9)
    hh, ll = pd.Series(h).rolling(14).max().to_numpy(), pd.Series(l).rolling(14).min().to_numpy()
    k = pd.Series(100 * (c - ll) / np.where(hh > ll, hh - ll, np.nan)).rolling(3).mean().to_numpy()
    m20, s20 = pd.Series(c).rolling(20).mean().to_numpy(), pd.Series(c).rolling(20).std().to_numpy()
    tp = (h + l + c) / 3
    tpm = pd.Series(tp).rolling(20).mean()
    md = pd.Series(tp).rolling(20).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
    out = pd.DataFrame(dict(open_ms=b.k.to_numpy(), rsi14=rsi(c, 14) - 50, rsi2=rsi(c, 2) - 50, macd=hist / atr,
                            stoch=k - 50, bb=(c - m20) / np.where(s20 > 0, 4 * s20, np.nan), ema=(ema(c, 9) - ema(c, 21)) / atr,
                            ema50=(c - ema(c, 50)) / atr, cci=((tp - tpm) / (0.015 * md)).to_numpy(),
                            roc=(c - np.r_[np.full(10, np.nan), c[:-10]]) / atr))
    out.iloc[:60, 1:] = np.nan
    return out


class Ind:
    def __init__(self):
        self.T = {tf: table(tf) for tf in TFS}

    def at(self, ts_s, s):
        """aligned indicator dict at UTC epoch second ts_s."""
        f = {}
        for tf, D in self.T.items():
            i = np.searchsorted(D.open_ms.to_numpy(), (ts_s - tf * 60) * 1000, "right") - 1
            if i < 0:
                return None
            row = D.iloc[i]
            for n in IND:
                f[f"{n}_{tf}m"] = s * row[n]
        return f


def main():
    import MetaTrader5 as mt5
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    I = Ind()
    cols = [f"{n}_{tf}m" for tf in TFS for n in IND]
    X = trades().sort_values("utc", kind="stable").reset_index(drop=True)
    assert mt5.initialize(), mt5.last_error()
    his, ctl_his, ctl_any = [], [], []
    try:
        for d, G in X.groupby(X.utc.dt.date):
            cl = [(pd.Timestamp(r.utc), int(r.s)) for r in G.itertuples()]
            for ci, (utc, s) in enumerate(cl):
                p = pull(mt5, utc, pre=1400, post=2000)
                if p is None:
                    continue
                sec, g = p
                z = int(np.searchsorted(sec, 0))
                t0 = int(utc.timestamp())
                f = I.at(t0, s)
                if f is None:
                    continue
                f.update(race=race(g, z, s), click=f"{d}_{ci}")
                his.append(f)
                for k in list(range(-20, -1)) + list(range(2, 21)):
                    tc = utc + pd.Timedelta(seconds=60 * k)
                    if min(abs((tc - u).total_seconds()) for u, _ in cl) < 60:
                        continue
                    fh = I.at(t0 + 60 * k, s)
                    if fh is not None:
                        fh["click"] = f"{d}_{ci}"
                        ctl_his.append(fh)
                    for ss in (1, -1):
                        fa = I.at(t0 + 60 * k, ss)
                        if fa is not None:
                            fa.update(race=race(g, z + 60 * k, ss), key=(t0 + 60 * k, ss))
                            ctl_any.append(fa)
    finally:
        mt5.shutdown()
    H, CH = pd.DataFrame(his), pd.DataFrame(ctl_his)
    CA = pd.DataFrame(ctl_any).drop_duplicates(subset=["key"])
    pr(f"backtest/his_indicators.py - his clicks {len(H)} (race won {H.race.mean() * 100:.0f}%), controls for his side {len(CH)}, "
       f"skipped moments (both sides) {len(CA)}")
    res = []
    for c in cols:
        rk = []
        for r in H.itertuples():
            v = getattr(r, c)
            cc = CH[CH.click == r.click][c].dropna().to_numpy()
            if np.isfinite(v) and len(cc) >= 5:
                rk.append(((cc < v).sum() + 0.5 * (cc == v).sum()) / len(cc))
        rk = np.array(rk)
        p = stats.wilcoxon(rk - 0.5).pvalue if len(rk) >= 10 else 1.0
        res.append((c, rk.mean(), len(rk), p, np.nanmedian(H[c]), np.nanmedian(CH[c])))
    hb = holm(np.array([r[3] for r in res]))
    pr("\nA  RANK of his click's value among the same sitting's moments, for his side (> 0.5 = more his way at his click); sorted by p")
    for (c, m, n, p, mh, mc), h in sorted(zip(res, hb), key=lambda x: x[0][3])[:12]:
        pr(f"  {c:<10} rank {m:.2f} (n {n})  p {p:.3f}  Holm {h:.3f}   median his {mh:+.2f}  others {mc:+.2f}")
    TK = ticks()
    import backtest.his_rule_search as R
    Mm, _ = pd.read_pickle(R.CACHE)
    key = {str(d)[:10]: d for d in TK}
    days = sorted(d for d in Mm.day.unique() if d in key)
    half = set(days[: len(days) // 2])
    rows = []
    for day, G in Mm.groupby("day"):
        if day not in key:
            continue
        g = grid(TK[key[day]][0], TK[key[day]][1])
        o = int(pd.Timestamp(day + " 09:30", tz="America/New_York").tz_convert("UTC").timestamp())
        for t in G.t.to_numpy():
            t = int(t)
            for ss in (1, -1):
                r_ = race(g, t, ss)
                if r_ != r_:
                    continue
                f = I.at(o + t, ss)
                if f is None:
                    continue
                f.update(race=r_, h1=day in half)
                rows.append(f)
    AD = pd.DataFrame(rows)
    pr(f"\nB / C  RACE WIN in the TOP third (indicator most his way) and BOTTOM third (most against), thirds from all days "
       f"({len(AD)} moment-sides, base {AD.race.mean() * 100:.1f}%)")
    pr(f"  {'indicator':<10} {'third':<6} {'his n':>5} {'his':>5} {'skipped n':>9} {'skipped':>8} {'all 1st':>8} {'all 2nd':>8}")
    ok2 = ok3 = True
    for c in cols:
        lo, hi = AD[c].quantile([1 / 3, 2 / 3])
        for lab, sel in (("top", lambda Z: Z[c] >= hi), ("bottom", lambda Z: Z[c] <= lo)):
            hs, sk, A = H[sel(H)].race.dropna(), CA[sel(CA)].race.dropna(), AD[sel(AD)]
            a1, a2 = A[A.h1].race.mean(), A[~A.h1].race.mean()
            if len(sk) >= 30:
                ok2 &= 0.45 <= sk.mean() <= 0.55
            ok3 &= 0.47 <= a1 <= 0.53 and 0.47 <= a2 <= 0.53
            pr(f"  {c:<10} {lab:<6} {len(hs):5d} {hs.mean() * 100 if len(hs) else float('nan'):4.0f}% {len(sk):9d} "
               f"{sk.mean() * 100:7.1f}% {a1 * 100:7.1f}% {a2 * 100:7.1f}%")
    pr("\n  PREDICTIONS")
    pr(f"   I1 no indicator at Holm < 0.05 -> {'RIGHT' if (hb >= 0.05).all() else 'WRONG'}")
    pr(f"   I2 skipped thirds 45-55% -> {'RIGHT' if ok2 else 'WRONG'}")
    pr(f"   I3 all-days thirds 47-53% both halves -> {'RIGHT' if ok3 else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
