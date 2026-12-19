"""HIS FLIPS vs THE MOMENTS HE SKIPPED (2026-12-14)

THE USER (2026-12-14), after s183 (the small account flipped S S B B S S in seven minutes, every one paid): "compare these flips to the
moments he skipped".
FLIP     a click whose side is OPPOSITE to his previous click (either account), at most 10 minutes after it. REPEAT = same side.
SKIPPED  every second of the same sitting after his first click, at most 10 minutes after his last click, >= 20 s from any click. At each
         one the 'flip side' is the opposite of his last click's side (what a flip there would have been); the 'repeat side' the same.
DATA     all his NASDAQ clicks (backtest.his_decompose.trades: statements with corrected clocks + logs/his_new_trades.csv, today's 9
         included), Exness USTECm ticks from MT5 -> a 1-second mid grid per sitting.
READINGS (at the second before the click / moment, aligned to the side taken there: + = the market already moving that way)
         mv5 / mv15 / mv30 / mv60   the last 5..60 s move
         prev_mark                  how far his PREVIOUS click has gone his previous way (its mark now)
         since                      seconds since his previous click
         fade120                    place in the last 120 s range, 1 = at the extreme the new side fades (selling the top, buying the bottom)
         range120 / churn60         the last 120 s range; the summed |1-s moves| of the last 60 s
OUTCOME  the +-7 race on the mid, 600 s.
TESTS    each of his flips (repeats) ranked among the same sitting's skipped seconds read the same way (mid-rank 0..1), Wilcoxon on rank - 0.5,
         Holm over the 9 readings; the race of the flip (repeat) side at skipped seconds vs his.
REGISTERED (2026-12-14, before the run)
  F1 his flips win the race >= 80%; the flip side at the skipped seconds of his sittings wins 45-55%                     (75%)
  F2 no reading separates his flips from the skipped seconds after Holm                                                     (75%)
  F3 his flips lean to the fade end (fade120 rank > 0.5), not significant                                                   (55%)
RESULT (2026-12-14, logs/his_flips_skipped.txt; 27 s) - nothing separates his flips; F1 WRONG (the skipped side did worse than registered),
  F2 RIGHT, F3 RIGHT.
  17 sittings since 2026-01 with 2+ clicks: 13 flips, 16 repeats, 13,501 skipped seconds. His flips won 92% of races (12 of 13), his
  repeats 94%. At the skipped seconds of the same sittings, flipping would have won 42.3% and repeating 57.7%: inside his sittings the
  market keeps going his previous way for minutes (his edge's tail), so a flip is the HARD side - and he still wins 92% on it.
  No reading separates his flips from the skipped seconds (Holm >= 0.19): he flips in busier tape (churn60 rank 0.69, raw p 0.021),
  sooner after his last click (0.40), after the last minute moved against the new side (mv60 0.39), with his previous trade further in
  profit (+11.25 vs +3.74, rank 0.57) - all leans. As rules on the skipped seconds the best third of any reading wins the flip race
  47-53% (busy tape 52.6%, quiet 28.1%).
  The 2026-12-14 sitting: the four flips sit in different places on every reading (13:57:15 faded the strongest minute, mv60 rank 0.04;
  13:48:31 followed a strong one, 0.84); flipping at that sitting's 1,117 skipped seconds would have won 46%.
  Note: the race is read on a 1-second grid (his and skipped alike); it can miss a touch inside a second - 13:53:28 reached +6.5 on the
  grid and +7 on ticks (his_score_new: WON in 16.7 s).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from backtest.his_chart_compare import pull
from backtest.his_decompose import trades

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_flips_skipped.txt"
FE = ["mv5", "mv15", "mv30", "mv60", "prev_mark", "since", "fade120", "range120", "churn60"]
GAP, NEAR, PRE, POST = 600, 20, 900, 1300


def holm(p):
    p = np.asarray(p, float)
    o = np.argsort(p)
    adj = np.empty_like(p)
    run = 0.0
    for k, i in enumerate(o):
        run = max(run, min(1.0, (len(p) - k) * p[i]))
        adj[i] = run
    return adj


def read(g, c, side, cp, sp):
    """Readings at grid index c for a click on `side`; cp / sp = the previous click's index and side."""
    if c - 121 < 0 or c + 601 > len(g):
        return None
    w = g[c - 120:c + 1]
    if not np.isfinite(w).all():
        return None
    p = g[c]
    lo, hi = w.min(), w.max()
    pos = (p - lo) / (hi - lo) if hi > lo else 0.5
    seg = side * (g[c + 1:c + 601] - p)
    up, dn = np.flatnonzero(seg >= 7), np.flatnonzero(seg <= -7)
    race = np.nan if (not len(up) and not len(dn)) else float(len(up) > 0 and (not len(dn) or up[0] < dn[0]))
    return dict(mv5=side * (p - g[c - 5]), mv15=side * (p - g[c - 15]), mv30=side * (p - g[c - 30]), mv60=side * (p - g[c - 60]),
                prev_mark=sp * (p - g[cp]), since=float(c - cp), fade120=pos if side < 0 else 1 - pos, range120=hi - lo,
                churn60=float(np.abs(np.diff(g[c - 60:c + 1])).sum()), race=race)


def sittings(X):
    out, cur = [], []
    for r in X.itertuples():
        if cur and (pd.Timestamp(r.utc) - cur[-1][0]).total_seconds() > GAP:
            out.append(cur)
            cur = []
        cur.append((pd.Timestamp(r.utc), int(r.s), r.d))
    if cur:
        out.append(cur)
    return [c for c in out if len(c) >= 2]


def main():
    import MetaTrader5 as mt5
    from scipy.stats import wilcoxon
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    X = trades().sort_values("utc", kind="stable").reset_index(drop=True)
    X = X[pd.to_datetime(X.utc) >= pd.Timestamp("2026-01-01")]
    S = sittings(X)
    assert mt5.initialize(), mt5.last_error()
    rows = []
    try:
        for si, cl in enumerate(S):
            t0 = cl[0][0]
            span = (cl[-1][0] - t0).total_seconds()
            got = pull(mt5, t0, PRE, int(span) + POST + GAP)
            if got is None:
                continue
            sec, g = got
            idx = {i: int(round((t - t0).total_seconds())) + PRE for i, (t, s, d) in enumerate(cl)}
            clicks = sorted(idx.values())
            for i in range(1, len(cl)):
                c, cp = idx[i], idx[i - 1]
                if c - cp > GAP:
                    continue
                kind = "flip" if cl[i][1] != cl[i - 1][1] else "repeat"
                f = read(g, c, cl[i][1], cp, cl[i - 1][1])
                if f:
                    rows.append(dict(sit=si, day=str(cl[0][2])[:10], who="his", kind=kind, t=str(cl[i][0]), **f))
            for c in range(clicks[0] + 1, clicks[-1] + GAP + 1):
                if min(abs(c - k) for k in clicks) < NEAR:
                    continue
                j = max(i for i in range(len(cl)) if idx[i] < c)
                cp, sp = idx[j], cl[j][1]
                if c - cp > GAP:
                    continue
                for kind, side in (("flip", -sp), ("repeat", sp)):
                    f = read(g, c, side, cp, sp)
                    if f:
                        rows.append(dict(sit=si, day=str(cl[0][2])[:10], who="skip", kind=kind, t="", **f))
    finally:
        mt5.shutdown()
    D = pd.DataFrame(rows)
    H, K = D[D.who == "his"], D[D.who == "skip"]
    pr(f"backtest/his_flips_skipped.py - {len(S)} sittings with 2+ clicks since 2026-01; his flips {int((H.kind == 'flip').sum())}, "
       f"repeats {int((H.kind == 'repeat').sum())}; skipped seconds {int((K.kind == 'flip').sum()):,} (each read both ways)")
    res = {}
    for kind in ("flip", "repeat"):
        h, k = H[H.kind == kind], K[K.kind == kind]
        pr(f"\n== {kind.upper()}S: his {len(h)} (race won {np.nanmean(h.race) * 100:.0f}% of {int(h.race.notna().sum())}) vs the {kind} side at "
           f"{len(k):,} skipped seconds (race won {np.nanmean(k.race) * 100:.1f}%)")
        ps, lines = [], []
        for fe in FE:
            rk = []
            for r in h.itertuples():
                v = k.loc[k.sit == r.sit, fe].to_numpy()
                if len(v) >= 30:
                    x = getattr(r, fe)
                    rk.append(((v < x).sum() + 0.5 * (v == x).sum()) / len(v))
            rk = np.array(rk)
            p = wilcoxon(rk - 0.5).pvalue if len(rk) >= 6 and np.any(rk != 0.5) else np.nan
            ps.append(p if np.isfinite(p) else 1.0)
            lines.append((fe, np.median(h[fe]), np.median(k[fe]), rk.mean() if len(rk) else np.nan, p))
        hp = holm(ps)
        for (fe, mh, mk, r, p), a in zip(lines, hp):
            pr(f"   {fe:<10} his median {mh:+8.2f}  skipped {mk:+8.2f}   mean rank {r:.2f}   p {p:.3f}  Holm {a:.2f}")
        res[kind] = (h, k, hp, lines)
    # the 2026-12-14 sitting on its own
    pr("\n== THE 2026-12-14 SITTING, click by click (readings aligned to the side he took; rank among that sitting's skipped seconds)")
    td = H[H.day == "2026-12-14"]
    for r in td.itertuples():
        k = K[(K.sit == r.sit) & (K.kind == r.kind)]
        rks = " ".join(f"{fe} {((k[fe] < getattr(r, fe)).mean()):.2f}" for fe in ("mv15", "mv60", "prev_mark", "fade120", "churn60"))
        pr(f"   {r.t[11:19]} UTC  {r.kind:<6} race {'WON' if r.race == 1 else ('LOST' if r.race == 0 else '-')}   {rks}")
    if len(td):
        sk = K[(K.sit == td.sit.iloc[0]) & (K.kind == "flip")]
        pr(f"   flipping at that sitting's {len(sk)} skipped seconds would have won {np.nanmean(sk.race) * 100:.0f}% of races")
    # a rule: among skipped seconds, does any reading's top third win the flip race more?
    pr("\n== AS A RULE on the skipped seconds of his sittings (flip side): race won by third of each reading")
    k = K[K.kind == "flip"]
    for fe in FE:
        q = pd.qcut(k[fe].rank(method="first"), 3, labels=["low", "mid", "high"])
        pr(f"   {fe:<10} " + "  ".join(f"{lab} {np.nanmean(k.race[q == lab]) * 100:.1f}%" for lab in ("low", "mid", "high")))
    h, kk, hp, lines = res["flip"]
    fr = dict((l[0], l[3]) for l in lines)
    pr("\n  PREDICTIONS")
    pr(f"   F1 his flips >= 80%, skipped flip side 45-55% -> "
       f"{'RIGHT' if np.nanmean(h.race) >= 0.8 and 0.45 <= np.nanmean(kk.race) <= 0.55 else 'WRONG'} "
       f"({np.nanmean(h.race) * 100:.0f}% / {np.nanmean(kk.race) * 100:.1f}%)")
    pr(f"   F2 no reading survives Holm -> {'RIGHT' if (hp >= 0.05).all() else 'WRONG'} (smallest Holm {hp.min():.2f})")
    pr(f"   F3 fade120 rank > 0.5, not significant -> "
       f"{'RIGHT' if fr['fade120'] > 0.5 and hp[FE.index('fade120')] >= 0.05 else 'WRONG'} (rank {fr['fade120']:.2f})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
