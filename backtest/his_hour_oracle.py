"""HOW MUCH OF HIS 88% IS 'KNOWING THE NEXT HOUR'? A noisy-oracle decomposition (2026-12-05)

s119 (his_big_picture.py) found his side still right an HOUR after the click (first click of each sitting +39.5 points at +60 min,
23 of 30). Two stories fit: (H) he holds a view on the next hour's direction and the +7 is its first slice; (M) he reads the next
minute and the hour drift is a by-product. This file asks what an hour view alone would buy, on the Exness tick mid:
  at every 1-minute close + 14 s, 10:00-15:00 New York (his clicks sit 10-16 s after a close, s73), on the 181 seen + 44 fresh tick days,
  H = sign(mid(t + 60 min) - mid(t)); an ORACLE with accuracy p takes side H with probability p, the other side otherwise;
  measured: the +-7 race on the mid within 10 min (his measure; he wins 88%), and the side's +60 min drift.
  p = 0.5 .. 1.0. Then: his own +60 drift on the same tick mid implies an hour accuracy p_hat = 0.5 + drift / (2 E|m60|) (E|m60| at
  the same clock times on the same days); the oracle's race at p_hat is what the hour view explains of his 88%.
  Also: the same with his entry habit added (the last 3 s moved >= 0.25 against the side, s114), to see if the pullback adds to an
  hour view.

REGISTERED BEFORE THE FIRST RUN (2026-12-05)
  O1  A PERFECT hour oracle wins the +-7 race 70-85% of the time (the hour's first 7 points are mostly its direction). (65%)
  O2  His +60 drift implies p_hat 0.65-0.85. (65%)
  O3  At p_hat the oracle wins 58-70% of races - the hour view explains under half of his 38-point excess over 50%. (60%)
  O4  The pullback habit adds under 3 points of race win at any p. (75%)

RESULT (2026-12-04 23:29 UTC, logs/his_hour_oracle.txt)
  A PERFECT hour oracle wins only 54.4% of +-7 races (seen) / 53.7% (fresh): the hour's direction says almost nothing about its first
  7 points. His +60 drift (+33.0 on the tick mid, 41 clicks; first clicks +37.2, 77% his way) implies p_hat 0.76 (se 0.11, 0.53-0.99);
  an oracle at 0.76 wins 52.0% - an hour view explains about 5% of his excess over 50%. The pullback habit adds at most +1.7 points.
  So his 88% is a MINUTE edge; whatever hour tilt he has is a separate, weaker thing. O1 wrong, O2 right, O3 wrong, O4 right.

    python -m backtest.his_hour_oracle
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

FRESH = ROOT / "strategy_analysis" / "data" / "fresh" / "ustec_tick_days_fresh.pkl"
LOG = ROOT / "logs" / "his_hour_oracle.txt"
PS = [0.5, 0.6, 0.7, 0.75, 0.8, 0.9, 1.0]
RNG = np.random.default_rng(1206)


def asof(ts, mid, t):
    i = np.searchsorted(ts, t, "right") - 1
    return mid[i] if i >= 0 else np.nan


def moments(ts, mid):
    """(t, m60, pull3_up) at every minute close + 14 s, 10:00-15:00 New York; pull3_up = mid(t) - mid(t - 3)."""
    out = []
    if len(ts) < 1000 or ts[-1] < 6.5 * 3600:
        return out
    for t in np.arange(30 * 60 + 14, 330 * 60 + 14, 60.0):
        a, b, c = asof(ts, mid, t), asof(ts, mid, t + 3600), asof(ts, mid, t - 3)
        if np.isfinite(a) and np.isfinite(b) and np.isfinite(c) and b != a:
            out.append((t, b - a, a - c))
    return out


def run_days(days):
    rows = []
    for D, dd in sorted(days.items()):
        ts, mid = dd[0], dd[1]
        for t, m60, p3 in moments(ts, mid):
            up = race2(ts, mid, t, 1, 600, 7, 7)
            dn = race2(ts, mid, t, -1, 600, 7, 7)
            rows.append(dict(d=D, t=t, m60=m60, p3=p3, up=up, dn=dn))
    return pd.DataFrame(rows)


def oracle(R: pd.DataFrame, p: float, pull=False):
    H = np.sign(R.m60.to_numpy())
    side = np.where(RNG.random(len(R)) < p, H, -H)
    w = np.where(side > 0, R.up.to_numpy(dtype=object), R.dn.to_numpy(dtype=object))
    keep = np.array([v is not None and v == v for v in w])
    if pull:
        keep &= (side * R.p3.to_numpy() <= -0.25)
    wins = np.array([float(v) for v in w[keep]])
    drift = (side * R.m60.to_numpy())[keep]
    return wins.mean(), drift.mean(), len(wins)


def main():
    import backtest.his_tape as TP
    seen = {pd.Timestamp(k).normalize(): v for k, v in pickle.loads(TICKS.read_bytes()).items() if v is not None}
    fresh = {pd.Timestamp(k).normalize(): v for k, v in pickle.loads(FRESH.read_bytes()).items() if v is not None}
    L = [f"backtest/his_hour_oracle.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; +-7 race on the Exness mid, 10 min; "
         "moments = every 1-min close + 14 s, 10:00-15:00 New York", ""]
    res = {}
    for tag, days in (("seen", seen), ("fresh", fresh)):
        R = run_days(days)
        res[tag] = R
        e60 = R.m60.abs().mean()
        L.append(f"{tag}: {R.d.nunique()} days, {len(R)} moments, E|move over the next 60 min| = {e60:.1f} points")
        L.append(f"   {'p':>5}{'race won':>10}{'+60 drift':>11}{'n':>8}   with his pullback (last 3 s >= 0.25 against): race / n")
        for p in PS:
            w, dr, n = oracle(R, p)
            wp, _, npull = oracle(R, p, pull=True)
            L.append(f"   {p:>5.2f}{w * 100:>9.1f}%{dr:>11.1f}{n:>8}   {wp * 100:>6.1f}% / {npull}")
        L.append("")
    # his clicks on the seen tick days
    x = TP.entries()
    R = res["seen"]
    e60 = R.m60.abs().mean()
    his = []
    for r in x.itertuples():
        dd = seen.get(pd.Timestamp(r.d).normalize())
        if dd is None:
            continue
        ts, mid = dd[0], dd[1]
        if not (ts[0] <= r.t <= ts[-1] - 3600):
            continue
        a, b = asof(ts, mid, r.t), asof(ts, mid, r.t + 3600)
        w = race2(ts, mid, r.t, int(r.s), 600, 7, 7)
        his.append((r.s * (b - a), w, r.d, r.t))
    H = pd.DataFrame(his, columns=["drift", "race", "d", "t"])
    srt = H.sort_values(["d", "t"])
    first = srt[(srt.t - srt.groupby("d").t.shift(1)).fillna(1e9) > 1800]
    p_all = 0.5 + H.drift.mean() / (2 * e60)
    p_first = 0.5 + first.drift.mean() / (2 * e60)
    racew = float(H.race.dropna().astype(float).mean())
    L.append(f"HIS CLICKS on seen tick days: {len(H)} clicks, race won {racew * 100:.0f}%, +60 drift mean {H.drift.mean():.1f} "
             f"(first click of each sitting: {len(first)}, mean {first.drift.mean():.1f}, his way {np.mean(first.drift > 0) * 100:.0f}%)")
    L.append(f"   implied hour accuracy p_hat = 0.5 + drift / (2 x {e60:.1f}): all clicks {p_all:.2f}, first clicks {p_first:.2f}")
    se = H.drift.std(ddof=1) / np.sqrt(len(H)) / (2 * e60)
    L.append(f"   (se of p_hat about {se:.2f}; range at +-2 se {p_all - 2 * se:.2f} .. {p_all + 2 * se:.2f})")
    wh, _, _ = oracle(R, min(max(p_all, 0.5), 1.0))
    wh_pull, _, _ = oracle(R, min(max(p_all, 0.5), 1.0), pull=True)
    wperf, _, _ = oracle(R, 1.0)
    wpull_perf, _, _ = oracle(R, 1.0, pull=True)
    L.append(f"   an oracle at p_hat {p_all:.2f} wins {wh * 100:.1f}% of races ({wh_pull * 100:.1f}% with the pullback); a perfect one "
             f"{wperf * 100:.1f}%; he wins {racew * 100:.0f}%")
    expl = (wh - 0.5) / (racew - 0.5) if racew > 0.5 else np.nan
    L.append(f"   share of his excess over 50% that an hour view at p_hat explains: {expl * 100:.0f}%")
    o1 = 0.70 <= wperf <= 0.85
    o2 = 0.65 <= p_all <= 0.85
    o3 = 0.58 <= wh <= 0.70
    gains = []
    for tag in res:
        for p in PS:
            a, _, _ = oracle(res[tag], p)
            b, _, _ = oracle(res[tag], p, pull=True)
            gains.append(b - a)
    o4 = max(gains) < 0.03
    L += ["", "PREDICTIONS",
          f"  O1 perfect oracle 70-85% ({wperf * 100:.1f}%) -> {'RIGHT' if o1 else 'WRONG'}",
          f"  O2 p_hat 0.65-0.85 ({p_all:.2f}) -> {'RIGHT' if o2 else 'WRONG'}",
          f"  O3 oracle at p_hat 58-70% ({wh * 100:.1f}%) -> {'RIGHT' if o3 else 'WRONG'}",
          f"  O4 pullback adds under 3 points at every p (max {max(gains) * 100:+.1f}) -> {'RIGHT' if o4 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
