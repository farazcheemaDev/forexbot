"""s133 - THE 4-HOUR AND THE 1-MINUTE CHART TOGETHER at every one of his trades (2026-12-11)

THE USER (2026-12-11): "test only the charts' momentum, especially the 4-hour one and the 1-minute, the day he took trades and the day
before, and when he was taking trades; then find the connection between both charts - every support and resistance, the momentum, how
NASDAQ was moving, each and everything."

DATA  Exness USTECm 1-minute MID bars 2026-01..12 (mt5_1m; his broker's price = this + a constant, s54), his 59 NASDAQ trades
  (46 statement + 13 later, both accounts, clocks checked by basis), Exness ticks for the +-7 race. Only minutes CLOSED before the
  decision are used, plus the forming 4h candle built from them. 4h candles start on his app's clock (UTC+3: bins at 01/05/09/13/17/21
  UTC). The Globex day starts 18:00 New York; "yesterday" = the previous Globex day.
READINGS (each gives a call: +1 buy, -1 sell, 0 none)
  4H   A1 trend (close vs EMA20)  A2 EMA20 slope (3 bars)  A3 last closed candle colour  A4 forming candle so far  A5 RSI14 vs 50
       A6 nearest 4h swing level (nearer high -> sell, nearer low -> buy)  A7 4h structure break (beyond the latest swing high -> buy,
       below the latest swing low -> sell)
  DAY  D1 price vs yesterday's close  D2 yesterday's candle colour  D3 inside yesterday's range: nearer its high -> sell, nearer its
       low -> buy  D4 beyond yesterday's high -> buy, below its low -> sell  D5 today so far (price vs today's open)
  1M   B1 15-min momentum  B2 60-min momentum  B3 EMA9 vs EMA21  B4 RSI14 vs 50  B5 RSI extreme fade (>70 sell, <30 buy)
       B6 price vs session VWAP (tick-volume weighted)  B7 nearest 1m swing level in the last 2 h (fade)  B8 1m structure break
  LINK C1 4h trend + 1m pullback against it -> trade the 4h way (buy the dip)  C2 4h trend + 1m with it -> trade both ways' side
       C3 price within 0.25 x 4h ATR of a 4h level (swing or yesterday's high / low) and the 1m moving INTO it -> fade
       C4 the 1m crossed a 4h level in the last 15 min and is beyond it -> follow the break
       C5 forming 4h candle and 1m 15-min agree -> that side   C6 they disagree -> the forming 4h candle's side (dip in the 4h candle)
TEST  each reading's agreement with his side at his clicks vs the same at control moments in the same sitting (whole minutes
  +-2..20 away, same second; 20 a click); binomial against the control rate; Holm over all readings. As rules: every call at the
  control moments, the +-7 race on the tick mid. Also the 4h trend x 1m 15-min table: where his trades sit, his buys / sells, his
  race wins, and the rule's buy race in each cell at the controls.
OUTPUT  logs/his_chart_link.txt (tests + one detailed sheet per trade: every level with its price and distance), logs/his_chart_link_
  trades.csv, and logs/his_chart_link/page_XX.png (each trade: 4h chart of 12 days with EMA20 and swing levels, the day before and the
  day's 1-minute chart around the entry with VWAP, yesterday's high / low / close and the 1m levels).

REGISTERED BEFORE THE FIRST RUN (2026-12-11)
  P1 no reading agrees with his side above 65% with Holm < 0.05 (26 readings)                                         (85%)
  P2 as rules every reading wins the +-7 race 46-54%                                                                  (85%)
  P3 in the 4h x 1m table no cell holds more than 40% of his trades, and his race wins do not differ by cell (Fisher p > 0.05)  (75%)
  P4 C1 (buy the dip in the 4h trend) agrees with him 45-65%                                                         (65%)

RESULT (2026-12-11, logs/his_chart_link.txt, 57 of 59 trades, 1,140 same-sitting controls)
  P1 RIGHT: no reading agrees with his side beyond the controls (his 30-64% vs controls 40-59%, smallest p 0.19, Holm 1.00).
  P2 WRONG: the break-following readings win 56-57% as rules at the control moments (A7 4h structure break 57.3% of 415, D1 vs
     yesterday's close 57.0% of 920, D4 56.0%, B8 56.5%, C4 56.8%) - inside HIS sittings only (about 49 days, clustered); not
     checked on ordinary days.
  P3 RIGHT, narrowly: no cell holds over 30% of his trades; his race wins by cell differ at Fisher p 0.083 only - POST HOC the one
     pattern: when the 4h trend and the 1m 15-min move DISAGREE he won 27 of 29 races (93%; his side at control moments there
     56%), when they AGREE 12 of 17 (71%; controls 51%). It is not his side: in "4h up, 1m down" he sold 11 and bought 6 and won
     15 of 15. A lead for his next trades, not a finding.
  P4 WRONG by 4 points: C1 (buy the dip in the 4h trend) agrees with him 41% (controls 42%).
  How he sits between the charts: of 57 trades, both charts agreed and he went WITH them 13, AGAINST them 12; when they split
  he went with the 1m 19 times, with the 4h 13 times.

    python -m backtest.his_chart_link [--no-pages]
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from backtest.his_decompose import trades, ticks, mid_path, race, holm

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_chart_link.txt"
CSV = ROOT / "logs" / "his_chart_link_trades.csv"
PAGES = ROOT / "logs" / "his_chart_link"
K4 = 1                                   # 4h bins start at 01/05/09/... UTC (UTC+3 app clock)
NAMES = {"A1": "4h trend (close vs EMA20)", "A2": "4h EMA20 slope", "A3": "4h last candle colour", "A4": "4h forming candle so far",
         "A5": "4h RSI vs 50", "A6": "4h nearest swing level (fade)", "A7": "4h structure break",
         "D1": "vs yesterday's close", "D2": "yesterday's candle colour", "D3": "yesterday's high/low (fade)",
         "D4": "beyond yesterday's high/low", "D5": "today so far",
         "B1": "1m 15-min momentum", "B2": "1m 60-min momentum", "B3": "1m EMA9 vs EMA21", "B4": "1m RSI vs 50",
         "B5": "1m RSI extreme (fade)", "B6": "1m vs VWAP", "B7": "1m nearest swing level (fade)", "B8": "1m structure break",
         "C1": "4h trend + 1m pullback -> 4h way", "C2": "4h trend + 1m with it", "C3": "at a 4h level, 1m into it -> fade",
         "C4": "1m broke a 4h level -> follow", "C5": "forming 4h + 1m agree", "C6": "forming 4h vs 1m -> 4h way"}
sg = lambda x: int(np.sign(x)) if np.isfinite(x) else 0


def rsi(c, n=14):
    d = np.diff(c, prepend=c[0])
    up = pd.Series(np.clip(d, 0, None)).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
    dn = pd.Series(np.clip(-d, 0, None)).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
    return 100 - 100 / (1 + up / np.where(dn == 0, 1e-12, dn))


class Charts:
    def __init__(self):
        import backtest.mt5_1m as M
        d = pd.read_parquet(M.OUT / "USTECm.parquet").sort_values("t")
        self.mt = (d.t.to_numpy() // 1000).astype(np.int64)
        self.O, self.H, self.L, self.C = (d[x].to_numpy(float) for x in "ohlc")
        self.V = d.v.to_numpy(float)
        self.e9 = pd.Series(self.C).ewm(span=9, adjust=False).mean().to_numpy()
        self.e21 = pd.Series(self.C).ewm(span=21, adjust=False).mean().to_numpy()
        self.r1 = rsi(self.C)
        ny = pd.to_datetime(self.mt, unit="s", utc=True).tz_convert("America/New_York")
        gday = (ny + pd.Timedelta(hours=6)).normalize().tz_localize(None)     # Globex day: 18:00 NY rolls to the next date
        self.gday = gday.to_numpy()
        # 4h bars on the app's clock
        st = (self.mt - K4 * 3600) // 14400 * 14400 + K4 * 3600
        self.mst = st
        b = pd.DataFrame({"st": st, "o": self.O, "h": self.H, "l": self.L, "c": self.C}).groupby("st").agg(
            o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"))
        self.bst = b.index.to_numpy()
        self.bo, self.bh, self.bl, self.bc = (b[x].to_numpy(float) for x in "ohlc")
        self.bema = pd.Series(self.bc).ewm(span=20, adjust=False).mean().to_numpy()
        self.brsi = rsi(self.bc)
        tr = np.maximum(self.bh - self.bl, np.maximum(abs(self.bh - np.roll(self.bc, 1)), abs(self.bl - np.roll(self.bc, 1))))
        self.batr = pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
        n = len(self.bc)
        self.bfh, self.bfl = np.zeros(n, bool), np.zeros(n, bool)
        for i in range(2, n - 2):
            self.bfh[i] = self.bh[i] > max(self.bh[i - 2], self.bh[i - 1], self.bh[i + 1], self.bh[i + 2])
            self.bfl[i] = self.bl[i] < min(self.bl[i - 2], self.bl[i - 1], self.bl[i + 1], self.bl[i + 2])
        # daily (Globex day) table
        dd = pd.DataFrame({"g": self.gday, "o": self.O, "h": self.H, "l": self.L, "c": self.C}).groupby("g").agg(
            o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"))
        self.days = dd

    def at(self, T: int):
        """Every reading at unix second T (closed minutes only). Returns (calls dict, values dict) or None."""
        i = int(np.searchsorted(self.mt, T - 60, "right") - 1)
        if i < 130 or T - (self.mt[i] + 60) > 180:
            return None
        p = self.C[i]
        cs = (T - K4 * 3600) // 14400 * 14400 + K4 * 3600
        J = int(np.searchsorted(self.bst, cs) - 1)                     # last CLOSED 4h bar
        if J < 25 or self.bst[J] + 14400 > T:
            return None
        f0 = int(np.searchsorted(self.mt, cs))
        fo = self.O[f0] if f0 <= i else p
        g = self.gday[i]
        k = self.days.index.get_indexer([g])[0]
        if k < 1:
            return None
        yd, td = self.days.iloc[k - 1], self.days.iloc[k]
        t0 = int(np.searchsorted(self.gday[: i + 1], g, "left"))
        tod_o = self.O[t0]
        v = {}
        c = {}
        # ---- 4h
        c["A1"] = sg(self.bc[J] - self.bema[J]); v["4h_ema20"] = self.bema[J]; v["4h_close"] = self.bc[J]
        c["A2"] = sg(self.bema[J] - self.bema[J - 3])
        c["A3"] = sg(self.bc[J] - self.bo[J])
        c["A4"] = sg(p - fo); v["4h_forming_open"] = fo
        c["A5"] = sg(self.brsi[J] - 50); v["4h_rsi"] = self.brsi[J]
        atr4 = self.batr[J]; v["4h_atr"] = atr4
        conf = np.arange(max(0, J - 60), J - 1)
        hs = self.bh[conf][self.bfh[conf]]; ls = self.bl[conf][self.bfl[conf]]
        above, below = hs[hs > p], ls[ls < p]
        v["4h_res"] = above.min() if len(above) else np.nan
        v["4h_sup"] = below.max() if len(below) else np.nan
        c["A6"] = (-1 if (v["4h_res"] - p) < (p - v["4h_sup"]) else 1) if len(above) and len(below) else 0
        lh = self.bh[conf][self.bfh[conf]]; ll = self.bl[conf][self.bfl[conf]]
        v["4h_last_swing_high"] = lh[-1] if len(lh) else np.nan
        v["4h_last_swing_low"] = ll[-1] if len(ll) else np.nan
        c["A7"] = 1 if p > v["4h_last_swing_high"] else (-1 if p < v["4h_last_swing_low"] else 0)
        # ---- day
        v.update(y_open=yd.o, y_high=yd.h, y_low=yd.l, y_close=yd.c, today_open=tod_o)
        c["D1"] = sg(p - yd.c)
        c["D2"] = sg(yd.c - yd.o)
        c["D3"] = (-1 if (yd.h - p) < (p - yd.l) else 1) if yd.l < p < yd.h else 0
        c["D4"] = 1 if p > yd.h else (-1 if p < yd.l else 0)
        c["D5"] = sg(p - tod_o)
        # ---- 1m
        c["B1"] = sg(p - self.C[i - 15]); v["1m_mom15"] = p - self.C[i - 15]
        c["B2"] = sg(p - self.C[i - 60]); v["1m_mom60"] = p - self.C[i - 60]
        c["B3"] = sg(self.e9[i] - self.e21[i])
        c["B4"] = sg(self.r1[i] - 50); v["1m_rsi"] = self.r1[i]
        c["B5"] = -1 if self.r1[i] > 70 else (1 if self.r1[i] < 30 else 0)
        w = self.V[t0:i + 1]; tp = (self.H[t0:i + 1] + self.L[t0:i + 1] + self.C[t0:i + 1]) / 3
        vw = np.sum(w * tp) / np.sum(w) if np.sum(w) > 0 else np.nan
        v["vwap"] = vw
        c["B6"] = sg(p - vw)
        a = max(0, i - 120)
        mh, ml = [], []
        for j in range(a + 3, i - 2):
            if self.H[j] > self.H[j - 3:j].max() and self.H[j] > self.H[j + 1:j + 4].max():
                mh.append(self.H[j])
            if self.L[j] < self.L[j - 3:j].min() and self.L[j] < self.L[j + 1:j + 4].min():
                ml.append(self.L[j])
        mh, ml = np.array(mh), np.array(ml)
        ab, be = mh[mh > p], ml[ml < p]
        v["1m_res"] = ab.min() if len(ab) else np.nan
        v["1m_sup"] = be.max() if len(be) else np.nan
        c["B7"] = (-1 if (v["1m_res"] - p) < (p - v["1m_sup"]) else 1) if len(ab) and len(be) else 0
        c["B8"] = 1 if len(mh) and p > mh[-1] else (-1 if len(ml) and p < ml[-1] else 0)
        # ---- link
        c["C1"] = c["A1"] if c["A1"] and c["B1"] == -c["A1"] else 0
        c["C2"] = c["A1"] if c["A1"] and c["B1"] == c["A1"] else 0
        lv = np.array([x for x in (v["4h_res"], v["4h_sup"], yd.h, yd.l) if np.isfinite(x)])
        near = lv[np.abs(lv - p) <= 0.25 * atr4] if len(lv) else lv
        c["C3"] = 0
        for x in near:
            if (x > p and c["B1"] > 0) or (x < p and c["B1"] < 0):
                c["C3"] = -c["B1"]
        p15 = self.C[i - 15]
        c["C4"] = 0
        for x in lv:
            if p15 < x < p:
                c["C4"] = 1
            elif p < x < p15:
                c["C4"] = -1
        c["C5"] = c["A4"] if c["A4"] and c["A4"] == c["B1"] else 0
        c["C6"] = c["A4"] if c["A4"] and c["B1"] == -c["A4"] else 0
        v["price"] = p
        v["d_4h_res"] = v["4h_res"] - p; v["d_4h_sup"] = p - v["4h_sup"]
        v["d_y_high"] = yd.h - p; v["d_y_low"] = p - yd.l
        return c, v


def tick_race(C, day, T, s):
    vv = C.get(day)
    if vv is None:
        return np.nan
    t0 = int(pd.Timestamp(day).tz_localize("America/New_York").normalize().tz_convert("UTC").timestamp()) + 34200
    pth = mid_path(vv[0], vv[1], T - t0, s, 600)
    return np.nan if pth is None else race(*pth, 7)


def pages(X, ch):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    PAGES.mkdir(parents=True, exist_ok=True)
    rows = list(X.itertuples())
    for pg in range(0, len(rows), 4):
        fig, ax = plt.subplots(4, 2, figsize=(18, 20), gridspec_kw={"width_ratios": [1, 1.6]})
        for r_i, r in enumerate(rows[pg:pg + 4]):
            T = int(pd.Timestamp(r.utc).tz_localize("UTC").timestamp())
            a4, a1 = ax[r_i, 0], ax[r_i, 1]
            J = int(np.searchsorted(ch.bst, T) - 1)
            lo = max(0, J - 72)
            xs = np.arange(lo, J + 1)
            for j in xs:
                col = "#2a9d8f" if ch.bc[j] >= ch.bo[j] else "#e76f51"
                a4.plot([j, j], [ch.bl[j], ch.bh[j]], color=col, lw=0.8)
                a4.plot([j, j], [ch.bo[j], ch.bc[j]], color=col, lw=3)
            a4.plot(xs, ch.bema[xs], color="#264653", lw=1, label="EMA20")
            for j in xs[:-2]:
                if ch.bfh[j]:
                    a4.hlines(ch.bh[j], j, J + 1, color="#e76f51", lw=0.6, ls=":")
                if ch.bfl[j]:
                    a4.hlines(ch.bl[j], j, J + 1, color="#2a9d8f", lw=0.6, ls=":")
            a4.scatter([J], [r.price], marker="^" if r.s > 0 else "v", s=120, color="blue", zorder=5)
            a4.set_title(f"{pd.Timestamp(r.utc):%Y-%m-%d %H:%M:%S} UTC  4h (app clock) - {'BUY' if r.s > 0 else 'SELL'}"
                         f"  race +-7 {'WON' if r.won == 1 else ('LOST' if r.won == 0 else '?')}", fontsize=10)
            i = int(np.searchsorted(ch.mt, T - 60, "right") - 1)
            s0 = max(0, i - 240); s1 = min(len(ch.C), i + 30)
            xm = pd.to_datetime(ch.mt[s0:s1], unit="s")
            a1.plot(xm, ch.C[s0:s1], color="#333", lw=0.8)
            a1.fill_between(xm, ch.L[s0:s1], ch.H[s0:s1], color="#999", alpha=0.25)
            for nm, col in (("y_high", "#e76f51"), ("y_low", "#2a9d8f"), ("y_close", "#888"), ("h4_res", "#c0392b"),
                            ("h4_sup", "#16a085"), ("m1_res", "#f4a261"), ("m1_sup", "#76c893"), ("vwap", "#6a4c93")):
                val = getattr(r, nm)
                if np.isfinite(val):
                    a1.axhline(val, color=col, lw=0.9, ls="--" if nm.startswith(("y_", "h4")) else ":", label=nm)
            a1.axvline(pd.to_datetime(T, unit="s"), color="blue", lw=1)
            a1.set_ylim(ch.L[s0:s1].min() - 10, ch.H[s0:s1].max() + 10)
            a1.legend(fontsize=7, loc="upper left", ncol=4)
            a1.set_title(f"1m, 4 h before / 30 min after  |  4h {'up' if r.A1 > 0 else 'down'}-trend, 1m 15-min "
                         f"{r.m1_mom15:+.1f} pts, RSI1m {r.m1_rsi:.0f}", fontsize=10)
        fig.tight_layout()
        fig.savefig(PAGES / f"page_{pg // 4 + 1:02d}.png", dpi=70)
        plt.close(fig)


def main(argv):
    out = []
    pr = lambda *a: (print(*a), out.append(" ".join(str(x) for x in a)))
    rng = np.random.default_rng(133)
    X, TK, ch = trades(), ticks(), Charts()
    H, Cn, sheet = [], [], []
    for r in X.itertuples():
        T = int(pd.Timestamp(r.utc).tz_localize("UTC").timestamp())
        got = ch.at(T)
        if got is None:
            continue
        c, v = got
        won = tick_race(TK, r.d, T, r.s)
        H.append(dict(s=r.s, c=c, won=won))
        sheet.append(dict(utc=r.utc, d=r.d, s=r.s, won=won, banked=r.banked, acct=r.acct, **c, **v))
        for m in rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False):
            Tc = T + 60 * int(m)
            gc = ch.at(Tc)
            if gc is None:
                continue
            cc = gc[0]
            res = {}
            for key, q in cc.items():
                if q:
                    res[key] = tick_race(TK, r.d, Tc, q)
            Cn.append(dict(s=r.s, c=cc, res=res, a1=cc["A1"], b1=cc["B1"], buy=tick_race(TK, r.d, Tc, 1), his=tick_race(TK, r.d, Tc, r.s)))
    S = pd.DataFrame(sheet)
    S.to_csv(CSV, index=False)
    S = S.rename(columns=lambda k: k.replace("4h_", "h4_").replace("1m_", "m1_"))
    pr(f"backtest/his_chart_link.py - {len(H)} of {len(X)} trades with both charts; {len(Cn)} same-sitting control moments")
    pr("\nA. EACH READING vs HIS SIDE (calls only; control = the same side at nearby moments of the same sitting)")
    pr(f"   {'reading':<36}{'his side agrees':>18}{'controls':>10}{'p':>7}{'Holm':>6}  | rule at controls: +-7 race")
    ps, lines = [], []
    for key, nm in NAMES.items():
        hq = [h["c"][key] == h["s"] for h in H if h["c"][key]]
        cq = [x["c"][key] == x["s"] for x in Cn if x["c"][key]]
        cr = np.mean(cq) if cq else 0.5
        p = stats.binomtest(sum(hq), len(hq), min(max(cr, 1e-6), 1 - 1e-6)).pvalue if hq else 1.0
        ps.append(p)
        rr = np.array([x["res"].get(key, np.nan) for x in Cn if x["c"][key]], float)
        rr = rr[np.isfinite(rr)]
        lines.append(f"   {key} {nm:<33}{sum(hq):>5} of {len(hq):<3}={np.mean(hq) * 100 if hq else np.nan:4.0f}%"
                     f"{cr * 100:>8.0f}%{p:>8.3f}")
        lines[-1] += f"|{rr.mean() * 100 if len(rr) else np.nan:6.1f}% of {len(rr)}"
    for ln, a in zip(lines, holm(ps)):
        a_, b_ = ln.split("|")
        pr(a_ + f"{a:>6.2f}  |" + b_)
    pr("\nB. THE TWO CHARTS TOGETHER: 4h trend x 1m 15-min momentum")
    pr(f"   {'cell':<28}{'his trades':>11}{'buys':>6}{'sells':>6}{'his race won':>14}{'controls here':>15}{'buy race at controls':>22}{'his side at controls':>22}")
    tab = []
    for a1 in (1, -1):
        for b1 in (1, -1):
            hh = [h for h in H if h["c"]["A1"] == a1 and h["c"]["B1"] == b1]
            cc = [x for x in Cn if x["a1"] == a1 and x["b1"] == b1]
            w = [h["won"] for h in hh if np.isfinite(h["won"])]
            br = np.array([x["buy"] for x in cc], float); br = br[np.isfinite(br)]
            hs_ = np.array([x["his"] for x in cc], float); hs_ = hs_[np.isfinite(hs_)]
            nm = f"4h {'UP' if a1 > 0 else 'DOWN'}, 1m {'up' if b1 > 0 else 'down'}"
            pr(f"   {nm:<28}{len(hh):>11}{sum(h['s'] > 0 for h in hh):>6}{sum(h['s'] < 0 for h in hh):>6}"
               f"{(f'{sum(w)}/{len(w)}'):>14}{len(cc) / max(len(Cn), 1) * 100:>14.0f}%{br.mean() * 100 if len(br) else np.nan:>21.1f}%{hs_.mean() * 100 if len(hs_) else np.nan:>21.1f}%")
            tab.append([sum(w), len(w) - sum(w), a1 == b1, hs_.sum(), len(hs_) - hs_.sum()])
    tab = np.array(tab, float)
    ag, dg = tab[tab[:, 2] == 1], tab[tab[:, 2] == 0]
    A, D = ag[:, :2].sum(0), dg[:, :2].sum(0)
    pr(f"   charts AGREE: his race {A[0]:.0f}/{A.sum():.0f}; charts DISAGREE: {D[0]:.0f}/{D.sum():.0f}; Fisher p {stats.fisher_exact([A, D])[1]:.3f}")
    Ac, Dc = ag[:, 3:5].sum(0), dg[:, 3:5].sum(0)
    pr(f"   his side at control moments: AGREE {Ac[0] / Ac.sum() * 100:.1f}% of {Ac.sum():.0f}, DISAGREE {Dc[0] / Dc.sum() * 100:.1f}% of {Dc.sum():.0f}")
    pr("\nC. HIS SIDE vs THE TWO CHARTS (does he go with the 4h, with the 1m, or against?)")
    for a, b, nm in (("A1", "B1", "4h trend vs 1m 15-min"), ("A4", "B1", "forming 4h vs 1m 15-min"), ("A1", "B3", "4h trend vs 1m EMAs")):
        cnt = {}
        for h in H:
            if not (h["c"][a] and h["c"][b]):
                continue
            k = ("both agree, he WITH" if h["c"][a] == h["c"][b] == h["s"] else
                 "both agree, he AGAINST" if h["c"][a] == h["c"][b] != h["s"] else
                 "split, he with 4h" if h["c"][a] == h["s"] else "split, he with 1m")
            cnt[k] = cnt.get(k, 0) + 1
        pr(f"   {nm:<26} " + "  ".join(f"{k}: {v}" for k, v in sorted(cnt.items())))
    pr("\nD. ONE SHEET PER TRADE (points; + distance = room; levels: 4h swing, yesterday, 1m swing in the last 2 h)")
    for r in S.itertuples():
        pr(f"\n   {pd.Timestamp(r.utc):%Y-%m-%d %H:%M:%S} UTC {'BUY ' if r.s > 0 else 'SELL'} price {r.price:.1f}  race {'WON' if r.won == 1 else ('LOST' if r.won == 0 else '?')}"
           f"  banked {r.banked:+.2f}  ({r.acct})")
        pr(f"     4h : trend {'UP' if r.A1 > 0 else 'DOWN'} (close {r.h4_close:.0f} vs EMA20 {r.h4_ema20:.0f}), slope {'+' if r.A2 > 0 else '-'},"
           f" last candle {'green' if r.A3 > 0 else 'red'}, forming {'up' if r.A4 > 0 else 'down'} from {r.h4_forming_open:.0f}, RSI {r.h4_rsi:.0f}, ATR {r.h4_atr:.0f}")
        pr(f"          resistance {r.h4_res:.0f} ({r.d_h4_res:+.0f}), support {r.h4_sup:.0f} ({r.d_h4_sup:+.0f}), last swing high/low {r.h4_last_swing_high:.0f} / {r.h4_last_swing_low:.0f}")
        pr(f"     day: yesterday O {r.y_open:.0f} H {r.y_high:.0f} L {r.y_low:.0f} C {r.y_close:.0f} ({'green' if r.D2 > 0 else 'red'});"
           f" price vs y-close {r.price - r.y_close:+.0f}, to y-high {r.d_y_high:+.0f}, from y-low {r.d_y_low:+.0f}; today so far {r.price - r.today_open:+.0f}")
        pr(f"     1m : 15-min {r.m1_mom15:+.1f}, 60-min {r.m1_mom60:+.1f}, EMA9{'>' if r.B3 > 0 else '<'}EMA21, RSI {r.m1_rsi:.0f},"
           f" vs VWAP {r.price - r.vwap:+.1f}, 1m res {r.m1_res:.0f} / sup {r.m1_sup:.0f}")
        lk = [NAMES[k].split(" ->")[0] for k in ("C1", "C2", "C3", "C4") if getattr(r, k) != 0]
        pr(f"     link: {', '.join(lk) if lk else 'none'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
    if "--no-pages" not in argv:
        pages(S, ch)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
