"""TODAY'S SITTING SECOND BY SECOND: HIS 9 CLICKS vs EVERY SKIPPED SECOND (2026-12-14)

THE USER (2026-12-14): "compare his clicks to skipped moments second by second today".
DATA   Exness USTECm TICKS from MT5 (CME data ends 2026-10-29), 13:30-14:15 UTC on 2026-12-14 (08:30-09:15 New York, pre-market); his 9
       NASDAQ clicks (both accounts) from logs/his_new_trades.csv at the statement clock UTC+5 (s183: basis fits).
SKIPPED every whole second from 10 min before his first click to 10 min after his last, >= 20 s from any click. Each is read TWICE, as a
       buy and as a sell; a click is compared with the skipped seconds read on HIS side.
READINGS at the instant of the click (ticks up to and including it), aligned to the side (+ = already moving that way):
  mv1 mv2 mv3 mv5 mv10 mv20 mv30 mv60   mid move over the last n seconds
  tk1 tk5 tk10 tk30                     ticks in the last n seconds (pace)
  push5 push10                          up-ticks minus down-ticks of the mid in the last n seconds, aligned
  quiet                                 seconds since the mid last changed
  spread                                ask - bid at the click
  fade300                               place in the last 5-minute range, 1 = at the extreme the side fades (selling the top / buying the bottom)
AFTER  the aligned mid at +1 .. +120 s, and the +-7 race on TICKS.
TESTS  each click's mid-rank among the skipped seconds read on its side; mean rank over the 9 with a sign-flip permutation p (exact,
       2^9) and Holm over the 17 readings. Picture: logs/his_today_seconds.png (the sitting with his clicks; the mean aligned path his vs
       skipped).
REGISTERED (2026-12-14, before the run)
  T1 before the click no reading survives Holm (9 clicks can only show a near-perfect habit)                                (85%)
  T2 after the click his mean aligned path is above the skipped seconds' at +30..+90 s                                     (85%)
  T3 the race on ticks: his 9 of 9 or 8 of 9; the skipped seconds 45-55% on either side                                   (70%)
RESULT (2026-12-14, logs/his_today_seconds.txt, logs/his_today_seconds.png) - T1 RIGHT, T2 RIGHT, T3 wrong by a hair (skipped buys 55.x%).
  20,082 ticks; 1,698 skipped seconds, each read as a buy and a sell. Race on ticks: his 8 of 9; the skipped seconds 55% as buys, 45% as
  sells (the sitting drifted up overall). BEFORE the click all 17 readings are ordinary (mean ranks 0.38-0.60, Holm >= 1.00 except spread):
  the last 1-60 s move, tick pace, up/down tick balance, seconds since the mid last moved, place in the 5-min range - each click sits in a
  different place (e.g. the last 1 s move ranks 0.00 .. 0.89). 'spread' Holm 0.07 is a TIE artifact: Exness quoted a fixed 0.90 pre-market,
  every rank is 0.55. AFTER the click he separates at once: +1.25 points at 5 s, +3.8 at 20 s, +7.1 at 60 s, +9.6 at 120 s vs ~0 for the
  skipped seconds; 8 of 9 his way at 20-30 s. The chart: buys inside the rise (minutes 3.8 / 4.1), a sell just after the top turned (7.0),
  then buy the dips / sell the pops in the range that followed - but the 5-min range place of the clicks is mixed (ranks 0.06 .. 0.91).
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_today_seconds.txt"
PNG = ROOT / "logs" / "his_today_seconds.png"
FE = ["mv1", "mv2", "mv3", "mv5", "mv10", "mv20", "mv30", "mv60", "tk1", "tk5", "tk10", "tk30", "push5", "push10", "quiet", "spread",
      "fade300"]
AFTER = [1, 2, 5, 10, 20, 30, 60, 90, 120]


def clicks():
    n = pd.read_csv(ROOT / "logs" / "his_new_trades.csv")
    n = n[n.date == "2026-12-14"]
    u = pd.to_datetime(n.date + " " + n.open) - pd.Timedelta(hours=5)
    return pd.DataFrame({"utc": u.to_numpy(), "s": np.where(n.side == "BUY", 1, -1)}).sort_values("utc").reset_index(drop=True)


def readings(t, mid, bid, ask, x, s):
    """t = tick times in seconds (float), x = the instant, s = side."""
    i = np.searchsorted(t, x, "right") - 1
    if i < 1 or t[0] > x - 300:
        return None
    p = mid[i]
    at = lambda y: mid[max(np.searchsorted(t, y, "right") - 1, 0)]  # noqa: E731
    f = {f"mv{n}": s * (p - at(x - n)) for n in (1, 2, 3, 5, 10, 20, 30, 60)}
    for n in (1, 5, 10, 30):
        f[f"tk{n}"] = float(i - np.searchsorted(t, x - n, "right") + 1)
    for n in (5, 10):
        a = np.searchsorted(t, x - n, "right")
        d = np.diff(mid[max(a - 1, 0):i + 1])
        f[f"push{n}"] = float(s * (np.sign(d).sum()))
    ch = np.flatnonzero(np.diff(mid[:i + 1]) != 0)
    f["quiet"] = x - t[ch[-1] + 1] if len(ch) else 300.0
    f["spread"] = float(ask[i] - bid[i])
    a = np.searchsorted(t, x - 300, "right")
    w = mid[a:i + 1]
    lo, hi = w.min(), w.max()
    pos = (p - lo) / (hi - lo) if hi > lo else 0.5
    f["fade300"] = pos if s < 0 else 1 - pos
    # after
    for n in AFTER:
        f[f"a{n}"] = s * (at(x + n) - p)
    seg = s * (mid[i + 1:np.searchsorted(t, x + 600, "right")] - p)
    up, dn = np.flatnonzero(seg >= 7), np.flatnonzero(seg <= -7)
    f["race"] = np.nan if (not len(up) and not len(dn)) else float(len(up) > 0 and (not len(dn) or up[0] < dn[0]))
    return f


def main():
    import MetaTrader5 as mt5
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    C = clicks()
    t0 = C.utc.iloc[0] - pd.Timedelta(minutes=16)
    t1 = C.utc.iloc[-1] + pd.Timedelta(minutes=21)
    assert mt5.initialize(), mt5.last_error()
    tk = mt5.copy_ticks_range("USTECm", t0.tz_localize("UTC").to_pydatetime(), t1.tz_localize("UTC").to_pydatetime(), mt5.COPY_TICKS_ALL)
    mt5.shutdown()
    T = pd.to_datetime(tk["time_msc"], unit="ms")
    base = C.utc.iloc[0]
    t = (T - base).total_seconds().to_numpy()
    bid, ask = tk["bid"].astype(float), tk["ask"].astype(float)
    keep = (bid > 0) & (ask > 0)
    t, bid, ask = t[keep], bid[keep], ask[keep]
    mid = (bid + ask) / 2
    cs = (C.utc - base).dt.total_seconds().to_numpy()
    H = [dict(k=i, s=int(s), **readings(t, mid, bid, ask, x, int(s))) for i, (x, s) in enumerate(zip(cs, C.s))]
    H = pd.DataFrame(H)
    sk = [x for x in np.arange(cs[0] - 600, cs[-1] + 601) if np.min(np.abs(cs - x)) >= 20]
    K = []
    for x in sk:
        for s in (1, -1):
            r = readings(t, mid, bid, ask, float(x), s)
            if r:
                K.append(dict(x=x, s=s, **r))
    K = pd.DataFrame(K)
    pr(f"backtest/his_today_seconds.py - 2026-12-14, {len(t):,} Exness ticks {T[0]:%H:%M:%S}-{T[-1]:%H:%M:%S} UTC; his 9 clicks "
       f"{C.utc.iloc[0]:%H:%M:%S}-{C.utc.iloc[-1]:%H:%M:%S} UTC (08:44-08:58 New York); {len(sk)} skipped seconds, each read as a buy and a sell")
    pr(f"\n  race on ticks: his {int(H.race.sum())} of {int(H.race.notna().sum())}; skipped seconds as buys "
       f"{np.nanmean(K.race[K.s == 1]) * 100:.0f}%, as sells {np.nanmean(K.race[K.s == -1]) * 100:.0f}%")
    # ranks
    R = {}
    for fe in FE + [f"a{n}" for n in AFTER]:
        rk = []
        for r in H.itertuples():
            v = K.loc[K.s == r.s, fe].to_numpy()
            x = getattr(r, fe)
            rk.append(((v < x).sum() + 0.5 * (v == x).sum()) / len(v))
        R[fe] = np.array(rk)

    def perm_p(rk):
        d = rk - 0.5
        obs = abs(d.mean())
        sims = [abs(np.mean(d * np.array(sg))) for sg in itertools.product((1, -1), repeat=len(d))]
        return float(np.mean(np.array(sims) >= obs - 1e-12))
    ps = np.array([perm_p(R[fe]) for fe in FE])
    o = np.argsort(ps)
    hp = np.empty_like(ps)
    run = 0.0
    for k, i in enumerate(o):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        hp[i] = run
    pr("\n  BEFORE THE CLICK (aligned to his side; rank among the skipped seconds read on the same side; 0.5 = ordinary)")
    pr(f"   {'reading':<8} {'his median':>11} {'skipped median':>15} {'mean rank':>10} {'p':>6} {'Holm':>6}   per click ranks")
    for fe, p, a in zip(FE, ps, hp):
        his = H[fe].median()
        skp = K[fe].median()
        pr(f"   {fe:<8} {his:>+11.2f} {skp:>+15.2f} {R[fe].mean():>10.2f} {p:>6.3f} {a:>6.2f}   " + " ".join(f"{v:.2f}" for v in R[fe]))
    pr("\n  AFTER THE CLICK (aligned mid move, points; skipped = mean over the skipped seconds read on each click's side)")
    for n in AFTER:
        skm = np.mean([K.loc[K.s == s, f"a{n}"].mean() for s in H.s])
        pr(f"   +{n:>3}s  his mean {H[f'a{n}'].mean():+6.2f}  skipped {skm:+6.2f}   mean rank {R[f'a{n}'].mean():.2f}   his way {int((H[f'a{n}'] > 0).sum())}/9")
    # picture
    fig, ax = plt.subplots(2, 1, figsize=(12, 8.5), gridspec_kw=dict(height_ratios=[1.3, 1]))
    sel = (t >= cs[0] - 600) & (t <= cs[-1] + 600)
    ax[0].plot(t[sel] / 60, mid[sel], lw=0.6, color="#555")
    for x, s in zip(cs, C.s):
        p = mid[np.searchsorted(t, x, "right") - 1]
        ax[0].scatter([x / 60], [p], marker="^" if s > 0 else "v", s=110, color="#1a9850" if s > 0 else "#d73027", zorder=5,
                      edgecolor="black", linewidth=0.6)
    ax[0].set_title("2026-12-14, Exness NASDAQ mid; his 9 clicks (green buy, red sell), minutes after his first click (08:44:42 New York)")
    ax[0].set_xlabel("minutes")
    secs = np.arange(-60, 121)
    def path(x, s):
        return np.array([s * (mid[max(np.searchsorted(t, x + q, "right") - 1, 0)] - mid[np.searchsorted(t, x, "right") - 1]) for q in secs])
    HP = np.array([path(x, s) for x, s in zip(cs, C.s)])
    rng = np.random.default_rng(1)
    pick = K.sample(min(800, len(K)), random_state=1)
    KP = np.array([path(r.x, r.s) for r in pick.itertuples()])
    for row in HP:
        ax[1].plot(secs, row, color="#1f78b4", alpha=0.25, lw=0.8)
    ax[1].plot(secs, HP.mean(0), color="#1f78b4", lw=2.4, label="his 9 clicks (mean, aligned to his side)")
    m, sd = KP.mean(0), KP.std(0)
    ax[1].plot(secs, m, color="#999", lw=2, label="skipped seconds (mean, read both ways)")
    ax[1].fill_between(secs, m - sd, m + sd, color="#ccc", alpha=0.4, label="skipped: +-1 sd")
    ax[1].axvline(0, color="black", lw=0.8)
    ax[1].axhline(0, color="black", lw=0.5)
    ax[1].set_xlabel("seconds from the click")
    ax[1].set_ylabel("points his way")
    ax[1].legend(loc="upper left", fontsize=9)
    fig.tight_layout()
    fig.savefig(PNG, dpi=110)
    pr(f"\n  picture: {PNG.relative_to(ROOT)}")
    pr("\n  PREDICTIONS")
    pr(f"   T1 nothing before the click survives Holm -> {'RIGHT' if (hp >= 0.05).all() else 'WRONG'} (smallest Holm {hp.min():.2f})")
    a = [H[f"a{n}"].mean() - np.mean([K.loc[K.s == s, f"a{n}"].mean() for s in H.s]) for n in (30, 60, 90)]
    pr(f"   T2 his path above the skipped at +30..+90 s -> {'RIGHT' if min(a) > 0 else 'WRONG'} (gaps {', '.join(f'{v:+.1f}' for v in a)})")
    kb, ks = np.nanmean(K.race[K.s == 1]), np.nanmean(K.race[K.s == -1])
    pr(f"   T3 his 8-9 of 9, skipped 45-55% both ways -> {'RIGHT' if H.race.sum() >= 8 and 0.45 <= kb <= 0.55 and 0.45 <= ks <= 0.55 else 'WRONG'}"
       f" ({int(H.race.sum())}/9; {kb * 100:.0f}% / {ks * 100:.0f}%)")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
