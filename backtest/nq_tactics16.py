"""s160 - His tactics, every combination, on 16 years of NQ minute bars - with a fast 8-core engine (2026-12-12)

WHY: s158 searched 319,468 combinations on 225 Exness days; with so few days the winner is always memorised luck. Here the same kind of
search runs where luck cannot fake the answer: 16 years of CME NQ minute bars (bought 2026-11-03, on disk), ~4,000 sessions.
DECISIONS  every even minute 10:00-15:44 New York on cash sessions; the first session after a contract roll is dropped, and any decision
  whose 4-hour look-back crosses a roll. Entry at the NEXT minute's open.
UNITS  each session's R = the median 1-minute high-low range of the previous 20 sessions' cash minutes. All distances are in R; his
  point targets are scaled by R26 (the 2026 median R): 7 points at 2026's volatility = 7 / R26 R in any year. Cost = 0.5 point (one
  tick in, one out) charged at TODAY's ratio (0.5 / R26 R) in every year - in 2010 0.5 point was a third of a minute's range, so a
  real-cost train half would select only what beats an old, huge cost; the pick's TEST is also shown at each day's real cost.
  Results in '2026 points' (R x R26).
ENTRY CALLS (18, used as is or flipped): the last 1 / 5 / 15 / 60 / 240-minute move; C2 (4h and 15-min agree); the dip in the 4h trend;
  side of VWAP; side of today's open; re-join the most recent 60-min extreme; fade the nearer 60-min level; fade the nearer of
  yesterday's high / low; the last candle; an engulfing candle; a close at the bar's extreme; RSI(14) beyond 30 / 70 (fade); a new 60-min
  high / low (follow); fade the opening gap.
FILTERS (19 variables x 16 ranges = 304): distance to the 60-min high / low and to yesterday's high / low, vs the open, vs VWAP, RSI, the
  15 / 60 / 240-min move, the 4h range, the last minute's size, minutes since the last 60-min extreme, volume pace, time of day, the gap,
  today's range so far, the position in the last 15 minutes' range, weekday. Ranges: quintile ranges + the outer tenths (train edges).
EXITS  E1 +-7 race (10 min); E2 +7 or out at 2 min, no stop; E3 +10 or out at 5 min; E4 +5 or out at 1 min; E5 +-10 race (10 min);
  E6 hold 15 minutes. Managed on minute CLOSES: a level counts when a minute closes past it, exit at that close (no guess about the
  order inside a bar - his 7 points are half a typical minute's range, so intrabar touches would decide everything).
SCORE  at most 3 trades a day, 30+ min apart; fitness = t of the PER-TRADE net mean with day-clustered errors (>= 300 train trades).
  (A first run used the t of per-DAY means - the day-vote trap: with 15-min holds' fat tails it read +3.7 on a -0.9 pts/trade pick.)
SPLIT  TRAIN 2010-06..2018 | VALIDATION 2019-2021 | TEST 2022-2026-10. SEARCH: exhaustive 0-1 filter (65,880 rules), then 10 evolution
  runs (2-4 filters, exit mutates too). Top 200 by train; the best on validation (>= 100 trades) is THE pick.
NULL  the identical search on two copies whose outcomes are moved ~37 sessions away from their features (inside each split): the best
  train t and the picks' test results when there is nothing to find.
PASS (written before the run) the pick is positive after cost on TEST with a day-clustered t >= 2 on >= 200 trades AND positive in at
  least 3 of the 5 test years. Also: share of the top 200 passing TEST vs the share of 5,000 random rules passing it.
REGISTERED (2026-12-12, before the run)
  P1 the best train rules show a day-clustered t of 4-8 (what a wide search finds)                               (70%)
  P2 the pick does not pass                                                                                       (85%)
  P3 the top 200 pass TEST no more than twice as often as random rules                                            (80%)
  P4 the null searches' best train t is within 25% of the real search's                                           (70%)
RESULT (2026-12-12, logs/nq_tactics16.txt; 703,245 decisions, 247,223 rules in 187 s on 8 cores) - NO PASS. Best train rules +2.5..+5.3
  pts a trade at t 6.9 (P1 right). The pick (fade the last minute, near the 15-min low, recent extreme, room to y-high; +10 or out at
  5 min): train +3.06 (2,060, t 6.24), val +2.34 (723, t 2.30), TEST +0.06 (992, t 0.07) - only 2022 positive; real cost -0.13 (P2
  right). Top 200 passing TEST 0 vs random rules 0.2% (P3 right). Null searches' best train t 5.49 / 5.92 vs real 6.94 (P4 right):
  the real winners sit a little above luck in-sample and nothing carries to 2022-26.
  A FIRST RUN (logs/nq_tactics16_dayvote_first_run.txt) used the t of per-DAY means - the day-vote trap; it showed 4 'passing' 60-min
  momentum / 15-min-hold rules (t up to 6.0) and a pick at -0.9 pts with t +3.7. With the per-trade clustered t they are gone.
  Engine: numba, parallel over rules; matches an independent pandas recount exactly. ~50x the s158 engine.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numba as nb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "strategy_analysis" / "data" / "nq_1m"
LOG = ROOT / "logs" / "nq_tactics16.txt"
CACHE = ROOT / "strategy_analysis" / "data" / "nq_tactics16.npz"
CALLS = ["M1", "M5", "M15", "M60", "M240", "C2", "DIP4H", "VWAP", "OPEN", "REJOIN60", "FADE60LVL", "FADEYDAY", "CANDLE", "ENGULF",
         "CLOSEEXT", "RSIFADE", "BREAK60", "GAPFADE"]
VARS = ["d_hi60", "d_lo60", "d_yh", "d_yl", "vs_open", "vs_vwap", "rsi", "mom15", "mom60", "mom240", "rng240", "abs_m1", "ext_age",
        "vol5", "tod", "gap", "day_rng", "pos15", "wday"]
EXITS = [("E1 +-7 race 10m", 7, 7, 10), ("E2 +7 / 2m", 7, -1, 2), ("E3 +10 / 5m", 10, -1, 5), ("E4 +5 / 1m", 5, -1, 1),
         ("E5 +-10 race 10m", 10, 10, 10), ("E6 hold 15m", -1, -1, 15)]
RANGES = [(a, b) for a in range(5) for b in range(a, 5) if (a, b) != (0, 4)]
NC_PER = len(RANGES) + 2
SPACING, PER_DAY = 30, 3


# ------------------------------------------------------------------ features
def load_grid():
    df = pd.concat([pd.read_parquet(p) for p in sorted(DATA.glob("NQ_*.parquet"))], ignore_index=True)
    df = df.drop_duplicates("ts_event").set_index("ts_event").sort_index()
    full = pd.date_range(df.index[0], df.index[-1], freq="1min")
    g = df.reindex(full)
    c = g.close.ffill()
    g["open"] = g.open.fillna(c)
    g["high"] = g.high.fillna(c)
    g["low"] = g.low.fillna(c)
    g["close"] = c
    g["volume"] = g.volume.fillna(0).astype(float)
    g["inst"] = g.instrument_id.ffill()
    ny = full.tz_convert("America/New_York")
    g["date"] = ny.tz_localize(None).normalize()
    g["mod"] = ny.hour * 60 + ny.minute            # minute of the New York day
    g["wd"] = ny.weekday
    return g.drop(columns="instrument_id").dropna(subset=["close"])


def build():
    if CACHE.exists():
        z = np.load(CACHE, allow_pickle=True)
        return {k: z[k] for k in z.files}
    t0 = time.time()
    g = load_grid()
    o, h, l, c, v = (g[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
    inst, mod, wd = g.inst.to_numpy(), g["mod"].to_numpy(), g.wd.to_numpy()
    date = g.date.to_numpy()
    n = len(g)
    idx = np.arange(n)
    cash = (mod >= 570) & (mod < 960) & (wd < 5)
    # per-session values from cash minutes
    cd = pd.DataFrame({"date": date[cash], "h": h[cash], "l": l[cash], "o": o[cash], "c": c[cash], "rng": (h - l)[cash],
                       "inst": inst[cash]})
    ss = cd.groupby("date").agg(o=("o", "first"), c=("c", "last"), h=("h", "max"), l=("l", "min"), rng=("rng", "median"),
                                n=("c", "size"), i0=("inst", "first"), i1=("inst", "last"))
    ss = ss[ss.n >= 350]
    ss["R"] = ss.rng.rolling(20).median().shift(1)
    ss["yh"], ss["yl"], ss["yc"] = ss.h.shift(1), ss.l.shift(1), ss.c.shift(1)
    ss["ok"] = (ss.i0 == ss.i1) & (ss.i0 == ss.i1.shift(1)) & ss.R.notna()
    # rolling
    sh = lambda x, k: np.r_[np.full(k, np.nan), x[:-k]]
    roll = lambda x, k, f: getattr(pd.Series(x).rolling(k), f)().to_numpy()
    hi60p, lo60p = sh(roll(h, 60, "max"), 1), sh(roll(l, 60, "min"), 1)
    hi60, lo60 = roll(h, 60, "max"), roll(l, 60, "min")
    hi15, lo15 = roll(h, 15, "max"), roll(l, 15, "min")
    hi240, lo240 = roll(h, 240, "max"), roll(l, 240, "min")
    newh, newl = h >= hi60p, l <= lo60p
    lasth = np.maximum.accumulate(np.where(newh, idx, -10**9))
    lastl = np.maximum.accumulate(np.where(newl, idx, -10**9))
    dc = np.diff(c, prepend=c[0])
    up = pd.Series(np.maximum(dc, 0)).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
    dn = pd.Series(np.maximum(-dc, 0)).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
    rsi = 100 - 100 / (1 + up / np.where(dn > 0, dn, np.nan))
    vol5, vol60 = roll(v, 5, "sum"), roll(v, 60, "sum")
    # decision rows
    dec = cash & (mod >= 600) & (mod <= 944) & (mod % 2 == 0)
    dec &= np.isin(date, ss.index[ss.ok].to_numpy())
    dec &= sh(inst, 240) == inst
    dec[n - 20:] = False
    di = np.flatnonzero(dec)
    S = ss.reindex(date[di])
    R = S.R.to_numpy()
    # session vwap / open / range so far, cash only
    cm = pd.DataFrame({"date": date, "tp": (h + l + c) / 3 * v, "v": v, "h": h, "l": l})[cash]
    cm["cv"] = cm.groupby("date").v.cumsum()
    cm["ctp"] = cm.groupby("date").tp.cumsum()
    cm["dh"] = cm.groupby("date").h.cummax()
    cm["dl"] = cm.groupby("date").l.cummin()
    vw = np.full(n, np.nan)
    dh = np.full(n, np.nan)
    dl = np.full(n, np.nan)
    ci = np.flatnonzero(cash)
    vw[ci] = (cm.ctp / cm.cv.where(cm.cv > 0)).to_numpy()
    dh[ci], dl[ci] = cm.dh.to_numpy(), cm.dl.to_numpy()
    p = c[di]
    F = {}
    F["d_hi60"] = (hi60[di] - p) / R
    F["d_lo60"] = (p - lo60[di]) / R
    F["d_yh"] = (S.yh.to_numpy() - p) / R
    F["d_yl"] = (p - S.yl.to_numpy()) / R
    F["vs_open"] = (p - S.o.to_numpy()) / R
    F["vs_vwap"] = (p - vw[di]) / R
    F["rsi"] = rsi[di]
    F["mom15"] = (p - c[di - 15]) / R
    F["mom60"] = (p - c[di - 60]) / R
    F["mom240"] = (p - c[di - 240]) / R
    F["rng240"] = (hi240[di] - lo240[di]) / R
    F["abs_m1"] = np.abs(p - c[di - 1]) / R
    F["ext_age"] = np.minimum(np.minimum(di - lasth[di], di - lastl[di]), 60).astype(float)
    F["vol5"] = np.log((vol5[di] + 1) / (vol60[di] / 12 + 1))
    F["tod"] = mod[di].astype(float)
    F["gap"] = (S.o.to_numpy() - S.yc.to_numpy()) / R
    F["day_rng"] = (dh[di] - dl[di]) / R
    F["pos15"] = (p - lo15[di]) / np.where(hi15[di] > lo15[di], hi15[di] - lo15[di], np.nan)
    F["wday"] = wd[di].astype(float)
    sg = np.sign
    K = {}
    K["M1"], K["M5"] = sg(p - c[di - 1]), sg(p - c[di - 5])
    K["M15"], K["M60"], K["M240"] = sg(F["mom15"]), sg(F["mom60"]), sg(F["mom240"])
    K["C2"] = np.where(K["M240"] == K["M15"], K["M240"], 0)
    K["DIP4H"] = np.where((K["M15"] != 0) & (K["M15"] != K["M240"]), K["M240"], 0)
    K["VWAP"], K["OPEN"] = sg(F["vs_vwap"]), sg(F["vs_open"])
    K["REJOIN60"] = np.where(lasth[di] > lastl[di], 1, -1)
    K["FADE60LVL"] = np.where(F["d_hi60"] < F["d_lo60"], -1, 1)
    K["FADEYDAY"] = np.where(F["d_yh"] < F["d_yl"], -1, 1)
    K["CANDLE"] = sg(p - o[di])
    body, pbody = p - o[di], c[di - 1] - o[di - 1]
    K["ENGULF"] = np.where((sg(body) == -sg(pbody)) & (np.abs(body) > np.abs(pbody)) & (pbody != 0), sg(body), 0)
    br = h[di] - l[di]
    pos = (p - l[di]) / np.where(br > 0, br, np.nan)
    K["CLOSEEXT"] = np.where(pos >= 0.8, 1, np.where(pos <= 0.2, -1, 0))
    K["RSIFADE"] = np.where(F["rsi"] > 70, -1, np.where(F["rsi"] < 30, 1, 0))
    K["BREAK60"] = np.where(h[di] >= hi60p[di], 1, np.where(l[di] <= lo60p[di], -1, 0))
    K["GAPFADE"] = -sg(F["gap"])
    # exits, in R, per side, net of cost
    r26 = float(np.nanmedian(ss.R[ss.index >= "2026-01-01"]))
    entry = o[di + 1]
    L = 15
    CC = np.stack([c[di + 1 + k] for k in range(L)], 1) - entry[:, None]
    PN = np.full((len(EXITS), 2, len(di)), np.nan, np.float32)
    for e, (_, tp, sl, Lm) in enumerate(EXITS):
        for s, sgn in enumerate((1.0, -1.0)):
            cl = sgn * CC[:, :Lm] / R[:, None]          # managed on minute CLOSES: exit at the close that crosses a level
            res = cl[:, Lm - 1].copy()
            kT = np.full(len(di), 999)
            kS = np.full(len(di), 999)
            if tp > 0:
                hit = cl >= tp / r26
                kT = np.where(hit.any(1), hit.argmax(1), 999)
            if sl > 0:
                hit = cl <= -sl / r26
                kS = np.where(hit.any(1), hit.argmax(1), 999)
            k = np.minimum(kT, kS)
            res = np.where(k < 999, cl[np.arange(len(di)), np.minimum(k, Lm - 1)], res)
            PN[e, s] = res - 0.5 / r26                 # cost at TODAY's tick-to-volatility ratio, every year
    ok = np.isfinite(R) & np.isfinite(PN).all((0, 1))
    for k in F:
        ok &= np.isfinite(F[k]) | (k in ("pos15",))
    dd = pd.to_datetime(date[di])
    out = dict(X=np.stack([F[k] for k in VARS])[:, ok].astype(np.float32), C=np.stack([K[k] for k in CALLS])[:, ok].astype(np.int8),
               P=PN[:, :, ok], R=R[ok].astype(np.float32), creal=(0.5 / R[ok] - 0.5 / r26).astype(np.float32), day=(dd.values[ok].astype("datetime64[D]").astype(np.int64)).astype(np.int32),
               mod=mod[di][ok].astype(np.int32), year=dd.year.values[ok].astype(np.int32), r26=np.float32(r26))
    np.savez(CACHE, **out)
    print(f"  features built in {time.time() - t0:.0f} s: {ok.sum()} decisions, R26 {r26:.2f} points", flush=True)
    return out


# ------------------------------------------------------------------ engine
@nb.njit(parallel=True, cache=True)
def eval_rules(rules, cond, call, P, day, mod, s0, s1, nmin, spacing):
    nr = rules.shape[0]
    res = np.full((nr, 4), np.nan)
    for r in nb.prange(nr):
        c, f, e = rules[r, 0], rules[r, 1], rules[r, 2]
        n = 0
        sm = 0.0
        sq = 0.0
        dn = 0
        s2 = 0.0
        sn = 0.0
        n2 = 0.0
        cur = -1
        cnt = 0
        last = -100000
        dsum = 0.0
        dcount = 0
        for i in range(s0, s1):
            side = call[c, i] * f
            if side == 0:
                continue
            okc = True
            for q in range(3, 7):
                j = rules[r, q]
                if j >= 0 and cond[j, i] == 0:
                    okc = False
                    break
            if not okc:
                continue
            v = P[e, 0, i] if side > 0 else P[e, 1, i]
            if v != v:
                continue
            if day[i] != cur:
                if dcount > 0:
                    dn += 1
                    s2 += dsum * dsum
                    sn += dsum * dcount
                    n2 += dcount * dcount
                cur = day[i]
                cnt = 0
                last = -100000
                dsum = 0.0
                dcount = 0
            if cnt >= 3 or mod[i] - last < spacing:
                continue
            n += 1
            sm += v
            sq += v * v
            cnt += 1
            last = mod[i]
            dsum += v
            dcount += 1
        if dcount > 0:
            dn += 1
            s2 += dsum * dsum
            sn += dsum * dcount
            n2 += dcount * dcount
        res[r, 0] = n
        if n >= 2:
            mu = sm / n
            res[r, 1] = mu
            var = (sq - n * mu * mu) / (n - 1)
            res[r, 2] = mu / np.sqrt(var / n) if var > 1e-9 else np.nan
        if dn >= 3 and n >= 2:
            mu = sm / n
            cv = (s2 - 2 * mu * sn + mu * mu * n2) * dn / (dn - 1)   # day-clustered variance of the per-trade sum
            res[r, 3] = mu / (np.sqrt(cv) / n) if cv > 1e-9 else np.nan
        if n < nmin:
            res[r, 3] = -9.0
    return res


@nb.njit(cache=True)
def trade_values(rule, cond, call, P, day, mod, s0, s1, spacing):
    out_v = np.empty(s1 - s0)
    out_i = np.empty(s1 - s0, np.int64)
    k = 0
    c, f, e = rule[0], rule[1], rule[2]
    cur, cnt, last = -1, 0, -100000
    for i in range(s0, s1):
        side = call[c, i] * f
        if side == 0:
            continue
        okc = True
        for q in range(3, 7):
            j = rule[q]
            if j >= 0 and cond[j, i] == 0:
                okc = False
                break
        if not okc:
            continue
        vv = P[e, 0, i] if side > 0 else P[e, 1, i]
        if vv != vv:
            continue
        if day[i] != cur:
            cur, cnt, last = day[i], 0, -100000
        if cnt >= 3 or mod[i] - last < spacing:
            continue
        out_v[k] = vv
        out_i[k] = i
        k += 1
        cnt += 1
        last = mod[i]
    return out_v[:k], out_i[:k]


class Search:
    def __init__(self, D, P=None):
        self.D = D
        self.P = D["P"] if P is None else P
        y = D["year"]
        tr = y <= 2018
        X = D["X"]
        self.q5 = np.nanquantile(X[:, tr], [0.2, 0.4, 0.6, 0.8], axis=1).T
        self.q10 = np.nanquantile(X[:, tr], [0.1, 0.9], axis=1).T
        cond = []
        for vi in range(X.shape[0]):
            x = X[vi]
            fin = np.isfinite(x)
            q = np.where(fin, (x[None, :] > self.q5[vi][:, None]).sum(0), -1)
            cond += [(q >= a) & (q <= b) for a, b in RANGES]
            cond += [fin & (x <= self.q10[vi][0]), fin & (x >= self.q10[vi][1])]
        self.cond = np.ascontiguousarray(np.array(cond, np.uint8))
        self.ncond = len(cond)
        self.seg = {"train": (0, int(np.searchsorted(y, 2019))), "val": (int(np.searchsorted(y, 2019)), int(np.searchsorted(y, 2022))),
                    "test": (int(np.searchsorted(y, 2022)), len(y))}

    def ev(self, rules, s="train", nmin=300):
        a, b = self.seg[s]
        return eval_rules(np.ascontiguousarray(np.array(rules, np.int64).reshape(-1, 7)), self.cond, self.D["C"], self.P,
                          self.D["day"], self.D["mod"], a, b, nmin, SPACING)

    def values(self, rule, s):
        a, b = self.seg[s]
        return trade_values(np.array(rule, np.int64), self.cond, self.D["C"], self.P, self.D["day"], self.D["mod"], a, b, SPACING)

    def day_t(self, rule, s, real=False):
        v, i = self.values(rule, s)
        if real:
            v = v - self.D["creal"][i]
        if len(v) < 3:
            return len(v), np.nan, np.nan, {}
        mu = v.mean()
        g = pd.DataFrame({"d": self.D["day"][i], "e": v - mu}).groupby("d").e.sum()
        G = len(g)
        cv = (g ** 2).sum() * G / (G - 1) if G > 2 else np.nan
        t = mu / (np.sqrt(cv) / len(v)) if cv and cv > 1e-9 else np.nan
        yr = pd.Series(v).groupby(self.D["year"][i]).mean().to_dict()
        return len(v), v.mean(), t, yr

    def cname(self, j):
        v, k = VARS[j // NC_PER], j % NC_PER
        if k < len(RANGES):
            a, b = RANGES[k]
            return f"{v} q{a + 1}-q{b + 1}"
        return f"{v} {'<= p10' if k == len(RANGES) else '>= p90'}"

    def name(self, r):
        c, f, e = r[:3]
        cs = [j for j in r[3:] if j >= 0]
        return f"{CALLS[c]}{'' if f > 0 else ' FLIPPED'}" + "".join(f" & {self.cname(j)}" for j in cs) + f" | {EXITS[e][0]}"


def pack(c, f, e, cs):
    cs = sorted(set(cs))[:4]
    return (c, f, e) + tuple(cs) + (-1,) * (4 - len(cs))


def run_search(S, seed0):
    nc, ne, ncond = len(CALLS), len(EXITS), S.ncond
    rules = [pack(c, f, e, cs) for c in range(nc) for f in (-1, 1) for e in range(ne) for cs in [()] + [(j,) for j in range(ncond)]]
    fit = dict(zip(rules, S.ev(rules)[:, 3]))
    for k in range(10):
        rng = np.random.default_rng(seed0 + k)
        pop = [pack(int(rng.integers(nc)), int(rng.choice([-1, 1])), int(rng.integers(ne)),
                    rng.choice(ncond, int(rng.integers(2, 5)), replace=False)) for _ in range(400)]
        for _ in range(80):
            new = [r for r in set(pop) if r not in fit]
            if new:
                fit.update(zip(new, S.ev(new)[:, 3]))
            P = sorted(set(pop), key=lambda r: -np.nan_to_num(fit[r], nan=-9))[:100]
            kids = []
            while len(kids) < 300:
                a = P[int(rng.integers(len(P)))]
                c, f, e = a[:3]
                cs = [j for j in a[3:] if j >= 0]
                u = rng.random()
                if u < 0.15:
                    c = int(rng.integers(nc))
                elif u < 0.25:
                    f = -f
                elif u < 0.4:
                    e = int(rng.integers(ne))
                else:
                    cs[int(rng.integers(len(cs)))] = int(rng.integers(ncond))
                    if rng.random() < 0.25 and len(cs) < 4:
                        cs.append(int(rng.integers(ncond)))
                    if rng.random() < 0.15 and len(cs) > 2:
                        cs.pop(int(rng.integers(len(cs))))
                if len(set(cs)) >= 2:
                    kids.append(pack(c, f, e, cs))
            pop = P + kids
    return fit


def shifted(D, S, lag_rows):
    P = D["P"].copy()
    for s in ("train", "val", "test"):
        a, b = S.seg[s]
        P[:, :, a:b] = np.roll(P[:, :, a:b], lag_rows, axis=2)
    return P


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    D = build()
    r26 = float(D["r26"])
    S = Search(D)
    pr(f"backtest/nq_tactics16.py - {D['X'].shape[1]} decisions ({', '.join(f'{k} {b - a}' for k, (a, b) in S.seg.items())}), "
       f"{len(CALLS)} calls x 2 x {S.ncond} filters x {len(EXITS)} exits; R26 = {r26:.2f} points")
    t0 = time.time()
    S.ev([pack(0, 1, 0, ())])
    fit = run_search(S, 160000)
    pr(f"  rules evaluated: {len(fit)} in {time.time() - t0:.0f} s")
    top = sorted(fit, key=lambda r: -np.nan_to_num(fit[r], nan=-9))[:200]
    pr("\nTRAIN best five (net, '2026 points' a trade):")
    for r in top[:5]:
        n, m, t, _ = S.day_t(r, "train")
        pr(f"  {m * r26:+.2f} pts x {n} (day t {t:+.2f})  {S.name(r)}")
    vres = S.ev(top, "val", 100)
    pick = top[int(np.nanargmax(np.nan_to_num(vres[:, 3], nan=-9)))]
    pr(f"\nTHE PICK: {S.name(pick)}")
    ok = True
    for s in ("train", "val", "test"):
        n, m, t, yr = S.day_t(pick, s)
        pr(f"  {s:<5}: {m * r26:+.3f} pts a trade on {n} (day t {t:+.2f})" +
           (("  by year " + " ".join(f"{k} {v * r26:+.2f}" for k, v in yr.items())) if s == "test" else ""))
        if s == "test":
            nr, mr, tr_, _ = S.day_t(pick, s, real=True)
            pr(f"         with the REAL 0.5-point cost of each test day: {mr * r26:+.3f} pts (day t {tr_:+.2f})")
            ok = n >= 200 and m > 0 and np.nan_to_num(t) >= 2 and sum(v > 0 for v in yr.values()) >= 3
    pr(f"  -> {'PASS' if ok else 'no pass'}")
    tres = S.ev(top, "test", 200)
    passed = [(r, x) for r, x in zip(top, tres) if x[0] >= 200 and x[1] > 0 and x[3] >= 2]
    rng = np.random.default_rng(7)
    rnd = [pack(int(rng.integers(len(CALLS))), int(rng.choice([-1, 1])), int(rng.integers(len(EXITS))),
                rng.choice(S.ncond, int(rng.integers(0, 4)), replace=False)) for _ in range(5000)]
    rr = S.ev(rnd, "test", 200)
    ok_r = (rr[:, 0] >= 200) & (rr[:, 1] > 0) & (rr[:, 3] >= 2)
    pr(f"\n  top 200 passing TEST (>= 200 trades, net > 0, day t >= 2): {len(passed)} = {len(passed) / 2:.1f}%   |   "
       f"random rules: {ok_r.sum()} of {(rr[:, 0] >= 200).sum()} with >= 200 trades = {ok_r.sum() / max((rr[:, 0] >= 200).sum(), 1) * 100:.1f}%")
    for r, x in passed[:8]:
        n, m, t, yr = S.day_t(r, "test")
        pr(f"   {S.name(r)}: test {m * r26:+.3f} pts x {n} (t {t:+.2f}), years + {sum(v > 0 for v in yr.values())}/5")
    best_real = np.nanmax(np.nan_to_num([fit[r] for r in top], nan=-9))
    pr(f"\nNULL (outcomes moved ~37 sessions from their features), identical search:")
    for k, lag in enumerate((37 * 173 + 11, 61 * 173 + 29)):
        SN = Search(D, shifted(D, S, lag))
        fn = run_search(SN, 260000 + 1000 * k)
        tn = sorted(fn, key=lambda r: -np.nan_to_num(fn[r], nan=-9))[:200]
        vn = SN.ev(tn, "val", 100)
        pk = tn[int(np.nanargmax(np.nan_to_num(vn[:, 3], nan=-9)))]
        tt = SN.ev(tn, "test", 200)
        npass = int(((tt[:, 0] >= 200) & (tt[:, 1] > 0) & (tt[:, 3] >= 2)).sum())
        n, m, t, _ = SN.day_t(pk, "test")
        pr(f"  null {k + 1}: best train day t {np.nanmax(np.nan_to_num([fn[r] for r in tn], nan=-9)):+.2f} (real {best_real:+.2f}); "
           f"its pick on test {m * r26:+.3f} pts x {n} (t {t:+.2f}); top 200 passing test {npass}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
