"""The four untested ideas from the NQ-scalper research report (s227, 2026-12-19; reports/NQ scalping and trader cloning.md).

T1  TODAY'S PUSHES: whether today's earlier pushes followed through predicts the next push. Visible push = NASDAQ mid moves
    >= 5 points in 15 s (Exness USTECm 1-s grids, push_atlas, 2026, 04:00-16:20 NY), pushes >= 60 s apart. Outcome = the
    +-7 race from 1 s later in the push's direction (1 = continued). For each push, the share of the last six pushes RESOLVED
    before it that continued. Rule: follow when >= 4 of 6 continued, fade when <= 2 of 6.
T2  DRIFT BEFORE US DATA RELEASES (Kurov et al., JFQA 2019): USD high-impact releases at 08:30 and 10:00 New York
    (ForexFactory 2010-2026), NQ futures 1-minute bars (Databento). Direction = sign of the move T-30 -> T-15 min; hold
    T-15 -> T-1 (flat before the number) and, as a variant, T-15 -> T+5.
T3  UP vs DOWN PUSHES: continuation of T1's pushes split by direction (and at 7 / 10 points in 15-30 s).
T4  DELTA DIVERGENCE ON EVERY 1-MIN BAR, ALL DAY: bar makes a new (or equal) high vs the previous bar on NEGATIVE delta and
    closes red -> short at the next bar's open; mirror for longs. Delta = Exness mid up-ticks minus down-ticks (a proxy;
    rank +0.57 with CME aggressor flow, s96). Outcome = +-7 race.
His side: each idea's call at his NASDAQ clicks vs the side he took.
Cost: a +-7 race at Exness's ~2.16-point spread breaks even at ~65%; T2 is charged 2.16 points a trade.

PREDICTIONS (before the run):
T1 continuation 45-52% overall; the follow/fade rule 49-53% on both halves; his side agrees ~50%.
T2 T-15 -> T-1: hit 50-54%, mean within +-1 point, not past the spread; T-15 -> T+5 a little better gross, gone by 2018+.
T3 up and down continuation within 3 points of each other, both under 52%.
T4 49-52% on both halves; at his clicks ~50%.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ATLAS = ROOT / "strategy_analysis" / "data" / "push_atlas"
LOG = ROOT / "logs" / "scalper_ideas4.txt"
N = 12 * 3600 + 1200
H = 600
SPREAD = 2.16


def race_t(m, ks, s, X=7.0, lag=1):
    """first passage +-X from k+lag in side s: (win 1/0/nan, resolution second)."""
    from numpy.lib.stride_tricks import sliding_window_view as sw
    out, rt = np.full(len(ks), np.nan), np.full(len(ks), np.inf)
    ok = ks + lag + 1 + H <= len(m)
    kk = ks[ok]
    if not len(kk):
        return out, rt
    rel = (sw(m, H)[kk + lag + 1] - m[kk + lag][:, None]) * np.asarray(s, float)[ok][:, None]
    up, dn = rel >= X, rel <= -X
    fu = np.where(up.any(1), up.argmax(1), H)
    fd = np.where(dn.any(1), dn.argmax(1), H)
    w = np.where(fu < fd, 1.0, np.where(fd < fu, 0.0, np.nan))
    out[ok] = w
    rt[ok] = kk + lag + 1 + np.minimum(fu, fd)
    return out, rt


def pushes(m, T=5.0, b=15, gap=60):
    d = np.r_[np.full(b, np.nan), m[b:] - m[:-b]]
    cand = np.where(np.abs(d) >= T)[0]
    ks, last = [], -10**9
    for k in cand:
        if k - last >= gap and k >= 1800:
            ks.append(k)
            last = k
    ks = np.array(ks, int)
    return ks, np.sign(d[ks])


def his_clicks():
    from backtest.his_decompose import trades
    T = trades()
    out = []
    for r in T.itertuples():
        day = str(pd.Timestamp(r.d).date())
        k = int(np.floor(5.5 * 3600 + r.t)) - 1
        out.append((day, k, int(r.s)))
    return out


def ss(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    return (np.mean(v) * 100 if len(v) else np.nan), len(v)


def t1_t3_t4(lines):
    clicks = his_clicks()
    byday = {}
    for d, k, s in clicks:
        byday.setdefault(d, []).append((k, s))
    rows, rule, t4 = [], {0: [], 1: []}, {0: [], 1: []}
    his1, his4 = [], []
    asym = {(T, b): {1: {0: [], 1: []}, -1: {0: [], 1: []}} for T, b in ((5, 15), (7, 15), (10, 30))}
    for f in sorted(ATLAS.glob("*.npz")):
        z = np.load(f)
        m0 = z["nq_mid"]
        if np.isnan(m0).mean() > 0.2:
            continue
        m = pd.Series(m0).ffill().bfill().to_numpy()
        half = pd.Timestamp(f.stem).month % 2
        # T3 asymmetry at three push sizes
        for (T, b), acc in asym.items():
            ks, dr = pushes(m, T, b)
            w, _ = race_t(m, ks, dr)
            for di in (1, -1):
                acc[di][half] += list(w[dr == di])
        # T1
        ks, dr = pushes(m)
        w, rt = race_t(m, ks, dr)
        for i, k in enumerate(ks):
            prev = [j for j in range(i) if rt[j] < k and np.isfinite(w[j])][-6:]
            p6 = np.mean(w[prev]) if len(prev) == 6 else np.nan
            rows.append((f.stem, half, w[i], p6, dr[i]))
            if np.isfinite(p6) and np.isfinite(w[i]):
                if p6 >= 4 / 6:
                    rule[half].append(w[i])
                elif p6 <= 2 / 6:
                    rule[half].append(1 - w[i])
        # his clicks: T1 call
        for k, s in byday.get(f.stem, []):
            if not (1800 <= k < N - H - 5):
                continue
            j = np.where((ks < k) & (rt < k))[0]
            done = [x for x in j if np.isfinite(w[x])][-6:]
            if len(done) == 6:
                last = np.where(ks < k)[0][-1]
                p6 = np.mean(w[done])
                call = dr[last] if p6 >= 4 / 6 else (-dr[last] if p6 <= 2 / 6 else 0)
                if call:
                    his1.append(float(call == s))
        # T4 1-min bars from the 1-s grid
        up, dn = z["nq_up"].astype(float), z["nq_dn"].astype(float)
        nb = N // 60
        M = m[:nb * 60].reshape(nb, 60)
        o, c, hi = M[:, 0], M[:, -1], M.max(1)
        lo = M.min(1)
        dl = (up[:nb * 60] - dn[:nb * 60]).reshape(nb, 60).sum(1)
        bear = (hi[1:] >= hi[:-1]) & (dl[1:] < 0) & (c[1:] < o[1:])
        bull = (lo[1:] <= lo[:-1]) & (dl[1:] > 0) & (c[1:] > o[1:])
        sig = np.zeros(nb)
        sig[1:][bear & ~bull] = -1
        sig[1:][bull & ~bear] = 1
        bars = np.where(sig != 0)[0]
        bars = bars[(bars * 60 + 60 >= 1800)]
        kk = bars * 60 + 59          # decision at the bar's last second, entry 1 s later = next bar's open
        wv, _ = race_t(m, kk, sig[bars])
        t4[half] += list(wv)
        for k, s in byday.get(f.stem, []):
            jb = k // 60 - 1          # last completed bar before the click minute
            if 0 <= jb < nb and sig[jb] != 0:
                his4.append(float(sig[jb] == s))
    R = pd.DataFrame(rows, columns=["day", "half", "w", "p6", "dir"])
    lines += ["T1 TODAY'S PUSHES (push = >= 5 pts in 15 s, +-7 race, Exness USTECm 2026)",
              f"  pushes {len(R):,}, continuation {np.nanmean(R.w) * 100:.1f}%"]
    for h in (0, 1):
        q = R[(R.half == h) & np.isfinite(R.p6) & np.isfinite(R.w)]
        by = q.groupby(pd.cut(q.p6, [-0.01, 0.2, 0.4, 0.6, 0.8, 1.0]), observed=True).w.agg(["mean", "count"])
        lines.append(f"  half {h}: continuation by share of last 6 that continued: " +
                     " | ".join(f"{iv}: {r['mean'] * 100:.1f}% ({int(r['count'])})" for iv, r in by.iterrows()))
    a, na = ss(rule[0])
    b, nb_ = ss(rule[1])
    lines.append(f"  RULE follow >= 4/6, fade <= 2/6: {a:.1f}% ({na:,}) / {b:.1f}% ({nb_:,})  [break-even ~65%]")
    hv, hn = ss(his1)
    lines.append(f"  his clicks: the rule's call agrees with his side {hv:.0f}% ({hn})")
    lines += ["", "T3 UP vs DOWN PUSHES: continuation % by half (n)"]
    for (T, b), acc in asym.items():
        u0, nu0 = ss(acc[1][0]); u1, nu1 = ss(acc[1][1]); d0, nd0 = ss(acc[-1][0]); d1, nd1 = ss(acc[-1][1])
        lines.append(f"  >= {T} pts in {b} s | UP {u0:.1f}% ({nu0:,}) / {u1:.1f}% ({nu1:,}) | DOWN {d0:.1f}% ({nd0:,}) / "
                     f"{d1:.1f}% ({nd1:,})")
    a, na = ss(t4[0])
    b, nb_ = ss(t4[1])
    hv, hn = ss(his4)
    lines += ["", "T4 1-MIN DELTA DIVERGENCE, ALL DAY (tick-direction delta proxy)",
              f"  rule: {a:.1f}% ({na:,}) / {b:.1f}% ({nb_:,})  [break-even ~65%]",
              f"  his clicks with a signal on the last closed bar: agrees {hv:.0f}% ({hn})"]


def t2(lines):
    from backtest.nq_noise import load_nq
    d = load_nq()
    d = d.sort_values(["ts_event", "volume"], kind="stable").drop_duplicates("ts_event", keep="last")
    px = d.set_index("ts_event").close
    cal = pd.read_csv(ROOT / "strategy_analysis" / "data" / "fx_macro" / "ff_2007_2026.csv", keep_default_na=False)
    cal = cal[(cal.currency == "USD") & (cal.impact == "high")].copy()
    cal["utc"] = pd.to_datetime(cal.utc).dt.tz_localize("UTC")
    ny = cal.utc.dt.tz_convert("America/New_York")
    cal = cal[(ny.dt.strftime("%H:%M").isin(["08:30", "10:00"])) & (ny.dt.weekday < 5) & (cal.utc >= "2010-07-01")]
    ev = cal.groupby("utc").name.apply(lambda x: " / ".join(sorted(set(x)))).reset_index()

    def at(t):
        i = px.index.searchsorted(t, "right") - 1     # bars are labelled by their start: close of bar starting t-1min = price at t
        return px.iloc[i] if i >= 0 and (t - px.index[i]) <= pd.Timedelta(minutes=2) else np.nan
    rows = []
    for t in ev.utc:
        p30, p15, p1, p5 = (at(t + pd.Timedelta(minutes=x) - pd.Timedelta(minutes=1)) for x in (-30, -15, -1, 5))
        if np.isnan([p30, p15, p1, p5]).any() or p15 == p30:
            continue
        s = np.sign(p15 - p30)
        rows.append((t, s * (p1 - p15), s * (p5 - p15), abs(p15 - p30)))
    R = pd.DataFrame(rows, columns=["t", "pre", "thru", "drift"])
    R["era"] = pd.cut(R.t.dt.year, [2009, 2013, 2017, 2021, 2026], labels=["2010-13", "2014-17", "2018-21", "2022-26"])
    lines += ["", "T2 DRIFT BEFORE 08:30 / 10:00 USD HIGH-IMPACT RELEASES (NQ futures 1-min, direction = T-30 -> T-15 move)",
              f"  events {len(R):,}"]
    for col, lab in (("pre", "T-15 -> T-1 (flat before)"), ("thru", "T-15 -> T+5 (through)")):
        v = R[col]
        lines.append(f"  {lab}: hit {np.mean(v > 0) * 100:.1f}%, mean {v.mean():+.2f} pts (t {v.mean() / v.std() * np.sqrt(len(v)):+.2f}), "
                     f"net of {SPREAD} pts {v.mean() - SPREAD:+.2f}")
        lines.append("     by era: " + " | ".join(f"{e} {g[col].mean():+.2f} ({len(g)})" for e, g in R.groupby("era", observed=True)))
    big = R[R.drift >= R.drift.quantile(0.75)]
    lines.append(f"  biggest quarter of drifts: pre {big.pre.mean():+.2f} (t {big.pre.mean() / big.pre.std() * np.sqrt(len(big)):+.2f}), "
                 f"through {big.thru.mean():+.2f} (n {len(big)})")


def main():
    lines = [f"backtest/scalper_ideas4.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC", ""]
    t1_t3_t4(lines)
    print("\n".join(lines), flush=True)
    t2(lines)
    LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[-8:]))


if __name__ == "__main__":
    main()
