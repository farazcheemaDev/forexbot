"""s151 - Learn the read from the MARKET, not from his 57 trades: a neural net on the raw NASDAQ tick stream (2026-12-11)

WHY  The user (2026-12-11): he trades alone from his own screen - no source, no group. Then what he reads is on his screen: his
  broker's price = Exness + a constant (s54, corr 0.992), and we hold every Exness tick of 225 days. Every earlier search used
  hand-made features or learned from his 57 trades - far too few to learn a skill a person built over thousands of hours. Untried:
  learn the next-move shape from the market itself (about half a million moments, no hand-made features), then ask whether the
  model sees what he sees at his clicks.
DATA   backtest.his_decompose.ticks(): Exness USTECm ticks, 09:30-19:30 New York, 225 days 2026-01..11. Per day, per second: the mid
  (forward-filled) and the tick count (the pace he sees on screen).
INPUT  at second t: (a) the last 180 s, one value a second: mid minus the mid at t (points / 10) and ticks that second / the day's
  median; (b) the last 20 minutes in 30-s steps: the same two values. No other features.
LABEL  +7 before -7 within 600 s on the mid (up / down / neither), as in every study of him.
SPLIT  by day, in time order: first 60% of days train, next 20% validation (early stop), last 20% TEST. Sample every 15 s from 10:00
  New York; the 20 minutes either side of each of his clicks are never sampled (his moments are only ever scored).
MODEL  a small 1-D convolutional net on (a) + a dense layer on (b), 3 classes, cross-entropy, Adam, up to 6 epochs, best validation.
READS  test: AUC of P(up) - P(down) on resolved races; win rate of the top 5% / 1% most confident calls traded on the sign.
  his clicks: does the sign agree with his side; is the model's confidence at his clicks higher than at same-sitting controls.
REGISTERED (2026-12-11, before the run)
  N1 test AUC 0.49-0.53                                                       (75%)
  N2 the top 1% of test calls win 47-56% of races                              (75%)
  N3 at his clicks the sign agrees with his side 40-62%                        (80%)
  N4 his clicks are no more 'confident' than controls (rank 0.40-0.60)         (70%)

RESULT (2026-12-11, logs/his_tape_net.txt; train 298,263 / val 100,036 / test 97,404 moments) - THE READ IS NOT IN THE PRICE +
  PACE STREAM. Validation AUC 0.511 after one epoch, falling with training (0.503 by epoch 6: memorising noise). Test AUC 0.502;
  the most confident 5% / 1% of calls win 51.9% / 53.4% of races. At his 47 clicks the model's direction agrees with his side 55%
  (p 0.56), its confidence there is ordinary (rank 0.50), and it gives his side 49.6% to win - against his 86%. N1-N4 right.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from scipy import stats

from backtest.his_decompose import trades, ticks
from backtest.his_burst_phase import grid, T_END

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_tape_net.txt"
W1, W2, S2 = 180, 40, 30
T0 = 1800
STEP = 15


def day_arrays(v):
    ts, mid = v[0], v[1]
    g = grid(ts, mid)[:T_END + 1].astype(np.float32)
    sec = np.floor(ts).astype(np.int64)
    sec = sec[(sec >= 0) & (sec <= T_END)]
    cnt = np.bincount(sec, minlength=T_END + 1).astype(np.float32)
    med = np.median(cnt[cnt > 0]) if np.any(cnt > 0) else 1.0
    return g, cnt / max(med, 1.0)


def races(g, idx):
    out = np.full(len(idx), 2, np.int64)
    for k, t in enumerate(idx):
        p = g[t + 1:t + 601] - g[t]
        up, dn = np.flatnonzero(p >= 7), np.flatnonzero(p <= -7)
        if len(up) and (not len(dn) or up[0] < dn[0]):
            out[k] = 0
        elif len(dn):
            out[k] = 1
    return out


def window(g, c, t):
    a = (g[t - W1 + 1:t + 1] - g[t]) / 10.0
    b = c[t - W1 + 1:t + 1]
    lo = t - W2 * S2
    cg = g[lo:t + 1:S2]
    cc = c[lo + 1:t + 1].reshape(W2, S2).mean(1)
    return np.stack([a, b]), np.stack([(cg[1:] - g[t]) / 10.0, cc])


class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.f = nn.Sequential(nn.Conv1d(2, 32, 7, padding=3), nn.ReLU(), nn.Conv1d(32, 32, 7, stride=2, padding=3), nn.ReLU(),
                               nn.Conv1d(32, 64, 5, stride=2, padding=2), nn.ReLU(), nn.Conv1d(64, 64, 5, stride=2, padding=2), nn.ReLU())
        self.c = nn.Sequential(nn.Flatten(), nn.Linear(2 * W2, 64), nn.ReLU())
        self.h = nn.Sequential(nn.Linear(128 + 64, 64), nn.ReLU(), nn.Dropout(0.2), nn.Linear(64, 3))

    def forward(self, a, b):
        z = self.f(a)
        z = torch.cat([z.mean(2), z.amax(2)], 1)
        return self.h(torch.cat([z, self.c(b)], 1))


def batches(D, items, bs, shuffle, rng):
    order = rng.permutation(len(items)) if shuffle else np.arange(len(items))
    for i in range(0, len(order), bs):
        sel = [items[j] for j in order[i:i + bs]]
        A = np.empty((len(sel), 2, W1), np.float32)
        B = np.empty((len(sel), 2, W2), np.float32)
        y = np.empty(len(sel), np.int64)
        for k, (d, t, lab) in enumerate(sel):
            A[k], B[k] = window(*D[d], t)
            y[k] = lab
        yield torch.from_numpy(np.nan_to_num(A)), torch.from_numpy(np.nan_to_num(B)), torch.from_numpy(y)


def predict(net, D, items, rng):
    net.eval()
    out = []
    with torch.no_grad():
        for A, B, _ in batches(D, items, 2048, False, rng):
            out.append(torch.softmax(net(A, B), 1).numpy())
    return np.concatenate(out) if out else np.zeros((0, 3))


def auc(score, y):
    m = y < 2
    s, up = score[m], (y[m] == 0)
    r = stats.rankdata(s)
    n1, n0 = up.sum(), (~up).sum()
    return (r[up].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    torch.manual_seed(151)
    rng = np.random.default_rng(151)
    X, TK = trades(), ticks()
    days = sorted(TK)
    D = {d: day_arrays(TK[d]) for d in days}
    clicks = {}
    for r in X.itertuples():
        clicks.setdefault(r.d, []).append((int(r.t), int(r.s)))
    n = len(days)
    split = {d: ("train" if i < 0.6 * n else "val" if i < 0.8 * n else "test") for i, d in enumerate(days)}
    items = {"train": [], "val": [], "test": []}
    for d in days:
        g, c = D[d]
        cl = [t for t, _ in clicks.get(d, [])]
        idx = np.array([t for t in range(T0, T_END - 700, STEP) if not any(abs(t - x) <= 1200 for x in cl)
                        and np.isfinite(g[t - W2 * S2:t + 601]).all()])
        if not len(idx):
            continue
        lab = races(g, idx)
        items[split[d]] += [(d, int(t), int(y)) for t, y in zip(idx, lab)]
    for k, v in items.items():
        y = np.array([x[2] for x in v])
        pr(f"{k}: {len(v)} samples, up {np.mean(y == 0) * 100:.1f}%  down {np.mean(y == 1) * 100:.1f}%  neither {np.mean(y == 2) * 100:.1f}%")
    net = Net()
    opt = torch.optim.Adam(net.parameters(), 1e-3, weight_decay=1e-4)
    lossf = nn.CrossEntropyLoss()
    best, best_state = -1, None
    yv = np.array([x[2] for x in items["val"]])
    for ep in range(6):
        net.train()
        tot = 0.0
        for A, B, y in batches(D, items["train"], 512, True, rng):
            opt.zero_grad()
            l = lossf(net(A, B), y)
            l.backward()
            opt.step()
            tot += float(l) * len(y)
        pv = predict(net, D, items["val"], rng)
        av = auc(pv[:, 0] - pv[:, 1], yv)
        pr(f"epoch {ep + 1}: train loss {tot / len(items['train']):.4f}  validation AUC {av:.4f}")
        if av > best:
            best, best_state = av, {k: v.clone() for k, v in net.state_dict().items()}
    net.load_state_dict(best_state)
    yt = np.array([x[2] for x in items["test"]])
    pt = predict(net, D, items["test"], rng)
    sc = pt[:, 0] - pt[:, 1]
    pr(f"\nTEST ({len(yt)} moments on the last 20% of days): AUC {auc(sc, yt):.4f}")
    m = yt < 2
    for q in (0.05, 0.01):
        cut = np.quantile(np.abs(sc), 1 - q)
        sel = (np.abs(sc) >= cut) & m
        win = ((sc[sel] > 0) & (yt[sel] == 0)) | ((sc[sel] < 0) & (yt[sel] == 1))
        pr(f"  top {q * 100:.0f}% most confident calls: win {win.mean() * 100:.1f}% of {sel.sum()} resolved races")
    # his clicks
    hi, ci = [], []
    for d, cl in clicks.items():
        if d not in D:
            continue
        g, _ = D[d]
        for t, s in cl:
            if t < T0 or t > T_END - 700 or not np.isfinite(g[t - W2 * S2:t + 1]).all():
                continue
            hi.append((d, t, s))
            for mm in rng.choice([k for k in range(-20, 21) if abs(k) >= 2], 20, replace=False):
                j = t + 60 * int(mm)
                if T0 <= j <= T_END - 700 and np.isfinite(g[j - W2 * S2:j + 1]).all():
                    ci.append((d, j, s))
    ph = predict(net, D, [(d, t, 0) for d, t, _ in hi], rng)
    pc = predict(net, D, [(d, t, 0) for d, t, _ in ci], rng)
    sh, scn = ph[:, 0] - ph[:, 1], pc[:, 0] - pc[:, 1]
    side = np.array([s for _, _, s in hi])
    agree = np.sign(sh) == side
    pr(f"\nHIS CLICKS ({len(hi)}): the model's direction agrees with his side {agree.sum()} of {len(hi)} = {agree.mean() * 100:.0f}%"
       f"  (binomial p {stats.binomtest(int(agree.sum()), len(hi), 0.5).pvalue:.2f})")
    rk = np.mean([(np.abs(scn) < x).mean() for x in np.abs(sh)])
    pr(f"  confidence at his clicks vs same-sitting controls: rank {rk:.2f} (0.5 = ordinary)")
    pr(f"  P(his side wins) per the model: his clicks mean {np.mean(np.where(side > 0, ph[:, 0], ph[:, 1])):.3f}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
