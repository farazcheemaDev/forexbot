"""s166 - Levels as confirmation, and what made the same signal work for HIM but not at other moments (2026-12-12)

THE USER (2026-12-12): "sides aren't only his confirmations - maybe he is looking at the support / resistance levels too or something
else from the charts. First test these; then for the rules that agree with his side, see why they did not work in the market at other
moments - what was different between the two windows: their charts, their levels, everything, every combination".
SIDE  each frozen side rule (backtest/his_side_shortlist.rule_sides, S1-S5) gives a side s at a moment. Every feature is ALIGNED to s:
  ROOM ahead = distance to the next level in the trade's direction (buy: 1-min / 4h resistance, yesterday's high; sell: the supports,
  yesterday's low); BEHIND = distance to the level behind; s x (15 / 60-min momentum, vs open, vs VWAP, RSI 1m / 4h - 50, last-10-s
  move V10); plus the unsigned ones (4h ATR, |60-s move|, extreme age, BIG5, AGE, RETRACE, N30, pace, second of minute, time of day).
PART A  LEVEL CONFIRMATIONS (9, fixed): BOUNCE = the level behind is near (lowest fifth of BEHIND), ROOM = the level ahead is far
  (top two fifths of ROOM), BOUNCE & ROOM - for the 1-min, 4h and yesterday's levels. Each x the five rules = 45 cells: agreement with
  his side at his 46 clicks, and the race win on the market.
PART B  CONTRAST: for each rule, HIS-AGREE = his clicks where the rule gave his side; NEAR = the same sittings' control moments
  (+-2..20 min, same second of the minute) where the rule fired. Per aligned feature: rank of HIS-AGREE vs NEAR (Holm over all).
  Then every rule x 1-2 conditions (quintile ranges of the aligned features, edges from market moments) is scored by how much MORE
  often HIS-AGREE falls in it than NEAR (z of the difference, >= 6 of his clicks) - using his clicks only, no market outcome. The top 20
  are then read ONCE on the market.
MARKET (unseen for every choice above: no market outcome was used to choose)  every 37-s moment of the 221 Exness days (his sittings
  +-20 min out) and of 120 NQ days of 2025 H2; the +-7 race win and points after cost (Exness 2.16, NQ 0.5); day-clustered t.
PASS  a cell / combination wins the race above 50% with clustered t >= 2 on BOTH data sets AND is positive after cost on both (Holm
  within its family). Break-even win share: Exness 65%, NQ 54%.
REGISTERED (2026-12-12, before the run)
  C1 no aligned feature separates HIS-AGREE from NEAR at Holm p < 0.05                                           (70%)
  C2 no level confirmation (Part A) wins above 52% of the races on both data sets                                 (85%)
  C3 no contrast-chosen combination (Part B) passes                                                                (90%)
RESULT (2026-12-12, logs/his_rule_contrast.txt) - NOTHING; C1, C2, C3 right. PART A: 45 rule x level-confirmation cells (bounce off the
  level behind, room to the level ahead, both - 1-min, 4h, yesterday) win 48.2-52.9% of the races on the market, 0 above 52% on both
  sets, all negative after cost; at his clicks they fire 0-17 times. PART B: his clicks where a rule gave his side vs the same sittings'
  moments where the rule fired: 92 rule x aligned-feature comparisons, smallest raw p 0.050 (S2, his |60-s move| smaller), smallest
  Holm 1.00 - the moments he took and the ones he left look alike on levels, momentum, RSI, VWAP, pace, timing. The 20 combinations
  that most separate them on his clicks (z +3.5..+5.0 on 6-8 clicks) win 47.8-52.6% on the market, all negative after cost; 0 pass.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import backtest.his_rare_check as K
import backtest.his_rare_nq2025 as N
import backtest.his_tactics_search as TS
from backtest.his_side_shortlist import rule_sides, NAMES
from backtest.his_tactics_him import CACHE as ROWS

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_rule_contrast.txt"
RULES = ("S1", "S2", "S3", "S4", "S5")
RANGES = [(a, b) for a in range(5) for b in range(a, 5) if (a, b) != (0, 4)]
NEED = ["B1", "FX", "SW", "T60", "d_y_low", "ext_age", "V10"]


def aligned(D: pd.DataFrame, s: np.ndarray) -> pd.DataFrame:
    buy = s > 0
    A = pd.DataFrame(index=D.index)
    A["room_1m"] = np.where(buy, D.d_1m_res, D.d_1m_sup)
    A["behind_1m"] = np.where(buy, D.d_1m_sup, D.d_1m_res)
    A["room_4h"] = np.where(buy, D.d_4h_res, D.d_4h_sup)
    A["behind_4h"] = np.where(buy, D.d_4h_sup, D.d_4h_res)
    A["room_yday"] = np.where(buy, D.d_y_high, D.d_y_low)
    A["behind_yday"] = np.where(buy, D.d_y_low, D.d_y_high)
    for k in ("1m_mom15", "1m_mom60", "vs_open", "vs_vwap", "V10"):
        A["al_" + k] = s * D[k].to_numpy(float)
    A["al_rsi1m"] = s * (D["1m_rsi"].to_numpy(float) - 50)
    A["al_rsi4h"] = s * (D["4h_rsi"].to_numpy(float) - 50)
    for k in ("4h_atr", "abs_m60", "ext_age", "BIG5", "AGE", "RETRACE", "N30", "pace", "sec", "tod"):
        A[k] = D[k].to_numpy(float)
    return A


def clustered_t(v, day):
    if len(v) < 10:
        return np.nan
    mu = v.mean()
    g = pd.DataFrame({"d": day, "e": v - mu}).groupby("d").e.sum()
    G = len(g)
    cv = (g ** 2).sum() * G / (G - 1)
    return mu / (np.sqrt(cv) / len(v)) if cv > 0 else np.nan


def holm(ps):
    ps = np.asarray(ps, float)
    out = np.empty(len(ps))
    run = 0.0
    for r, i in enumerate(np.argsort(ps)):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        out[i] = run
    return out


class Market:
    def __init__(self):
        pnl = pd.read_pickle(TS.PNL_CACHE)
        E = K.load()
        Es = pd.concat([E[E.split == s].sort_values(["day", "t"], kind="stable") for s in ("train", "val", "test")], ignore_index=True)
        Q = pd.read_pickle(N.CACHE).sort_values(["day", "t"], kind="stable").reset_index(drop=True)
        self.sets = [("Exness", Es, np.concatenate([pnl[s] for s in ("train", "val", "test")], axis=2), 2.16),
                     ("NQ25", Q, pnl["nq"], 0.5)]
        self.side = {}
        self.al = {}
        for nm, D, _, _ in self.sets:
            rs = pd.DataFrame([rule_sides(r) for r in D[NEED].to_dict("records")])
            for k in RULES:
                s = rs[k].to_numpy()
                self.side[(nm, k)] = s
                self.al[(nm, k)] = aligned(D, np.where(s == 0, 1, s))

    def read(self, k, mask_fn):
        """mask_fn(aligned df, name) -> bool array; returns per set (n, win, t_win, pts, t_pts)"""
        res = {}
        for nm, D, P, cost in self.sets:
            s = self.side[(nm, k)]
            m = (s != 0) & mask_fn(self.al[(nm, k)], nm)
            lab = D.lab.to_numpy()
            r = m & (lab != 0)
            win = (s[r] == lab[r]).astype(float)
            pts = np.where(s[m] > 0, P[0, 0, m], P[0, 1, m]) - cost
            day = D.day.to_numpy()
            res[nm] = (int(r.sum()), win.mean() if len(win) else np.nan, clustered_t(win - 0.5, day[r]),
                       pts.mean() if len(pts) else np.nan, clustered_t(pts, day[m]))
        return res


def fmt(res):
    return "  ".join(f"{nm} {r[1] * 100:5.1f}% of {r[0]:6d} (t {r[2]:+.2f}), pts {r[3]:+.2f} (t {r[4]:+.2f})" for nm, r in res.items())


def passes(res):
    return all(r[0] >= 100 and r[1] > 0.5 and np.nan_to_num(r[2]) >= 2 and r[3] > 0 and np.nan_to_num(r[4]) >= 2 for r in res.values())


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    F = pd.read_pickle(ROWS)
    MK = Market()
    pr("backtest/his_rule_contrast.py - his 46 clicks + same-sitting controls; market = Exness 221 days + NQ 2025 H2 (unseen)")
    # quintile edges of every aligned feature, per rule, from the Exness market moments where the rule fires
    edges = {}
    for k in RULES:
        A = MK.al[("Exness", k)][MK.side[("Exness", k)] != 0]
        edges[k] = {c: np.nanquantile(A[c].to_numpy(float), [0.2, 0.4, 0.6, 0.8]) for c in A.columns}

    def qbin(k, A, c):
        x = A[c].to_numpy(float)
        return np.where(np.isfinite(x), (x[:, None] > edges[k][c][None, :]).sum(1), -1)

    # ---------------- PART A
    pr("\nPART A - LEVEL CONFIRMATIONS (agreement at his 46 clicks | market race win, points after cost)")
    H = F[F.kind == "his"].reset_index(drop=True)
    rsH = pd.DataFrame([rule_sides(r) for r in H[NEED].to_dict("records")])
    confs = []
    for lv in ("1m", "4h", "yday"):
        confs += [(f"BOUNCE {lv}", lambda A, k, lv=lv: qbin(k, A, f"behind_{lv}") == 0),
                  (f"ROOM {lv}", lambda A, k, lv=lv: qbin(k, A, f"room_{lv}") >= 3),
                  (f"BOUNCE&ROOM {lv}", lambda A, k, lv=lv: (qbin(k, A, f"behind_{lv}") == 0) & (qbin(k, A, f"room_{lv}") >= 3))]
    pa_rows = []
    for k in RULES:
        sH = rsH[k].to_numpy()
        AH = aligned(H, np.where(sH == 0, 1, sH))
        for cn, fn in confs:
            mH = (sH != 0) & fn(AH, k)
            ag = int((sH[mH] == H.side.to_numpy()[mH]).sum())
            res = MK.read(k, lambda A, nm, fn=fn, k=k: fn(A, k))
            pa_rows.append((k, cn, ag, int(mH.sum()), res))
    big = []
    for k, cn, ag, n, res in pa_rows:
        mark = " PASS" if passes(res) else ""
        pr(f"  {k} + {cn:<16} his {ag:2d}/{n:2d} | {fmt(res)}{mark}")
        big.append(all(r[1] > 0.52 for r in res.values()))
    pr(f"  cells winning > 52% on both sets: {sum(big)} of {len(big)};  passing: {sum(passes(r[4]) for r in pa_rows)}")

    # ---------------- PART B
    pr("\nPART B - HIS-AGREE clicks vs the same sittings' moments where the rule fired (NEAR)")
    C = F[F.kind == "ctl"].reset_index(drop=True)
    rsC = pd.DataFrame([rule_sides(r) for r in C[NEED].to_dict("records")])
    feat_rows, combos = [], []
    for k in RULES:
        sH, sC = rsH[k].to_numpy(), rsC[k].to_numpy()
        agree = (sH != 0) & (sH == H.side.to_numpy())
        near = sC != 0
        AH = aligned(H, np.where(sH == 0, 1, sH))[agree]
        AC = aligned(C, np.where(sC == 0, 1, sC))[near]
        if len(AH) < 6:
            continue
        for c in AH.columns:
            a, b = AH[c].dropna().to_numpy(float), AC[c].dropna().to_numpy(float)
            if len(a) >= 5 and len(b) >= 20:
                u = stats.mannwhitneyu(a, b, alternative="two-sided")
                feat_rows.append((k, c, len(a), len(b), u.statistic / (len(a) * len(b)), u.pvalue))
        # conditions: aligned feature x quintile range (edges from the market)
        conds = []
        for c in AH.columns:
            qa = qbin(k, AH, c)
            qc = qbin(k, AC, c)
            for lo, hi in RANGES:
                conds.append((f"{c} q{lo + 1}-q{hi + 1}", (qa >= lo) & (qa <= hi), (qc >= lo) & (qc <= hi), c, lo, hi))
        na, nc = len(AH), len(AC)

        def zdiff(ma, mc):
            pa, pc = ma.mean(), mc.mean()
            pp = (ma.sum() + mc.sum()) / (na + nc)
            return (pa - pc) / np.sqrt(pp * (1 - pp) * (1 / na + 1 / nc)) if 0 < pp < 1 else 0.0

        singles = [(zdiff(ma, mc), [(c, lo, hi)], nm, int(ma.sum())) for nm, ma, mc, c, lo, hi in conds if ma.sum() >= 6]
        singles.sort(key=lambda x: -x[0])
        combos += [(z, k, cs, nm, n) for z, cs, nm, n in singles[:60]]
        top = singles[:60]
        for i in range(len(top)):
            for j in range(i + 1, len(top)):
                (c1, l1, h1), (c2, l2, h2) = top[i][1][0], top[j][1][0]
                if c1 == c2:
                    continue
                ma = (qbin(k, AH, c1) >= l1) & (qbin(k, AH, c1) <= h1) & (qbin(k, AH, c2) >= l2) & (qbin(k, AH, c2) <= h2)
                mc = (qbin(k, AC, c1) >= l1) & (qbin(k, AC, c1) <= h1) & (qbin(k, AC, c2) >= l2) & (qbin(k, AC, c2) <= h2)
                if ma.sum() >= 6:
                    combos.append((zdiff(ma, mc), k, [(c1, l1, h1), (c2, l2, h2)], f"{top[i][2]} & {top[j][2]}", int(ma.sum())))
    FR = pd.DataFrame(feat_rows, columns=["rule", "feature", "n_his", "n_near", "rank", "p"])
    FR["holm"] = holm(FR.p)
    FR = FR.sort_values("p")
    pr(f"  features compared: {len(FR)} (rule x aligned feature); smallest Holm {FR.holm.min():.3f}")
    for r in FR.head(10).itertuples():
        pr(f"   {r.rule} {r.feature:<12} his-agree {r.n_his:2d} vs near {r.n_near:4d}: rank {r.rank:.2f}  p {r.p:.4f}  Holm {r.holm:.3f}")
    combos.sort(key=lambda x: -x[0])
    seen, chosen = set(), []
    for z, k, cs, nm, n in combos:
        key = (k, tuple(sorted(cs)))
        if key not in seen:
            seen.add(key)
            chosen.append((z, k, cs, nm, n))
        if len(chosen) == 20:
            break
    pr(f"\n  TOP 20 differences (his clicks only, no market outcome used), read ONCE on the market:")
    res_all = []
    for z, k, cs, nm, n in chosen:
        def fn(A, nmset, k=k, cs=cs):
            m = np.ones(len(A), bool)
            for c, lo, hi in cs:
                q = qbin(k, A, c)
                m &= (q >= lo) & (q <= hi)
            return m
        res = MK.read(k, fn)
        res_all.append(res)
        pr(f"   z {z:+.2f}  {k} & {nm}  (his-agree {n}) | {fmt(res)}{' PASS' if passes(res) else ''}")
    ps = []
    for res in res_all:
        p = max(stats.norm.sf(np.nan_to_num(r[4], nan=-9)) for r in res.values())
        ps.append(p)
    hb = holm(ps)
    pr(f"  passing (both sets, Holm over the 20 on the weaker set's points t): {int(sum(passes(r) and h < 0.05 for r, h in zip(res_all, hb)))}")
    pr("\n  PREDICTIONS")
    pr(f"   C1 no feature separates at Holm < 0.05 -> {'RIGHT' if FR.holm.min() >= 0.05 else 'WRONG'}")
    pr(f"   C2 no level confirmation > 52% on both sets -> {'RIGHT' if not any(big) else 'WRONG'}")
    pr(f"   C3 no contrast combination passes -> {'RIGHT' if not any(passes(r) for r in res_all) else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
