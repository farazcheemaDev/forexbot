"""SUPPORT / RESISTANCE + EVERY EARLIER LEAN, COMBINED: does the confluence reproduce his side at levels, and does it win? (2026-12-14)

THE USER (2026-12-14): "look deep into resistance and support and combine them with anything that we previously found, other clues,
what aligns with it".
WHERE  at-the-level moments (outer quarter of the last 60-min range, as his_level_behaviour.py) - 44 of his 70 clicks sit there.
DECISION  BREAK (go through the level) or HOLD (trade against it). His choice is known at his clicks; at every other at-the-level moment
       of his sittings (every 15 s, +-20 min) the +-7 race says which was right.
THE CLUES (each from an earlier section; + = favours BREAK)
  push30      the last 30 s pushed toward the level (s36, s199: he goes with the last push)
  at_level    price is ON the level (within 2 points) rather than pulled back (s199)
  reclaim     price poked beyond and came back inside >= 2 points: a fake break -> HOLD (s93: his reclaims won 7 of 7)
  nq_lead     NASDAQ moved more than the S&P toward the level over the last 60 s (s161: he leans with NASDAQ when it leads)
  quiet       trading pace in the last 30 s below the 10 minutes before (s115: quiet tape at the extreme -> HOLD)
  big_level   the level is also the 4-hour extreme (s101: his reclaims sat at the hour's extreme)
  room        points of room on the far side of the trade: to the 60-min opposite extreme for HOLD (s34 / s55: room ahead)
  min_phase   5-24 s after a 1-minute close (s73 / s103: his clicks cluster there) - a timing tag, not a side
RULES  R1 push30 alone; R2 reclaim -> HOLD else push30; R3 a vote of push30 + at_level + nq_lead - reclaim - quiet (ties = skip);
       R4 STRICT CONFLUENCE: only moments where push30, at_level and nq_lead all agree and there is no reclaim (or the mirror for HOLD);
       R5 a logistic model of all the clues fitted on HIS 44 choices (leave one sitting out for the agreement), then trading every moment.
READ   agreement with his choice at his at-level clicks; race wins at all at-the-level moments of his sittings (52% = always break);
       Exness's 2.16-point spread needs 65%.
REGISTERED (2026-12-14, before the run)
  S1 every rule agrees with his choice 40-70% (R1 the highest, it is the lean the rules are built from) (80%)
  S2 every rule wins 45-56% of races at all moments, R4 included (80%)
  S3 R5 trained on his choices wins 45-56% (80%)
RESULT (2026-12-14, logs/his_sr_confluence.txt) - S2, S3 RIGHT; S1 WRONG (R4 agrees with him 85%, above the band).
  45 clicks at a level (through 21, against 24; races 91%); 5,638 at-the-level moments, the level broke 52.5%.
  Before his breaks: pushing into the level (+2.4 points in 30 s vs -1.5), on the level 52% vs 25%, NASDAQ leading the S&P (+0.5 vs -0.3
  bp), quiet tape 57% vs 29% (the opposite of s115's reading), his usual 5-24 s phase 24% vs 46%; no fake-break reclaim before any.
  THE CONFLUENCE DESCRIBES HIM AND DOES NOT WIN: when push, level and NASDAQ-lead all agree, he took that side 17 of 20 (85%) - yet at the
  2,160 such moments of his sittings that side wins 48.4%. R1 / R2 agree 64%, win 50.6%; the vote 62% / 48.9%; a model learned from his
  own choices agrees 62% leaving a sitting out and wins 50.3% (its surest 10%: 45.7%). He acts on the visible confluence; whether it pays
  at that moment is the part no clue holds.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from backtest.his_china import path
from backtest.his_level_behaviour import grid, race

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_sr_confluence.txt"
CL = ["push30", "at_level", "reclaim", "nq_lead", "quiet", "big_level", "room", "min_phase"]


def clue(s, g, cnt, sp_t, sp_m, c, clock_utc):
    k = np.searchsorted(s, c)
    if k < 14400 or k + 1 > len(s):
        return None
    past = g[k - 3600:k + 1]
    hi, lo, now = past.max(), past.min(), past[-1]
    if hi - lo < 5:
        return None
    place = (now - lo) / (hi - lo)
    if 0.25 < place < 0.75:
        return None
    d = 1 if place >= 0.75 else -1
    old = past[:-120]
    L = old.max() if d == 1 else old.min()
    w = past[-121:]
    rel = d * (w - L)
    poke = (rel[-31:] > 0).any()
    four = g[k - 14400:k + 1]
    a = np.searchsorted(sp_t, c - 60, "right") - 1
    b = np.searchsorted(sp_t, c, "right") - 1
    nq60 = (g[k] - g[k - 60]) / g[k] * 1e4
    sp60 = (sp_m[b] - sp_m[a]) / sp_m[b] * 1e4 if a >= 0 and b >= 0 else np.nan
    sec = (pd.Timestamp(clock_utc) + pd.Timedelta(seconds=float(c))).second
    return dict(d=d, push30=float(d * (w[-1] - w[-31])), at_level=float(rel[-1] >= -2), reclaim=float(poke and rel[-1] <= -2),
                nq_lead=float(d * (nq60 - sp60)) if np.isfinite(sp60) else 0.0,
                quiet=float(cnt[k - 30:k + 1].sum() / max(cnt[k - 630:k - 30].sum() / 20, 1e-9) < 1),
                big_level=float((d == 1 and hi >= four.max()) or (d == -1 and lo <= four.min())),
                room=float(now - lo if d == 1 else hi - now), min_phase=float(5 <= sec <= 24))


def rules(F):
    sgn = lambda v: np.sign(v)
    r1 = sgn(F.push30)
    r2 = np.where(F.reclaim > 0, -1, sgn(F.push30))
    vote = sgn(F.push30) + (2 * F.at_level - 1) + sgn(F.nq_lead) - 2 * F.reclaim - F.quiet
    r3 = sgn(vote)
    brk4 = (F.push30 > 0) & (F.at_level > 0) & (F.nq_lead > 0) & (F.reclaim == 0)
    hold4 = (F.push30 < 0) & (F.at_level == 0) & (F.nq_lead < 0)
    r4 = np.where(brk4, 1, np.where(hold4, -1, 0))
    return {"R1 go with the last 30 s push": r1, "R2 fake break -> hold, else push": r2, "R3 vote of all clues": r3,
            "R4 strict confluence (all agree)": r4}


def main():
    import MetaTrader5 as mt5
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from backtest.his_decompose import trades
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    X = trades()
    X["utc"] = pd.to_datetime(X.utc)
    X = X[X.utc >= "2026-01-01"].sort_values("utc").reset_index(drop=True)
    allu = X.utc.to_numpy()
    sit = (X.utc.diff().dt.total_seconds().fillna(1e9) > 600).cumsum().to_numpy()
    assert mt5.initialize(), mt5.last_error()
    H, C = [], []
    try:
        for j, x in enumerate(X.itertuples()):
            u = pd.Timestamp(x.utc)
            P = path(mt5, "USTECm", u, 14400 + 1300, 2000)
            S = path(mt5, "US500m", u, 1400, 1400)
            if P is None or S is None:
                continue
            s, g, cnt = grid(*P)
            f = clue(s, g, cnt, S[0], S[1], 0, u)
            if f is not None:
                f.update(his=int(x.s == f["d"]), won=race(s, g, 0) == x.s, sit=sit[j], day=str(u.date()))
                H.append(f)
            for c in range(-1200, 1201, 15):
                if abs(c) < 60 or np.min(np.abs((allu - np.datetime64(u + pd.Timedelta(seconds=c))) / np.timedelta64(1, "s"))) < 60:
                    continue
                f = clue(s, g, cnt, S[0], S[1], c, u)
                if f is None:
                    continue
                r = race(s, g, c)
                if r == 0:
                    continue
                f.update(brk=int(r == f["d"]), day=str(u.date()), t=int(u.value // 10**9 + c))
                C.append(f)
    finally:
        mt5.shutdown()
    H = pd.DataFrame(H)
    C = pd.DataFrame(C).drop_duplicates("t")
    pr(f"backtest/his_sr_confluence.py - {len(H)} of his clicks at a level (through {int(H.his.sum())}, against {int((1 - H.his).sum())}; "
       f"races won {H.won.mean():.0%}); {len(C):,} at-the-level moments of his sittings, the level broke {C.brk.mean():.1%}")
    pr(f"\n  how often each clue was ON before his BREAK vs his HOLD clicks:")
    for k in CL:
        a, b = H.loc[H.his == 1, k], H.loc[H.his == 0, k]
        if k in ("push30", "nq_lead", "room"):
            pr(f"   {k:<10} median {a.median():7.2f} before breaks vs {b.median():7.2f} before holds")
        else:
            pr(f"   {k:<10} {a.mean():5.0%} before breaks vs {b.mean():5.0%} before holds")
    pr(f"\n  {'rule':<36}{'agrees with HIS choice':>24}{'wins the race at all moments':>32}")
    RH, RC = rules(H), rules(C)
    res = {}
    for nm in RH:
        h, c = RH[nm], RC[nm]
        hk, ck = h != 0, c != 0
        ag = ((h[hk] > 0).astype(int) == H.his[hk]).mean()
        wn = ((c[ck] > 0).astype(int) == C.brk[ck]).mean()
        res[nm] = (ag, wn)
        pr(f"  {nm:<36}{ag:>12.0%} of {hk.sum():<3}{'':>8}{wn:>12.1%} of {ck.sum():,}")
    # R5: learn HIS choice from the clues
    feats = CL
    pred = np.zeros(len(H))
    for gsit in np.unique(H.sit):
        te = (H.sit == gsit).to_numpy()
        if len(np.unique(H.his[~te])) < 2:
            continue
        sc = StandardScaler().fit(H.loc[~te, feats])
        m = LogisticRegression(C=0.3, max_iter=2000).fit(sc.transform(H.loc[~te, feats]), H.his[~te])
        pred[te] = m.predict(sc.transform(H.loc[te, feats]))
    ag5 = (pred == H.his).mean()
    sc = StandardScaler().fit(H[feats])
    m = LogisticRegression(C=0.3, max_iter=2000).fit(sc.transform(H[feats]), H.his)
    pc = m.predict_proba(sc.transform(C[feats]))[:, 1]
    wn5 = ((pc >= 0.5).astype(int) == C.brk).mean()
    top = np.abs(pc - 0.5) >= np.quantile(np.abs(pc - 0.5), 0.9)
    wn5t = ((pc[top] >= 0.5).astype(int) == C.brk[top]).mean()
    pr(f"  {'R5 model learned from HIS choices':<36}{ag5:>12.0%} of {len(H):<3}{'':>8}{wn5:>12.1%} of {len(C):,}  (its surest 10%: {wn5t:.1%})")
    pr(f"  weights it learned (+ = he breaks): " + ", ".join(f"{k} {w:+.2f}" for k, w in zip(feats, m.coef_[0])))
    pr("\n  PREDICTIONS")
    ags = [v[0] for v in res.values()] + [ag5]
    pr(f"   S1 agreement 40-70%, R1 highest -> {'RIGHT' if all(0.4 <= a <= 0.7 for a in ags) and res['R1 go with the last 30 s push'][0] >= max(ags) - 1e-9 else 'WRONG'} "
       f"({', '.join(f'{a:.0%}' for a in ags)})")
    wns = [v[1] for v in res.values()]
    pr(f"   S2 every rule 45-56% -> {'RIGHT' if all(0.45 <= w <= 0.56 for w in wns) else 'WRONG'} ({', '.join(f'{w:.1%}' for w in wns)})")
    pr(f"   S3 R5 45-56% -> {'RIGHT' if 0.45 <= wn5 <= 0.56 else 'WRONG'} ({wn5:.1%})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
