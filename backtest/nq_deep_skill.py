"""BUILD THE SKILL: A NEURAL NETWORK THAT 'PRACTISES' ON 16 YEARS OF NASDAQ MINUTES, LIKE A TRADER BUILDING A READ (2026-12-14)

THE USER (2026-12-14): "build skill yourself like him ... all those years, 16 or whatever, simulations, scenarios, like real people building
skill - build it". A trader's read is learned from years of charts; here a network learns straight from the raw chart (no indicators chosen
by me) what the next +-7-point race will do, practising on past years and tested on later years it has never seen.
DATA     CME NQ continuous front-month 1-minute bars with volume, 2010-06 .. 2026-10 (strategy_analysis/data/nq_1m, Databento).
DECISION every 2nd minute 08:00-16:00 New York on weekdays (his hours: pre-market and the cash session), at a bar's close.
INPUT    the last 120 minutes, per bar: close-to-close return, high-low range, close-open body, close's place in its bar, log volume vs the
         window's median - each return scaled by the window's own volatility (the network sees the SHAPE, as a chart does); plus time of
         day and weekday. Windows that cross a contract roll or a gap > 5 minutes are skipped.
LABEL    the +-7 race from the decision bar's close over the next 60 minutes, read on 1-minute high / low; a bar that touches both levels
         is not used for learning and counts as a LOSS when scored.
NETWORK  a small dilated 1-D convolutional net (about 25k weights) -> P(up wins). Trained with early stopping on the last 10% of its
         training years.
PRACTICE walk-forward 'years of practice': learn 2010-15 -> tested 2016-17; learn 2010-17 -> 2018-19; 2010-19 -> 2020-21; 2010-21 ->
         2022-23; 2010-23 -> 2024-26 (to 2026-10). Never trained on what it is tested on.
SCORE    accuracy of its side on every decision and on its MOST CONFIDENT 1% / 0.1% (he trades rarely); points a trade at +-7 minus the
         cost: Exness's 2.16-point spread (a +-7 trade needs 65% to break even) and a futures-like 0.5 point (53.6%); against simply
         buying (NASDAQ rose in these years). At his clicks (statement + later, to 2026-10-29): does the trained read agree with his side?
REGISTERED (2026-12-14, before the run)
  K1 out-of-sample accuracy on all decisions is 49-52% in every test period                                                (85%)
  K2 the most confident 0.1% win under 60% of races and lose money at the 2.16-point spread                                (80%)
  K3 at his clicks the network agrees with his side 40-60%                                                                 (85%)
RESULT (2026-12-14, logs/nq_deep_skill.txt; 27 minutes on the CPU) - NO SKILL. K2 right; K1 and K3 wrong (in the boring direction).
  815,358 decisions; up first 48.4%, down first 48.4%, both in one bar 3.2% (more in later years: 7 points is smaller as NASDAQ rose).
  In every practice period the network's calls win exactly what 'buy always' wins in that period (50.3 vs 50.4%, 49.9 vs 50.4, 48.4 vs
  49.1, 47.1 vs 47.5, 45.3 vs 45.3): the validation loss never left 0.693 (= a coin), so it learned nothing that carries to new years.
  Its most confident calls: top 1% 50.7%, top 0.1% 51.5% (614 calls), top 0.01% 53.2% (62) - all lose money at the 2.16-point spread
  (-1.7 .. -2.1 points a trade) and about break even at a futures-like 0.5. At his 54 clicks (to 2026-10-29) it agreed with his side 20 of
  54 (37%, p 0.08): its read of the chart leans AGAINST his side, as my blind read did (s188). Sixteen years of the 1-minute chart, learned
  directly, give no read that wins the next +-7 points.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "nq_deep_skill.txt"
CACHE = ROOT / "strategy_analysis" / "data" / "nq_deep_skill.npz"
W, H, K = 120, 60, 7.0
FOLDS = [(2016, 2017), (2018, 2019), (2020, 2021), (2022, 2023), (2024, 2026)]


@njit(cache=True)
def race(h, l, c, ok, H, K):
    n = len(c)
    out = np.full(n, -1, np.int8)                  # 1 up first, 0 down first, 2 both in one bar, -1 unresolved / unusable
    for i in range(n - H):
        if not ok[i]:
            continue
        e = c[i]
        for j in range(i + 1, i + H + 1):
            if not ok[j]:
                break
            u = h[j] >= e + K
            d = l[j] <= e - K
            if u and d:
                out[i] = 2
                break
            if u:
                out[i] = 1
                break
            if d:
                out[i] = 0
                break
    return out


def build():
    from backtest.nq_noise import load_nq
    d = load_nq()
    ts = d.ts_event
    o, h, l, c, v = (d[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
    inst = d.instrument_id.to_numpy()
    gap = np.r_[np.inf, np.diff(ts.astype("int64").to_numpy()) / 6e10]
    cont = (gap <= 5) & (np.r_[False, inst[1:] == inst[:-1]])      # bar i continues bar i-1 (same contract, no long gap)
    # 'ok' for the label path: the path bar continues the previous one
    lab = race(h, l, c, cont, H, K)
    ret = np.r_[0.0, np.diff(np.log(c))] * 1e4
    rng = (h - l) / c * 1e4
    body = (c - o) / c * 1e4
    place = np.where(h > l, (c - l) / np.maximum(h - l, 1e-9), 0.5)
    lv = np.log1p(v)
    F = np.stack([ret, rng, body, place, lv], 1).astype(np.float32)
    # a window ending at i is valid if all of its 120 bars continue each other
    run = np.zeros(len(c), np.int32)
    k = 0
    for i in range(len(c)):
        k = k + 1 if cont[i] else 0
        run[i] = k
    ny = ts.dt.tz_convert("America/New_York")
    mod = (ny.dt.hour * 60 + ny.dt.minute).to_numpy()
    dow = ny.dt.dayofweek.to_numpy()
    yr = ny.dt.year.to_numpy()
    dec = (mod >= 8 * 60) & (mod < 16 * 60) & (dow < 5) & (run >= W) & (mod % 2 == 0) & ((lab == 0) | (lab == 1) | (lab == 2))
    idx = np.flatnonzero(dec)
    np.savez_compressed(CACHE, F=F, idx=idx, lab=lab[idx], mod=mod[idx], dow=dow[idx], yr=yr[idx], c=c[idx],
                        ts=ts.astype("int64").to_numpy()[idx])
    return dict(F=F, idx=idx, lab=lab[idx], mod=mod[idx], dow=dow[idx], yr=yr[idx], c=c[idx], ts=ts.astype("int64").to_numpy()[idx])


def load():
    if CACHE.exists():
        z = np.load(CACHE)
        return {k: z[k] for k in z.files}
    return build()


def windows(F, ends):
    """(n, 5, W) normalised windows ending at bar index `ends`."""
    import torch
    off = np.arange(-W + 1, 1)
    X = F[ends[:, None] + off[None, :]]                              # n, W, 5
    r = X[:, :, 0]
    s = r.std(1, keepdims=True) + 1e-3
    X = X.copy()
    X[:, :, 0] = r / s
    X[:, :, 1] = X[:, :, 1] / s
    X[:, :, 2] = X[:, :, 2] / s
    X[:, :, 3] = X[:, :, 3] - 0.5
    lv = X[:, :, 4]
    X[:, :, 4] = lv - np.median(lv, 1, keepdims=True)
    return torch.from_numpy(np.ascontiguousarray(X.transpose(0, 2, 1)))


def ctx(mod, dow):
    import torch
    a = 2 * np.pi * mod / 1440
    return torch.from_numpy(np.stack([np.sin(a), np.cos(a), (mod - 720) / 480, dow / 4 - 0.5], 1).astype(np.float32))


def net():
    import torch.nn as nn

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.c = nn.Sequential(nn.Conv1d(5, 32, 5, padding=2), nn.ReLU(),
                                   nn.Conv1d(32, 32, 5, padding=4, dilation=2), nn.ReLU(),
                                   nn.Conv1d(32, 32, 5, padding=8, dilation=4), nn.ReLU(),
                                   nn.Conv1d(32, 32, 5, padding=16, dilation=8), nn.ReLU())
            self.f = nn.Sequential(nn.Linear(32 * 2 + 4, 64), nn.ReLU(), nn.Linear(64, 1))

        def forward(self, x, z):
            import torch
            h = self.c(x)
            h = torch.cat([h.mean(2), h[:, :, -1], z], 1)
            return self.f(h).squeeze(1)
    return Net()


def train(D, tr, va, seed):
    import torch
    torch.manual_seed(seed)
    np.random.seed(seed)
    m = net()
    opt = torch.optim.Adam(m.parameters(), lr=1e-3)
    lossf = torch.nn.BCEWithLogitsLoss()
    yt = torch.from_numpy((D["lab"][tr] == 1).astype(np.float32))
    best, bstate, bad = 1e9, None, 0
    Xv, Zv = windows(D["F"], D["idx"][va]), ctx(D["mod"][va], D["dow"][va])
    yv = torch.from_numpy((D["lab"][va] == 1).astype(np.float32))
    for ep in range(4):
        m.train()
        perm = np.random.permutation(len(tr))
        for b in range(0, len(perm), 2048):
            j = perm[b:b + 2048]
            x, z = windows(D["F"], D["idx"][tr[j]]), ctx(D["mod"][tr[j]], D["dow"][tr[j]])
            opt.zero_grad()
            loss = lossf(m(x, z), yt[j])
            loss.backward()
            opt.step()
        m.eval()
        with torch.no_grad():
            vl = float(np.mean([lossf(m(Xv[i:i + 8192], Zv[i:i + 8192]), yv[i:i + 8192]).item() for i in range(0, len(va), 8192)]))
        if vl < best - 1e-5:
            best, bstate, bad = vl, {k: t.clone() for k, t in m.state_dict().items()}, 0
        else:
            bad += 1
            if bad >= 1:
                break
    m.load_state_dict(bstate)
    return m, best


def predict(m, D, ix):
    import torch
    out = []
    m.eval()
    with torch.no_grad():
        for i in range(0, len(ix), 8192):
            j = ix[i:i + 8192]
            out.append(torch.sigmoid(m(windows(D["F"], D["idx"][j]), ctx(D["mod"][j], D["dow"][j]))).numpy())
    return np.concatenate(out)


def score(p, lab, cost):
    side = np.where(p >= 0.5, 1, 0)
    win = (lab == side) & (lab != 2)
    pts = np.where(win, K, -K) - cost
    return win.mean(), pts.mean()


def main():
    import torch
    torch.set_num_threads(4)
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    t0 = time.time()
    D = load()
    n = len(D["idx"])
    pr(f"backtest/nq_deep_skill.py - {n:,} decisions 2010-2026 (every 2nd minute 08:00-16:00 New York); labels: up first "
       f"{(D['lab'] == 1).mean():.1%}, down first {(D['lab'] == 0).mean():.1%}, both in one bar {(D['lab'] == 2).mean():.1%}  "
       f"[{time.time() - t0:.0f}s]")
    allp = np.full(n, np.nan)
    models = {}
    pr(f"\n  {'practice (learn -> test)':<28}{'tested':>9}{'all calls':>11}{'top 1%':>9}{'top 0.1%':>10}{'buy always':>12}"
       f"{'pts/trade top 0.1% (2.16 / 0.5 cost)':>40}")
    for a, b in FOLDS:
        trv = np.flatnonzero(D["yr"] < a)
        cut = int(len(trv) * 0.9)
        tr, va = trv[:cut], trv[cut:]
        tr = tr[D["lab"][tr] != 2]
        va = va[D["lab"][va] != 2]
        te = np.flatnonzero((D["yr"] >= a) & (D["yr"] <= b))
        m, vl = train(D, tr, va, seed=a)
        models[(a, b)] = m
        p = predict(m, D, te)
        allp[te] = p
        lab = D["lab"][te]
        acc_all, _ = score(p, lab, 2.16)
        conf = np.abs(p - 0.5)
        res = []
        for q in (0.99, 0.999):
            s = conf >= np.quantile(conf, q)
            res.append(score(p[s], lab[s], 2.16) + score(p[s], lab[s], 0.5)[1:])
        buy = ((lab == 1)).mean()
        pr(f"  2010-{a - 1} -> {a}-{b:<12}{len(te):>9,}{acc_all:>10.1%}{res[0][0]:>9.1%}{res[1][0]:>10.1%}{buy:>12.1%}"
           f"{res[1][1]:>+22.2f} / {res[1][2]:+.2f}   (val loss {vl:.4f}) [{time.time() - t0:.0f}s]")
    # pooled out-of-sample
    te = np.flatnonzero(np.isfinite(allp))
    p, lab = allp[te], D["lab"][te]
    conf = np.abs(p - 0.5)
    pr("\n  ALL OUT-OF-SAMPLE YEARS 2016-2026 pooled")
    for q, nm in ((0.0, "every decision"), (0.9, "top 10%"), (0.99, "top 1%"), (0.999, "top 0.1%"), (0.9999, "top 0.01%")):
        s = conf >= np.quantile(conf, q) if q else np.ones(len(p), bool)
        acc, pts = score(p[s], lab[s], 2.16)
        _, pts2 = score(p[s], lab[s], 0.5)
        longs = (p[s] >= 0.5).mean()
        lb = (lab[s] == 1).mean()
        pr(f"   {nm:<15} n {s.sum():>9,}  wins {acc:6.1%}  (its calls {longs:.0%} buys; buying there wins {lb:.1%})  "
           f"pts a trade {pts:+.2f} at 2.16 / {pts2:+.2f} at 0.5")
    # his clicks
    from backtest.his_decompose import trades
    X = trades()
    X["utc"] = pd.to_datetime(X.utc)
    from backtest.nq_noise import load_nq
    import torch
    pr("\n  AT HIS CLICKS (the read of the last complete minute before each click, by the model that never saw that period)")
    tsall = load_nq().ts_event.astype("int64").to_numpy()
    agree, n_his = [], 0
    for x in X.itertuples():
        u = pd.Timestamp(x.utc).tz_localize("UTC").value
        if u > tsall[-1]:
            continue
        j = np.searchsorted(tsall, u - 60 * 10**9, "right") - 1        # the 1-minute bar that had closed before the click
        y = pd.Timestamp(x.utc).year
        fold = [f for f in FOLDS if f[0] <= y <= f[1]]
        if j < W or not fold:
            continue
        ny = pd.Timestamp(tsall[j]).tz_localize("UTC").tz_convert("America/New_York")
        with torch.no_grad():
            pp = torch.sigmoid(models[fold[0]](windows(D["F"], np.array([j])), ctx(np.array([ny.hour * 60 + ny.minute]),
                                                                                    np.array([ny.dayofweek])))).item()
        n_his += 1
        agree.append(int((pp >= 0.5) == (x.s > 0)))
    if n_his:
        from scipy.stats import binomtest
        w = sum(agree)
        pr(f"   {n_his} of his clicks: the network agrees with his side {w} of {n_his} = {w / n_his:.0%}  (p {binomtest(w, n_his).pvalue:.2f})")
    pr("\n  PREDICTIONS")
    fold_acc = []
    for a, b in FOLDS:
        s = (D["yr"] >= a) & (D["yr"] <= b)
        fold_acc.append(score(allp[s], D["lab"][s], 2.16)[0])
    pr(f"   K1 all-decision accuracy 49-52% every period -> {'RIGHT' if all(0.49 <= x <= 0.52 for x in fold_acc) else 'WRONG'} "
       f"({', '.join(f'{x:.1%}' for x in fold_acc)})")
    s = conf >= np.quantile(conf, 0.999)
    acc, pts = score(p[s], lab[s], 2.16)
    pr(f"   K2 top 0.1% < 60% and losing at 2.16 -> {'RIGHT' if acc < 0.6 and pts < 0 else 'WRONG'} ({acc:.1%}, {pts:+.2f})")
    if n_his:
        pr(f"   K3 agrees with him 40-60% -> {'RIGHT' if 0.4 <= w / n_his <= 0.6 else 'WRONG'} ({w / n_his:.0%})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
