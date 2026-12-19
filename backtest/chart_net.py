"""A neural 'chart reader' trained on the market itself (s231, 2026-12-19).

The user: what he reads is on a chart, so it is in our data and a machine can learn it. The label he gets right - which way
the next swing goes - is free at every moment, so no clicks of his are needed to train. Inputs = the raw chart as he would
see it at that second (Exness USTECm 1-s grids, push_atlas, 2026): the last 120 s of the 1-s mid, the last 60 one-minute
candles (open/high/low/close + tick count), the last 24 five-minute candles; all prices relative to the current mid and
divided by X (median 90-s move over the past 30 min). Label = the +-X race from k + 2 s (600 s). Moments every 30 s,
04:30-16:10 NY. Model = three small 1-D convolutional branches + MLP (PyTorch, CPU), trained on odd months -> scored on even
months and back. Reported for all moments and calm ones (X <= 7.0); then the network's call at his clicks vs his side.
PREDICTIONS (before the run): AUC 0.49-0.52 all and calm; surest 1% under 56%; agreement with his side 45-55%.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.his_smt_metals import racex  # noqa: E402

ATLAS = ROOT / "strategy_analysis" / "data" / "push_atlas"
CACHE = ROOT / "strategy_analysis" / "data" / "chart_net_inputs.npz"
LOG = ROOT / "logs" / "chart_net.txt"
N = 12 * 3600 + 1200
K0 = 2 * 3600 + 300          # need 2 h of 5-min candles
STEP = 30


def views(m, c, ks, X):
    s1 = np.stack([m[k - 119:k + 1] for k in ks]) - m[ks][:, None]
    def bars(w, n):
        out = []
        for k in ks:
            seg = m[k - w * n + 1:k + 1].reshape(n, w)
            cc = c[k - w * n + 1:k + 1].reshape(n, w).sum(1)
            out.append(np.stack([seg[:, 0], seg.max(1), seg.min(1), seg[:, -1]], 1) - m[k])
            out[-1] = np.concatenate([out[-1], (cc / max(cc.mean(), 1))[:, None] * X[len(out) - 1]], 1)
        return np.stack(out)
    b1, b5 = bars(60, 60), bars(300, 24)
    return (s1 / X[:, None]).astype(np.float32), (b1 / X[:, None, None]).astype(np.float32), (b5 / X[:, None, None]).astype(np.float32)


def build():
    from backtest.his_decompose import trades
    T = trades()
    byday = {}
    for r in T.itertuples():
        byday.setdefault(str(pd.Timestamp(r.d).date()), []).append((int(np.floor(5.5 * 3600 + r.t)) - 1, int(r.s)))
    S1, B1, B5, Y, XX, FO, HIS = [], [], [], [], [], [], []
    for f in sorted(ATLAS.glob("*.npz")):
        z = np.load(f)
        if np.isnan(z["nq_mid"]).mean() > 0.2:
            continue
        m = pd.Series(z["nq_mid"]).ffill().bfill().to_numpy()
        c = z["nq_cnt"].astype(float)
        d90 = np.r_[np.full(90, np.nan), np.abs(m[90:] - m[:-90])]
        def xs(ks):
            return np.array([np.nanmedian(d90[k - 1800:k + 1:15]) for k in ks])
        ks = np.arange(K0, N - 700, STEP)
        X = xs(ks)
        ok = X > 0
        ks, X = ks[ok], X[ok]
        y = racex(m, ks, np.ones(len(ks)), X)
        fin = np.isfinite(y)
        ks, X, y = ks[fin], X[fin], y[fin]
        a, b, cc = views(m, c, ks, X)
        S1.append(a); B1.append(b); B5.append(cc); Y.append(y); XX.append(X)
        FO.append(np.full(len(ks), pd.Timestamp(f.stem).month % 2))
        for k, s in byday.get(f.stem, []):
            if K0 <= k < N - 700:
                Xk = xs(np.array([k]))
                if Xk[0] > 0:
                    a, b, cc = views(m, c, np.array([k]), Xk)
                    HIS.append((a[0], b[0], cc[0], s, Xk[0], pd.Timestamp(f.stem).month % 2))
        print(f.stem, len(ks), flush=True)
    np.savez_compressed(CACHE, s1=np.concatenate(S1), b1=np.concatenate(B1), b5=np.concatenate(B5), y=np.concatenate(Y),
                        X=np.concatenate(XX), fold=np.concatenate(FO),
                        hs1=np.stack([h[0] for h in HIS]), hb1=np.stack([h[1] for h in HIS]), hb5=np.stack([h[2] for h in HIS]),
                        hside=np.array([h[3] for h in HIS]), hX=np.array([h[4] for h in HIS]),
                        hfold=np.array([h[5] for h in HIS]))


def net():
    import torch
    import torch.nn as nn

    class Branch(nn.Module):
        def __init__(self, cin, L):
            super().__init__()
            self.c = nn.Sequential(nn.Conv1d(cin, 16, 5, padding=2), nn.ReLU(), nn.Conv1d(16, 16, 5, padding=2), nn.ReLU(),
                                   nn.AdaptiveAvgPool1d(4))
        def forward(self, x):
            return self.c(x).flatten(1)

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.a, self.b, self.c = Branch(1, 120), Branch(5, 60), Branch(5, 24)
            self.h = nn.Sequential(nn.Linear(16 * 4 * 3 + 1, 32), nn.ReLU(), nn.Dropout(0.2), nn.Linear(32, 1))
        def forward(self, s1, b1, b5, lx):
            z = torch.cat([self.a(s1[:, None, :]), self.b(b1.transpose(1, 2)), self.c(b5.transpose(1, 2)), lx[:, None]], 1)
            return self.h(z).squeeze(1)
    return Net()


def fit_predict(tr, te, D, epochs=4):
    import torch
    torch.manual_seed(0)
    mdl = net()
    opt = torch.optim.Adam(mdl.parameters(), 1e-3, weight_decay=1e-4)
    lossf = torch.nn.BCEWithLogitsLoss()
    T = lambda a, i: torch.from_numpy(np.clip(a[i], -20, 20))
    lx = np.log(D["X"]).astype(np.float32)
    idx = np.where(tr)[0]
    for ep in range(epochs):
        np.random.default_rng(ep).shuffle(idx)
        mdl.train()
        for j in range(0, len(idx), 1024):
            b = idx[j:j + 1024]
            opt.zero_grad()
            loss = lossf(mdl(T(D["s1"], b), T(D["b1"], b), T(D["b5"], b), torch.from_numpy(lx[b])),
                         torch.from_numpy(D["y"][b].astype(np.float32)))
            loss.backward()
            opt.step()
    mdl.eval()
    out = np.full(len(D["y"]), np.nan)
    ti = np.where(te)[0]
    with torch.no_grad():
        for j in range(0, len(ti), 4096):
            b = ti[j:j + 4096]
            out[b] = torch.sigmoid(mdl(T(D["s1"], b), T(D["b1"], b), T(D["b5"], b), torch.from_numpy(lx[b]))).numpy()
    return mdl, out


def main():
    if not CACHE.exists() or "--build" in sys.argv:
        build()
    D = dict(np.load(CACHE))
    from backtest.cross_market_reveal import auc, surest
    import torch
    L = [f"backtest/chart_net.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; {len(D['y']):,} moments, "
         f"{len(D['hside'])} of his clicks", ""]
    p = np.full(len(D["y"]), np.nan)
    models = {}
    for fo in (0, 1):
        mdl, out = fit_predict(D["fold"] != fo, D["fold"] == fo, D)
        sel = D["fold"] == fo
        p[sel] = out[sel]
        models[fo] = mdl
        print(f"fold {fo} done", flush=True)
    for lab, sel in (("ALL moments", D["X"] > 0), ("CALM (X <= 7.0)", D["X"] <= 7.0), ("very calm (X <= 5.0)", D["X"] <= 5.0)):
        a = [auc(D["y"][sel & (D["fold"] == f)], p[sel & (D["fold"] == f)]) for f in (0, 1)]
        s1, n1 = surest(D["y"][sel], p[sel])
        s5, _ = surest(D["y"][sel], p[sel], 0.05)
        L.append(f"  {lab:22s} n {int(sel.sum()):7,d} | AUC {a[0]:.3f} / {a[1]:.3f} | surest 1% {s1 * 100:5.1f}% ({n1}) | "
                 f"surest 5% {s5 * 100:5.1f}%")
    agree, agree_c, rec = [], [], []
    for i in range(len(D["hside"])):
        mdl = models[int(D["hfold"][i])]          # the model whose training excluded this click's month
        with torch.no_grad():
            q = torch.sigmoid(mdl(torch.from_numpy(D["hs1"][i:i + 1]), torch.from_numpy(D["hb1"][i:i + 1]),
                                  torch.from_numpy(D["hb5"][i:i + 1]),
                                  torch.from_numpy(np.log(D["hX"][i:i + 1]).astype(np.float32)))).item()
        a = float((q > 0.5) == (D["hside"][i] > 0))
        hs = D["hs1"][i]; hb = D["hb1"][i]
        rec.append(dict(q=q, side=int(D["hside"][i]), X=float(D["hX"][i]), mv60=float(hs[-1] - hs[-61]),
                        mv120=float(hs[-1] - hs[0]), mv5m=float(-hb[-5, 0]), mv30m=float(-hb[-30, 0])))
        agree.append(a)
        if D["hX"][i] <= 7.0:
            agree_c.append(a)
    L.append(f"  network agrees with his side {np.mean(agree) * 100:.0f}% ({len(agree)}); at his calm clicks "
             f"{np.mean(agree_c) * 100:.0f}% ({len(agree_c)})")
    R = pd.DataFrame(rec)
    R.to_csv(ROOT / "logs" / "chart_net_his_clicks.csv", index=False)
    C = R[R.X <= 7.0]
    L.append("  at his calm clicks: the network's call vs the recent move (share of clicks where the call = sign of the move)")
    for c in ("mv60", "mv120", "mv5m", "mv30m"):
        L.append(f"    {c:6s} network call = move {np.mean(np.sign(C[c]) == np.sign(C.q - 0.5)) * 100:3.0f}% | "
                 f"his side = move {np.mean(np.sign(C[c]) == C.side) * 100:3.0f}%")
    LOG.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
