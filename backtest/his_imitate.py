"""TRAIN THE NETWORK ON HIS CLICKS: can it learn to copy his side, and does a copy of his side win on its own? (2026-12-14)

THE USER (2026-12-14), after nq_deep_skill.py: "train it on his clicks instead".
FEW EXAMPLES  he has ~54 NASDAQ clicks inside the CME data (to 2026-10-29); a network trained on 54 examples memorises them. So: the
         network that practised on 2010-2023 (nq_deep_skill's architecture, retrained here on 2010-2023 only; it never saw 2026) is the
         'eyes' - it turns the last 2 hours of the 1-minute chart into 68 numbers - and only a small, heavily regularised layer on top
         learns HIS side from those numbers (logistic regression; also nearest neighbours).
TEST     leave one SITTING out (his clicks within 10 minutes of each other are one sitting): the copy guesses each sitting's sides without
         having seen them. Yardstick: always guessing his more common side.
ON ITS OWN  the copy trained on all his clicks then calls every 2026 decision (every 2nd minute 08:00-16:00 New York, Jan-Oct 2026, the
         +-7 race on NQ minutes); all calls and its most confident 1% / 5%.
REGISTERED (2026-12-14, before the run)
  I1 leave-one-sitting-out accuracy at most 10 points above the always-majority yardstick                                 (85%)
  I2 on its own the copy wins 45-55% of 2026 races, its most confident 1% included                                         (85%)
RESULT (2026-12-14, logs/his_imitate.txt) - THE COPY LEARNS NOTHING. I1 right; I2 'wrong' only because 2026's base is low (many minutes
  touch both +-7 levels at NASDAQ's 2026 price, counted as losses: buy-always wins 42.7%).
  54 clicks, 36 sittings, he bought 48% (yardstick 52%). Guessing his side on sittings it never saw: nearest-5 57% (p 0.34), nearest-9
  54%, logistic 39% and 30% - the logistic's below-chance score is the leave-one-group-out base-rate trap (s3: holding a sitting of buys
  out tilts the training set to sells), not anti-skill. On its own over 2026 (50,186 decisions): 43.2% vs 42.7% for buy-always (-3.11
  points a trade after the spread); its most confident 1% 36.3% (-4.08). His side cannot be learned from the chart the network sees.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from backtest import nq_deep_skill as N

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_imitate.txt"
MODEL = ROOT / "strategy_analysis" / "data" / "nq_deep_skill_2010_2023.pt"


def encoder(D):
    import torch
    m = N.net()
    if MODEL.exists():
        m.load_state_dict(torch.load(MODEL))
        return m
    trv = np.flatnonzero(D["yr"] < 2024)
    cut = int(len(trv) * 0.9)
    tr, va = trv[:cut], trv[cut:]
    m, _ = N.train(D, tr[D["lab"][tr] != 2], va[D["lab"][va] != 2], seed=2024)
    torch.save(m.state_dict(), MODEL)
    return m


def embed(m, D, ends, mod, dow):
    import torch
    with torch.no_grad():
        x, z = N.windows(D["F"], ends), N.ctx(mod, dow)
        h = m.c(x)
        e = torch.cat([h.mean(2), h[:, :, -1], z], 1)
        p = torch.sigmoid(m.f(e).squeeze(1))
    return e.numpy(), p.numpy()


def main():
    from scipy.stats import binomtest
    from sklearn.linear_model import LogisticRegression
    from sklearn.neighbors import KNeighborsClassifier
    from sklearn.preprocessing import StandardScaler
    from backtest.his_decompose import trades
    from backtest.nq_noise import load_nq
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    D = N.load()
    m = encoder(D)
    m.eval()
    tsall = load_nq().ts_event
    tsn = tsall.astype("int64").to_numpy()
    X = trades()
    X["utc"] = pd.to_datetime(X.utc)
    X = X[X.utc >= "2026-01-01"].sort_values("utc").reset_index(drop=True)
    rows = []
    for x in X.itertuples():
        u = pd.Timestamp(x.utc).tz_localize("UTC").value
        if u > tsn[-1]:
            continue
        j = np.searchsorted(tsn, u - 60 * 10**9, "right") - 1
        ny = tsall.iloc[j].tz_convert("America/New_York")
        rows.append(dict(utc=x.utc, s=int(x.s), j=j, mod=ny.hour * 60 + ny.minute, dow=ny.dayofweek))
    C = pd.DataFrame(rows)
    sit = (C.utc.diff().dt.total_seconds().fillna(1e9) > 600).cumsum().to_numpy()
    E, P0 = embed(m, D, C.j.to_numpy(), C["mod"].to_numpy(), C.dow.to_numpy())
    y = (C.s > 0).astype(int).to_numpy()
    maj = max(y.mean(), 1 - y.mean())
    pr(f"backtest/his_imitate.py - {len(C)} of his clicks in the CME data (2026-01 .. 2026-10-29), {sit.max()} sittings; he bought "
       f"{y.mean():.0%}; always guessing his more common side = {maj:.0%}")
    pr(f"  the 2010-2023 network's own read at his clicks agrees with him {((P0 >= 0.5) == (y == 1)).mean():.0%}")
    res = {}
    for nm, mk in (("logistic, strong", lambda: LogisticRegression(C=0.05, max_iter=2000)),
                   ("logistic, medium", lambda: LogisticRegression(C=0.5, max_iter=2000)),
                   ("nearest 5", lambda: KNeighborsClassifier(5)),
                   ("nearest 9", lambda: KNeighborsClassifier(9))):
        pred = np.zeros(len(y))
        for g in np.unique(sit):
            te = sit == g
            tr = ~te
            if len(np.unique(y[tr])) < 2:
                pred[te] = y[tr][0]
                continue
            sc = StandardScaler().fit(E[tr])
            clf = mk().fit(sc.transform(E[tr]), y[tr])
            pred[te] = clf.predict(sc.transform(E[te]))
        acc = (pred == y).mean()
        res[nm] = acc
        pr(f"  copy '{nm:<17}': guesses his side on unseen sittings {int((pred == y).sum())}/{len(y)} = {acc:.0%}  "
           f"(p vs 50% {binomtest(int((pred == y).sum()), len(y)).pvalue:.2f}; yardstick {maj:.0%})")
    best = max(res, key=res.get)
    # on its own: the copy (strong logistic, all clicks) calls every 2026 decision
    sc = StandardScaler().fit(E)
    clf = LogisticRegression(C=0.05, max_iter=2000).fit(sc.transform(E), y)
    te = np.flatnonzero(D["yr"] == 2026)
    probs = []
    for i in range(0, len(te), 8192):
        k = te[i:i + 8192]
        e, _ = embed(m, D, D["idx"][k], D["mod"][k], D["dow"][k])
        probs.append(clf.predict_proba(sc.transform(e))[:, 1])
    p = np.concatenate(probs)
    lab = D["lab"][te]
    pr(f"\n  ON ITS OWN, every 2026 decision ({len(te):,}; 'buy always' wins {(lab == 1).mean():.1%}):")
    conf = np.abs(p - 0.5)
    for q, nmq in ((0.0, "all calls"), (0.95, "most confident 5%"), (0.99, "most confident 1%")):
        s = conf >= np.quantile(conf, q) if q else np.ones(len(p), bool)
        side = (p[s] >= 0.5).astype(int)
        win = ((lab[s] == side) & (lab[s] != 2)).mean()
        pts = np.mean(np.where((lab[s] == side) & (lab[s] != 2), 7, -7) - 2.16)
        pr(f"   {nmq:<18} n {s.sum():>7,}  wins {win:.1%}  ({side.mean():.0%} buys)  points a trade after the spread {pts:+.2f}")
    s1 = conf >= np.quantile(conf, 0.99)
    w1 = ((lab[s1] == (p[s1] >= 0.5)) & (lab[s1] != 2)).mean()
    wall = ((lab == (p >= 0.5)) & (lab != 2)).mean()
    pr("\n  PREDICTIONS")
    pr(f"   I1 best copy <= yardstick + 10 points -> {'RIGHT' if res[best] <= maj + 0.10 else 'WRONG'} (best {best} {res[best]:.0%} vs {maj:.0%})")
    pr(f"   I2 on its own 45-55% (top 1% included) -> {'RIGHT' if 0.45 <= wall <= 0.55 and 0.45 <= w1 <= 0.55 else 'WRONG'} "
       f"({wall:.1%}; top 1% {w1:.1%})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
