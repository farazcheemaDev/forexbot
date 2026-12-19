"""DOES HE ENTER AT THE START OF A LEG? His entry price inside the 90 minutes around it, against race winners picked in hindsight
(2026-12-05)

s119 / s120 (his_big_picture.py, his_hour_oracle.py): his race wins (88%) and his +60-min drift (+33 points, implied hour accuracy 0.76)
are two different things - a perfect hour oracle wins only 54% of +-7 races, and a race winner picked in hindsight drifts only ~+10
in the hour. If both are true at once, his clicks sit at the START of a leg: near the best price of the surrounding stretch for his
side. This file measures that on the Exness tick mid (181 seen days):
  rank = the share of mids in [t - 30 min, t + 60 min] that are better for his side than his entry mid (0 = he entered at the best
  price of the 90 minutes, 1 = the worst); also the window [t - 30 min, t + 30 min] and the +60-min drift.
  Controls on the same days, every 1-min close + 14 s in 10:00-15:00 New York:
    R  random side;
    W  the side that wins the +-7 race (picked in HINDSIGHT - a perfect minute caller);
    WH the side that wins the race AND where the next 60 min go the same way (a perfect leg-start caller).

REGISTERED BEFORE THE FIRST RUN (2026-12-05)
  S1  His mean 90-min rank is lower (better) than W's by at least 0.05. (55%)
  S2  Random-side R ranks ~0.50; W ranks 0.40-0.47. (75%)
  S3  His share of clicks in the best tenth of the 90 minutes is under 30%. (70%)

RESULT (2026-12-04 23:30 UTC, logs/his_leg_start.txt)
  his clicks (38): 90-min rank 0.398, best tenth 8%, +60 drift +22.1; R random 0.505 / 7% / -1.1; W race winner (hindsight) 0.442 /
  11% / +8.8; WH race + hour winner (hindsight) 0.304 / 19% / +65.4. His rank vs W p 0.133 (one-sided), vs WH p 0.017. He does NOT
  pick leg starts better than a perfect minute caller (by more than noise): his entries sit between W and WH, nearer W. S1 wrong,
  S2 right, S3 right.

    python -m backtest.his_leg_start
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

LOG = ROOT / "logs" / "his_leg_start.txt"
RNG = np.random.default_rng(1207)


def asof(ts, mid, t):
    i = np.searchsorted(ts, t, "right") - 1
    return mid[i] if i >= 0 else np.nan


def rank(ts, mid, t, s, back, fwd):
    a, b = np.searchsorted(ts, t - back, "left"), np.searchsorted(ts, t + fwd, "right")
    w = mid[a:b]
    if len(w) < 50:
        return np.nan
    e = asof(ts, mid, t)
    return float(np.mean(s * (w - e) < 0))


def main():
    import backtest.his_tape as TP
    from scipy.stats import mannwhitneyu
    seen = {pd.Timestamp(k).normalize(): v for k, v in pickle.loads(TICKS.read_bytes()).items() if v is not None}
    x = TP.entries()
    his = []
    for r in x.itertuples():
        dd = seen.get(pd.Timestamp(r.d).normalize())
        if dd is None:
            continue
        ts, mid = dd[0], dd[1]
        if not (ts[0] + 1800 <= r.t <= ts[-1] - 3600):
            continue
        his.append(dict(r90=rank(ts, mid, r.t, r.s, 1800, 3600), r60=rank(ts, mid, r.t, r.s, 1800, 1800),
                        d60=r.s * (asof(ts, mid, r.t + 3600) - asof(ts, mid, r.t))))
    H = pd.DataFrame(his)
    ctl = {"R": [], "W": [], "WH": []}
    for D, dd in sorted(seen.items()):
        ts, mid = dd[0], dd[1]
        if ts[-1] < 6.5 * 3600:
            continue
        for t in RNG.choice(np.arange(30 * 60 + 14, 330 * 60 + 14, 60.0), size=60, replace=False):
            if t - 1800 < ts[0]:
                continue
            m60 = asof(ts, mid, t + 3600) - asof(ts, mid, t)
            s = int(RNG.choice([-1, 1]))
            ctl["R"].append((rank(ts, mid, t, s, 1800, 3600), rank(ts, mid, t, s, 1800, 1800), s * m60))
            up = race2(ts, mid, t, 1, 600, 7, 7)
            if up is None:
                continue
            w = 1 if up == 1 else -1
            row = (rank(ts, mid, t, w, 1800, 3600), rank(ts, mid, t, w, 1800, 1800), w * m60)
            ctl["W"].append(row)
            if np.sign(m60) == w:
                ctl["WH"].append(row)
    L = [f"backtest/his_leg_start.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; Exness tick mid, seen days; rank 0 = best price "
         "of the window for the side", "",
         f"   {'who':<36}{'n':>6}{'rank 90 min':>13}{'best tenth':>12}{'rank +-30':>11}{'+60 drift':>11}"]
    rows = {"HIM": H.to_numpy()}
    for k, v in ctl.items():
        rows[k] = np.array(v, float)
    lab = {"HIM": "his clicks", "R": "R random side", "W": "W race winner (hindsight)", "WH": "WH race + hour winner (hindsight)"}
    for k, A in rows.items():
        A = A[np.isfinite(A).all(axis=1)]
        rows[k] = A
        L.append(f"   {lab[k]:<36}{len(A):>6}{A[:, 0].mean():>13.3f}{np.mean(A[:, 0] < 0.1) * 100:>11.0f}%{A[:, 1].mean():>11.3f}"
                 f"{A[:, 2].mean():>11.1f}")
    p_w = mannwhitneyu(rows["HIM"][:, 0], rows["W"][:, 0], alternative="less").pvalue
    p_wh = mannwhitneyu(rows["HIM"][:, 0], rows["WH"][:, 0], alternative="two-sided").pvalue
    L += ["", f"   his 90-min rank vs W (one-sided, his lower): p {p_w:.3f};  vs WH (two-sided): p {p_wh:.3f}"]
    s1 = rows["W"][:, 0].mean() - rows["HIM"][:, 0].mean() >= 0.05
    s2 = abs(rows["R"][:, 0].mean() - 0.5) < 0.03 and 0.40 <= rows["W"][:, 0].mean() <= 0.47
    s3 = np.mean(rows["HIM"][:, 0] < 0.1) < 0.30
    L += ["", "PREDICTIONS",
          f"  S1 his rank below W's by >= 0.05 -> {'RIGHT' if s1 else 'WRONG'}",
          f"  S2 R ~0.50, W 0.40-0.47 -> {'RIGHT' if s2 else 'WRONG'}",
          f"  S3 his share in the best tenth under 30% -> {'RIGHT' if s3 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
