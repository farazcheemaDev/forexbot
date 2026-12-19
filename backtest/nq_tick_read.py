"""A NETWORK THAT READS THE LIVE TICK RHYTHM: can a machine learn the read he has? (2026-12-16)

THE USER (2026-12-16): "crack his strategy ... if he does it we can too". Everything hand-built is ~50%; the most likely place left (s209
list, C) is his LIVE READ of the tick-by-tick movement - what the 1-minute network (nq_deep_skill.py, s194) never saw. Here a network
reads the raw last 120 seconds, second by second, as he watches them: NASDAQ's mid change, how many ticks arrived each second (the
pace / rhythm), and the S&P's mid change beside it, plus the time of day.
DATA   Exness USTECm + US500m ticks (MT5), every 2026 trading day, a decision every 60 s 04:00-16:00 New York; the grid is read AS OF
       each second (last tick at or before it); label = the +-7 race from the mid 2 s later (600 s), up or down; his 70 clicks get the
       same 120-s picture.
CROSS-FIT  model A learns Jan-Jun and is tested on Jul-Dec; model B learns Jul-Dec and is tested on Jan-Jun - every score is out of
       sample, and each of his clicks is read by the model that never saw its half of the year.
SCORE  accuracy on every decision and on the most confident 1% / 0.1% (break-even at Exness's 2.16-point spread 65%); agreement with
       his side at his clicks.
REGISTERED (2026-12-16, before the run)
  K1 out-of-sample accuracy 49-52% in both halves (80%)
  K2 the most confident 1% wins under 58% (85%)
  K3 at his clicks it agrees with his side 40-62% (85%)
RESULT (2026-12-16, logs/nq_tick_read.txt) - K1, K2, K3 RIGHT. 176,284 decisions (up first 49.8%), 69 clicks. Learn Jan-Jun -> Jul-Dec:
  49.7% all, surest 1% 51.0%, surest 0.1% 53.5%; learn Jul-Dec -> Jan-Jun: 50.0%, 47.1%, 44.0%; validation loss 0.693 both ways (= a
  coin). At his clicks it agrees with his side 34 of 69 (49%). The raw second-by-second rhythm of the last 2 minutes - price, tick pace,
  the S&P beside it - holds no learnable read of the next +-7 points.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "nq_tick_read.txt"
CACHE = ROOT / "strategy_analysis" / "data" / "nq_tick_read.npz"
W = 120


def grids(mt5, sym, a, n):
    tk = mt5.copy_ticks_range(sym, a.tz_convert("UTC").to_pydatetime(), (a + pd.Timedelta(seconds=n)).tz_convert("UTC").to_pydatetime(),
                              mt5.COPY_TICKS_ALL)
    if tk is None or len(tk) < 1000:
        return None
    ok = (tk["bid"] > 0) & (tk["ask"] > 0)
    tk = tk[ok]
    t = (tk["time_msc"].astype(np.int64) - a.tz_convert("UTC").value // 10**6) / 1000.0
    m = (tk["bid"] + tk["ask"]) / 2
    sec = np.arange(n, dtype=float)
    i = np.searchsorted(t, sec, "right") - 1
    g = pd.Series(np.where(i >= 0, m[np.clip(i, 0, None)], np.nan)).bfill().to_numpy()
    cnt = np.diff(np.r_[0, np.searchsorted(t, sec, "right")]).astype(np.float32)   # ticks in (k-1, k]
    return g, cnt


def race(g, k, side=1):
    e = g[k + 2]
    seg = side * (g[k + 3:k + 603] - e)
    up, dn = np.flatnonzero(seg >= 7), np.flatnonzero(seg <= -7)
    if not len(up) and not len(dn):
        return -1
    return int(len(up) > 0 and (not len(dn) or up[0] < dn[0]))


def picture(g, cnt, sp, k):
    dn = np.diff(g[k - W:k + 1])
    ds = np.diff(sp[k - W:k + 1]) * (g[k] / sp[k])                 # S&P in NASDAQ-equivalent points
    c = cnt[k - W + 1:k + 1]
    return np.stack([dn, c, ds]).astype(np.float32)


def build(mt5):
    from backtest.his_decompose import trades
    X = trades()
    X["utc"] = pd.to_datetime(X.utc)
    X = X[X.utc >= "2026-01-01"]
    ny = X.utc.dt.tz_localize("UTC").dt.tz_convert("America/New_York")
    X["day"] = ny.dt.strftime("%Y-%m-%d")
    X["k"] = (ny - ny.dt.normalize()).dt.total_seconds().astype(int)
    P, Y, MOD, DAY = [], [], [], []
    HP, HS, HMOD, HDAY = [], [], [], []
    days = sorted(set(str(d.date()) for d in pd.bdate_range("2026-01-02", "2026-12-14")) | set(X.day))
    for i, day in enumerate(days):
        a = pd.Timestamp(day).tz_localize("America/New_York")
        n = 16 * 3600 + 1200
        G = grids(mt5, "USTECm", a, n)
        S = grids(mt5, "US500m", a, n)
        if G is None or S is None:
            continue
        g, cnt = G
        sp = S[0]
        for k in range(4 * 3600, n - 610, 60):
            y = race(g, k)
            if y < 0:
                continue
            P.append(picture(g, cnt, sp, k)); Y.append(y); MOD.append(k // 60); DAY.append(i)
        for x in X[X.day == day].itertuples():
            if W < x.k < n - 610:
                HP.append(picture(g, cnt, sp, x.k)); HS.append(x.s); HMOD.append(x.k // 60); HDAY.append(i)
        if i % 25 == 0:
            print(f"  {day}  moments {len(Y):,}", flush=True)
    half = np.array([d >= days.index("2026-07-01") if "2026-07-01" in days else False for d in DAY])
    hhalf = np.array([pd.Timestamp(days[d]) >= pd.Timestamp("2026-07-01") for d in HDAY])
    half = np.array([pd.Timestamp(days[d]) >= pd.Timestamp("2026-07-01") for d in DAY])
    np.savez_compressed(CACHE, P=np.array(P), Y=np.array(Y), MOD=np.array(MOD), HALF=half,
                        HP=np.array(HP), HS=np.array(HS), HMOD=np.array(HMOD), HHALF=hhalf)


def norm(P, MOD):
    import torch
    P = P.copy()
    s = P[:, 0].std(1, keepdims=True) + 1e-3
    P[:, 0] /= s
    P[:, 2] /= s
    P[:, 1] = P[:, 1] / (P[:, 1].mean(1, keepdims=True) + 1e-3) - 1
    a = 2 * np.pi * MOD / 1440
    z = np.stack([np.sin(a), np.cos(a), np.log(s[:, 0])], 1).astype(np.float32)
    return torch.from_numpy(P), torch.from_numpy(z)


def net():
    import torch
    import torch.nn as nn

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.c = nn.Sequential(nn.Conv1d(3, 32, 5, padding=2), nn.ReLU(), nn.Conv1d(32, 32, 5, padding=4, dilation=2), nn.ReLU(),
                                   nn.Conv1d(32, 32, 5, padding=8, dilation=4), nn.ReLU(), nn.Conv1d(32, 32, 5, padding=16, dilation=8), nn.ReLU())
            self.f = nn.Sequential(nn.Linear(64 + 3, 64), nn.ReLU(), nn.Linear(64, 1))

        def forward(self, x, z):
            h = self.c(x)
            return self.f(torch.cat([h.mean(2), h[:, :, -10:].mean(2), z], 1)).squeeze(1)
    return Net()


def fit(X, Z, y, seed):
    import torch
    torch.manual_seed(seed)
    n = len(y)
    cut = int(n * 0.9)
    m = net()
    opt = torch.optim.Adam(m.parameters(), lr=1e-3)
    lf = torch.nn.BCEWithLogitsLoss()
    yt = torch.from_numpy(y.astype(np.float32))
    best, state, bad = 1e9, None, 0
    for ep in range(8):
        m.train()
        perm = np.random.default_rng(seed + ep).permutation(cut)
        for b in range(0, cut, 1024):
            j = perm[b:b + 1024]
            opt.zero_grad()
            lf(m(X[j], Z[j]), yt[j]).backward()
            opt.step()
        m.eval()
        with torch.no_grad():
            vl = lf(m(X[cut:], Z[cut:]), yt[cut:]).item()
        if vl < best - 1e-5:
            best, state, bad = vl, {k: v.clone() for k, v in m.state_dict().items()}, 0
        else:
            bad += 1
            if bad >= 2:
                break
    m.load_state_dict(state)
    return m, best


def main():
    import torch
    from scipy.stats import binomtest
    torch.set_num_threads(4)
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    if not CACHE.exists():
        import MetaTrader5 as mt5
        assert mt5.initialize()
        try:
            build(mt5)
        finally:
            mt5.shutdown()
    z = np.load(CACHE)
    P, Y, MOD, HALF, HP, HS, HMOD, HHALF = (z[k] for k in ("P", "Y", "MOD", "HALF", "HP", "HS", "HMOD", "HHALF"))
    X, Z = norm(P, MOD)
    HX, HZ = norm(HP, HMOD)
    pr(f"backtest/nq_tick_read.py - {len(Y):,} decisions of 2026 (every 60 s, 04:00-16:00 New York), up first {Y.mean():.1%}; "
       f"{len(HS)} of his clicks")
    agree_all = []
    for train_h, test_h, nm in ((False, True, "learn Jan-Jun -> test Jul-Dec"), (True, False, "learn Jul-Dec -> test Jan-Jun")):
        tr, te = np.flatnonzero(HALF == train_h), np.flatnonzero(HALF == test_h)
        m, vl = fit(X[tr], Z[tr], Y[tr], seed=int(train_h))
        with torch.no_grad():
            p = torch.sigmoid(m(X[te], Z[te])).numpy()
            hp = torch.sigmoid(m(HX[HHALF == test_h], HZ[HHALF == test_h])).numpy()
        y = Y[te]
        conf = np.abs(p - 0.5)
        res = []
        for q in (0.0, 0.99, 0.999):
            s = conf >= np.quantile(conf, q) if q else np.ones(len(p), bool)
            res.append(((p[s] >= 0.5) == (y[s] == 1)).mean())
        hs = HS[HHALF == test_h]
        ag = ((hp >= 0.5) == (hs > 0))
        agree_all.extend(ag.tolist())
        pr(f"  {nm}: all {res[0]:.1%}  surest 1% {res[1]:.1%}  surest 0.1% {res[2]:.1%}  (always 'up' {(y == 1).mean():.1%}; val loss {vl:.4f})"
           f"  | agrees with his side {ag.mean():.0%} of {len(ag)}")
        out.append(f"   _res {nm} {res}")
    k = int(np.sum(agree_all))
    pr(f"  his clicks, both halves: the tick-reading network agrees with his side {k} of {len(agree_all)} = {k / len(agree_all):.0%}"
       f"  (p {binomtest(k, len(agree_all)).pvalue:.2f})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
