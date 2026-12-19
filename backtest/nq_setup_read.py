"""THE LAST THREE MACHINE ANGLES TOGETHER: only HIS kind of moment, a 0.1-second clock, and the whole session's memory (2026-12-16)

THE USER (2026-12-16): "crack the fuck out of his side". After nq_tick_read.py (s212: the 1-s rhythm of all moments, 50%), the three
angles still open, in one network:
  1 ONLY HIS KIND OF MOMENT - the 3-clue level setups of s202 (146k in 2026, where he trades); the network only has to tell the setups
    that pay from those that fail (the decision he makes).
  2 A FINER CLOCK - the last 20 s at 0.1-second steps (mid change, ticks per step), as his app shows each tick; plus the last 120 s at 1 s.
  3 THE SESSION'S MEMORY - move since 04:00 and since the 09:30 open, place in the session's range, the session range, the 60-min range,
    time of day, setup kind (break / hold), its side.
DATA   Exness USTECm (+ US500m for the 1-s S&P channel) ticks via MT5, read AS OF each step; the setup moments of
       his_confirmation_moments.parquet; label = the setup side's +-7 race from the mid 2 s later (re-scored on the as-of grid).
CROSS-FIT  learn Jan-Jun -> test Jul-Dec, and the reverse; his setup clicks (s202) read by the model of the other half.
REGISTERED (2026-12-16, before the run)
  Z1 out-of-sample accuracy 48-52% both ways (80%)    Z2 the surest 1% under 58% both ways (85%)
RESULT (2026-12-16, logs/nq_setup_read.txt) - Z1, Z2 RIGHT. 145,292 setups (the setup side wins 50.0%). Learn Jan-Jun -> Jul-Dec: 50.8% all,
  surest 10% 50.9%, 1% 51.2%, 0.1% 66.7% (~70 calls); learn Jul-Dec -> Jan-Jun: 51.1%, 51.7%, 51.7%, 0.1% 45.3% - the 0.1% cells flip
  (noise on ~70 calls); validation loss 0.693-0.694. Only-his-moments + a 0.1-second clock + the session's memory: about one point.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from backtest.nq_tick_read import race

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "nq_setup_read.txt"
CACHE = ROOT / "strategy_analysis" / "data" / "nq_setup_read.npz"


def ticks(mt5, sym, a, n):
    tk = mt5.copy_ticks_range(sym, a.tz_convert("UTC").to_pydatetime(), (a + pd.Timedelta(seconds=n)).tz_convert("UTC").to_pydatetime(),
                              mt5.COPY_TICKS_ALL)
    if tk is None or len(tk) < 1000:
        return None
    ok = (tk["bid"] > 0) & (tk["ask"] > 0)
    tk = tk[ok]
    t = (tk["time_msc"].astype(np.int64) - a.tz_convert("UTC").value // 10**6) / 1000.0
    return t, (tk["bid"] + tk["ask"]) / 2


def asof(t, m, grid):
    i = np.searchsorted(t, grid, "right") - 1
    return pd.Series(np.where(i >= 0, m[np.clip(i, 0, None)], np.nan)).bfill().ffill().to_numpy()


def build(mt5):
    A = pd.read_parquet(ROOT / "strategy_analysis" / "data" / "his_confirmation_moments.parquet")
    P1, P2, CX, Y, HALF, KEY = [], [], [], [], [], []
    for i, (day, G) in enumerate(A.groupby("day")):
        a = pd.Timestamp(day).tz_localize("America/New_York")
        n = 16 * 3600 + 1200
        T = ticks(mt5, "USTECm", a, n)
        S = ticks(mt5, "US500m", a, n)
        if T is None or S is None:
            continue
        t, m = T
        sec = np.arange(n, dtype=float)
        g = asof(t, m, sec)
        sp = asof(S[0], S[1], sec)
        cnt1 = np.diff(np.r_[0, np.searchsorted(t, sec, "right")]).astype(np.float32)
        k_open = 9 * 3600 + 1800
        for x in G.itertuples():
            k = int(x.k)
            if k < 4 * 3600 + 130 or k + 610 >= n:
                continue
            y = race(g, k, int(x.side))
            if y < 0:
                continue
            fine = np.arange(k - 20, k + 0.001, 0.1)
            gf = asof(t, m, fine)
            cf = np.diff(np.searchsorted(t, fine, "right")).astype(np.float32)
            s = int(x.side)
            P2.append(np.stack([s * np.diff(gf), cf]).astype(np.float32))
            P1.append(np.stack([s * np.diff(g[k - 120:k + 1]), cnt1[k - 119:k + 1],
                                s * np.diff(sp[k - 120:k + 1]) * g[k] / sp[k]]).astype(np.float32))
            ses = g[4 * 3600:k + 1]
            hi, lo = ses.max(), ses.min()
            h60 = g[k - 3600:k + 1]
            CX.append([s * (g[k] - g[4 * 3600]), s * (g[k] - g[k_open]) if k > k_open else 0.0,
                       s * ((g[k] - lo) / max(hi - lo, 1) - 0.5), hi - lo, h60.max() - h60.min(), k / 3600.0,
                       1.0 if x.kind == "break" else 0.0])
            Y.append(y)
            HALF.append(pd.Timestamp(day) >= pd.Timestamp("2026-07-01"))
            KEY.append(f"{day}|{k}")
        if i % 25 == 0:
            print(f"  {day}  moments {len(Y):,}", flush=True)
    np.savez_compressed(CACHE, P1=np.array(P1), P2=np.array(P2), CX=np.array(CX, np.float32), Y=np.array(Y), HALF=np.array(HALF),
                        KEY=np.array(KEY))


def tensors(P1, P2, CX):
    import torch
    P1, P2 = P1.copy(), P2.copy()
    s1 = P1[:, 0].std(1, keepdims=True) + 1e-3
    P1[:, 0] /= s1
    P1[:, 2] /= s1
    P1[:, 1] = P1[:, 1] / (P1[:, 1].mean(1, keepdims=True) + 1e-3) - 1
    s2 = P2[:, 0].std(1, keepdims=True) + 1e-3
    P2[:, 0] /= s2
    P2[:, 1] = P2[:, 1] / (P2[:, 1].mean(1, keepdims=True) + 1e-3) - 1
    C = CX.copy()
    C = (C - C.mean(0)) / (C.std(0) + 1e-6)
    C = np.concatenate([C, np.log(s1), np.log(s2)], 1).astype(np.float32)
    return torch.from_numpy(P1), torch.from_numpy(P2), torch.from_numpy(C)


def net(nc):
    import torch
    import torch.nn as nn

    def tower(ch):
        return nn.Sequential(nn.Conv1d(ch, 24, 5, padding=2), nn.ReLU(), nn.Conv1d(24, 24, 5, padding=4, dilation=2), nn.ReLU(),
                             nn.Conv1d(24, 24, 5, padding=8, dilation=4), nn.ReLU(), nn.Conv1d(24, 24, 5, padding=16, dilation=8), nn.ReLU())

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.a, self.b = tower(3), tower(2)
            self.f = nn.Sequential(nn.Linear(24 * 4 + nc, 64), nn.ReLU(), nn.Linear(64, 1))

        def forward(self, x1, x2, c):
            h1, h2 = self.a(x1), self.b(x2)
            return self.f(torch.cat([h1.mean(2), h1[:, :, -10:].mean(2), h2.mean(2), h2[:, :, -20:].mean(2), c], 1)).squeeze(1)
    return Net()


def fit(X1, X2, C, y, seed):
    import torch
    torch.manual_seed(seed)
    n = len(y)
    cut = int(n * 0.9)
    m = net(C.shape[1])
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
            lf(m(X1[j], X2[j], C[j]), yt[j]).backward()
            opt.step()
        m.eval()
        with torch.no_grad():
            vl = lf(m(X1[cut:], X2[cut:], C[cut:]), yt[cut:]).item()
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
    P1, P2, CX, Y, HALF = z["P1"], z["P2"], z["CX"], z["Y"], z["HALF"]
    X1, X2, C = tensors(P1, P2, CX)
    pr(f"backtest/nq_setup_read.py - {len(Y):,} level-setup moments of 2026; the setup side wins {Y.mean():.1%}")
    res_all = []
    for tr_h, te_h, nm in ((False, True, "learn Jan-Jun -> test Jul-Dec"), (True, False, "learn Jul-Dec -> test Jan-Jun")):
        tr, te = np.flatnonzero(HALF == tr_h), np.flatnonzero(HALF == te_h)
        m, vl = fit(X1[tr], X2[tr], C[tr], Y[tr], seed=int(tr_h) + 7)
        with torch.no_grad():
            p = torch.sigmoid(m(X1[te], X2[te], C[te])).numpy()
        y = Y[te]
        conf = np.abs(p - 0.5)
        r = []
        for q in (0.0, 0.9, 0.99, 0.999):
            s = conf >= np.quantile(conf, q) if q else np.ones(len(p), bool)
            r.append(((p[s] >= 0.5) == (y[s] == 1)).mean())
        tk = p >= np.quantile(p, 0.99)
        res_all.append(r)
        pr(f"  {nm}: all {r[0]:.1%}  surest 10% {r[1]:.1%}  surest 1% {r[2]:.1%}  surest 0.1% {r[3]:.1%}   "
           f"(take only its top 1% 'setup pays': {y[tk].mean():.1%} of {tk.sum():,}; val loss {vl:.4f})")
    pr("\n  PREDICTIONS")
    pr(f"   Z1 48-52% both ways -> {'RIGHT' if all(0.48 <= r[0] <= 0.52 for r in res_all) else 'WRONG'}")
    pr(f"   Z2 surest 1% under 58% both ways -> {'RIGHT' if all(r[2] < 0.58 for r in res_all) else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
