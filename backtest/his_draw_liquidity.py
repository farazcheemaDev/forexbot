"""THE EXPERT'S SIDE: ICT 'DRAW ON LIQUIDITY' AT HIS CLICKS (2026-11-27)

THE USER (2026-11-27): "search on the web ... act as a trader with years of experience ... then hopefully you can see". The web search
(NexusFi / ATAS / NinjaTrader order-flow guides, the ICT Silver Bullet write-ups, SMT indicator pages) gave one method for choosing the SIDE
that was never tested at his clicks: price is drawn toward the resting liquidity it has not taken yet - yesterday's high / low, the overnight
(Globex) high / low, the opening range - and once one side has been swept, the draw is the other side. His two windows (about 10:00-10:45 and
14:15-15:15 New York) also sit on ICT's 'Silver Bullet' hours (10-11, 14-15). Earlier tests touched pieces of this (s33's 75 features held
range positions; s91 exits at levels; s92 level memory; s99 SMT; s100 / s101 Brooks / Wyckoff) but never this SIDE rule.

LEVELS from CME NQ 1-minute bars (front contract by minute volume), at the last CLOSED minute M before his click:
  PDH / PDL  the previous session's 09:30-16:00 high / low     ONH / ONL  18:00 (previous day) .. 09:30 high / low
  ORH / ORL  09:30-10:00 high / low (from 10:00)                session high / low 09:30 .. M
  'untapped' = not traded through between 09:30 and M.
RULES (each gives +1 / -1 or no call)
  R1 NEAREST DRAW   toward the nearer untapped external level (PDH / ONH above, PDL / ONL below); no call if none is untapped.
  R2 AFTER A SWEEP  one side's external level was traded through today and price is back inside it -> toward the other side's level.
  R3 PREMIUM / DISCOUNT  in today's dealing range (overnight + session high / low): above the middle -> short, below -> long.
  R4 OPENING RANGE  outside the 09:30-10:00 range -> with the break; inside -> no call.
MEASURES
  A  his side vs each rule at his 46 statement NASDAQ clicks (binomial against 50%, Holm over the four).
  B  each rule as a trade at every minute close + 14 s, 10:00-15:45 New York, on the Exness tick days (seen 2026-01..09 and fresh
     2026-09-15..10-29, while CME minutes exist): the +-7 race on the mid (his own measure), 10 minutes.

REGISTERED BEFORE THE FIRST RUN (2026-11-27)
  L1  His side agrees with each rule 35-65% of the clicks it calls; none survives Holm at 0.05. (80%)
  L2  Every rule wins 46-55% of +-7 races on the tick days. (80%)
  L3  R2 (the sweep-then-other-side read, the one experts stress) is not above 55% on both the seen and the fresh days. (80%)
  Bar for a LEAD: 60%+ agreement with his side (p < 0.05) AND 56%+ races on both day sets.

RESULT (2026-11-27, logs/his_draw_liquidity.txt) - THE EXPERT'S SIDE IS NOT HIS SIDE AND NOT A SIDE AT ALL. L1-L3 right, no LEAD.
  His 41 clicks with levels: his side agrees with the nearest draw 17 of 39 (44%), after-a-sweep 6 of 14 (43%), premium / discount 20 of 41
  (49%), the opening-range break 9 of 24 (38%) - Holm 1.00 on all four. As trades on every window minute: 48.8-50.2% of +-7 races on 173
  seen days (n 20,693-59,446) and 49.7-50.6% on 30 fresh days. The web's own sources say the same thing in words: scalpers 'react, not
  predict' (NinjaTrader), no source shows a tested win rate.

    python -m backtest.his_draw_liquidity
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.his_level_memory import TICKS  # noqa: E402
from backtest.his_race_curve import race2  # noqa: E402

NQ_DIR = ROOT / "strategy_analysis" / "data" / "nq_1m"
FRESH = ROOT / "strategy_analysis" / "data" / "fresh" / "ustec_tick_days_fresh.pkl"
LOG = ROOT / "logs" / "his_draw_liquidity.txt"
RULES = ["R1 nearest draw", "R2 after a sweep", "R3 premium/discount", "R4 opening range"]


def nq_minutes():
    """DataFrame indexed by New York naive minute: o h l c, front contract by minute volume, 2025-12 .. 2026-10."""
    fs = [NQ_DIR / "NQ_2025.parquet", NQ_DIR / "NQ_2026.parquet"]
    d = pd.concat([pd.read_parquet(f, columns=["ts_event", "open", "high", "low", "close", "volume"]) for f in fs])
    d = d[d.ts_event >= pd.Timestamp("2025-12-01", tz="UTC")]
    d = d.sort_values(["ts_event", "volume"], kind="stable").drop_duplicates("ts_event", keep="last")
    d.index = d.ts_event.dt.tz_convert("America/New_York").dt.tz_localize(None)
    return d[["open", "high", "low", "close"]]


class Levels:
    def __init__(self, nq: pd.DataFrame):
        self.nq = nq
        self.cache = {}

    def day(self, D: pd.Timestamp):
        if D in self.cache:
            return self.cache[D]
        nq = self.nq
        rth = nq[(nq.index >= D + pd.Timedelta("9h30min")) & (nq.index < D + pd.Timedelta("16h"))]
        # previous session with data
        prev = None
        for k in range(1, 6):
            P = D - pd.Timedelta(days=k)
            pr = nq[(nq.index >= P + pd.Timedelta("9h30min")) & (nq.index < P + pd.Timedelta("16h"))]
            if len(pr) > 300:
                prev = (P, pr)
                break
        if prev is None or len(rth) < 300:
            self.cache[D] = None
            return None
        P, pr = prev
        on = nq[(nq.index >= P + pd.Timedelta("18h")) & (nq.index < D + pd.Timedelta("9h30min"))]
        if len(on) < 60:
            self.cache[D] = None
            return None
        out = dict(rth=rth, pdh=pr.high.max(), pdl=pr.low.min(), onh=on.high.max(), onl=on.low.min())
        self.cache[D] = out
        return out

    def rules(self, D: pd.Timestamp, sec: float) -> dict:
        """Calls of R1-R4 at the last closed minute before second `sec` after 09:30 on day D."""
        x = self.day(D)
        if x is None:
            return {}
        M = int(sec // 60) - 1                                   # last closed minute index since 09:30
        rth = x["rth"]
        t_end = D + pd.Timedelta("9h30min") + pd.Timedelta(minutes=M)
        s = rth[rth.index <= t_end]
        if len(s) < 5:
            return {}
        c = float(s.close.iloc[-1])
        sh, sl = float(s.high.max()), float(s.low.min())
        out = {}
        above = [v for v in (x["pdh"], x["onh"]) if v > sh]      # untapped above (never traded through today)
        below = [v for v in (x["pdl"], x["onl"]) if v < sl]
        if above or below:
            da = min(above) - c if above else np.inf
            db = c - max(below) if below else np.inf
            out[RULES[0]] = 1 if da < db else -1
        swept_up = any(sh >= v for v in (x["pdh"], x["onh"])) and c < min(v for v in (x["pdh"], x["onh"]) if sh >= v)
        swept_dn = any(sl <= v for v in (x["pdl"], x["onl"])) and c > max(v for v in (x["pdl"], x["onl"]) if sl <= v)
        if swept_up != swept_dn:
            out[RULES[1]] = -1 if swept_up else 1
        hi, lo = max(sh, x["onh"]), min(sl, x["onl"])
        if hi > lo:
            out[RULES[2]] = -1 if c > (hi + lo) / 2 else 1
        if M >= 30:
            orr = s[s.index < D + pd.Timedelta("10h")]
            orh, orl = float(orr.high.max()), float(orr.low.min())
            if c > orh:
                out[RULES[3]] = 1
            elif c < orl:
                out[RULES[3]] = -1
        return out


def tick_days(path):
    cache = pickle.loads(Path(path).read_bytes())
    return {pd.Timestamp(k).normalize(): v for k, v in cache.items() if v is not None}


def main():
    from scipy.stats import binomtest
    import backtest.his_tape as TP
    lv = Levels(nq_minutes())
    last_nq = lv.nq.index.max()
    L = [f"backtest/his_draw_liquidity.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; CME minutes to {last_nq:%Y-%m-%d}", ""]
    # A: his clicks
    x = TP.entries()
    agree = {r: [] for r in RULES}
    nclick = 0
    for r in x.itertuples():
        calls = lv.rules(pd.Timestamp(r.d), float(r.t))
        if not calls:
            continue
        nclick += 1
        for k, v in calls.items():
            agree[k].append(int(v == r.s))
    L.append(f"A. HIS SIDE vs THE RULE at his clicks ({nclick} of {len(x)} statement NASDAQ clicks have levels)")
    ps = []
    for k in RULES:
        a = agree[k]
        p = binomtest(sum(a), len(a), 0.5).pvalue if a else 1.0
        ps.append(p)
    order = np.argsort(ps)
    holm = np.empty(len(ps))
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, ps[i] * (len(ps) - rank)))
        holm[i] = run
    for i, k in enumerate(RULES):
        a = agree[k]
        L.append(f"   {k:<22} calls {len(a):>3}  his side agrees {sum(a):>3} ({(np.mean(a) * 100 if a else 0):5.1f}%)  p {ps[i]:.3f}  Holm {holm[i]:.3f}")
    # B: rules as trades
    L.append("")
    L.append("B. EACH RULE AS A TRADE: the +-7 race (10 min, mid) at every minute close + 14 s, 10:00-15:45 New York")
    race = {}
    for tag, path in (("seen", TICKS), ("fresh", FRESH)):
        td = tick_days(path)
        res = {k: [] for k in RULES}
        nd = 0
        for D, dd in sorted(td.items()):
            if D > last_nq:
                continue
            ts, mid = dd[0], dd[1]
            if lv.day(D) is None:
                continue
            nd += 1
            for sec in np.arange(30 * 60 + 14, 375 * 60 + 14, 60.0):
                calls = lv.rules(D, sec)
                for k, v in calls.items():
                    w = race2(ts, mid, sec, v, 600, 7, 7)
                    if w is not None:
                        res[k].append((D, w))
        race[tag] = res
        L.append(f"   {tag} days used: {nd}")
        for k in RULES:
            v = res[k]
            if not v:
                L.append(f"     {k:<22} n 0")
                continue
            w = np.array([b for _, b in v], float)
            byd = pd.Series(w, index=[d for d, _ in v]).groupby(level=0).mean()
            se = byd.std(ddof=1) / np.sqrt(len(byd)) if len(byd) > 2 else np.nan
            L.append(f"     {k:<22} n {len(w):>6}  won {w.mean() * 100:5.1f}%  (day-se {se * 100:4.1f})  days {len(byd)}")
    # predictions
    l1 = all((not agree[k]) or (0.35 <= np.mean(agree[k]) <= 0.65) for k in RULES) and all(h >= 0.05 for h in holm)
    def wr(tag, k):
        v = race[tag][k]
        return np.mean([b for _, b in v]) if v else np.nan
    l2 = all(0.46 <= wr(t, k) <= 0.55 for t in ("seen", "fresh") for k in RULES if np.isfinite(wr(t, k)))
    l3 = not (wr("seen", RULES[1]) > 0.55 and wr("fresh", RULES[1]) > 0.55)
    lead = [k for i, k in enumerate(RULES) if agree[k] and np.mean(agree[k]) >= 0.60 and ps[i] < 0.05
            and wr("seen", k) >= 0.56 and wr("fresh", k) >= 0.56]
    L += ["", "PREDICTIONS",
          f"  L1 his side agrees 35-65% with every rule, none Holm < 0.05 -> {'RIGHT' if l1 else 'WRONG'}",
          f"  L2 every rule wins 46-55% of races on both day sets -> {'RIGHT' if l2 else 'WRONG'}",
          f"  L3 R2 not above 55% on both day sets -> {'RIGHT' if l3 else 'WRONG'}",
          f"  LEAD (60%+ with him, p < 0.05, 56%+ races on both sets): {lead if lead else 'none'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
