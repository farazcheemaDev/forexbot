"""s124 - THE LEADER OF THE SECOND: whichever market moved first in the seconds before his click (2026-12-05)

THE USER (2026-12-05): "there must be something" -> "do 3". Every cross-market test so far read ONE market at a time against his side
(s44 ES, s68 ES lead, s78 VIX, s79 world indices, s89 lit flow, s106 after the click, s116 fair value, s118 macro futures). None asked:
'at this second, which market is ahead of NASDAQ - whichever one it is - and which way is it pointing?' A discretionary tape reader who
watches a screen of quotes would see THAT, not any fixed market. This file builds it from the data on disk (nothing bought).

DATA  the 31 CME windows of his 46 statement clicks (~42 min each), 1-second marks, the last value at or before each second:
  NQ (CME NQ mid, nq_bbo1s.pkl) - the target;  candidates (17): ES RTY ZN ZB 6E 6J GC CL (CME mids, cross_bbo1s.pkl), QQQ and the 8
  mega-caps NVDA MSFT AAPL AMZN GOOGL META AVGO TSLA one by one (Nasdaq lit prints, nasdaq_basic_trades.pkl, the late-reporting FINRA
  facilities 82 / 83 left out), VIX front future (vx_bbo1s_windows.parquet). The 7 later clicks have no cross-market data and are left out.
SIGN  each market is signed by the sign of its 10-second return correlation with NQ over all window seconds (label-free), so +1 = the way
  that market moves when NASDAQ goes up.  SCALE  each market's W-second move is divided by its own sigma of W-second moves in that window.
  z_k(t) = sign_k x (p_k(t) - p_k(t - W)) / sigma_W,k, for the W seconds up to and including the click second t.
TWO LEADER RULES (fixed before the first run)
  D1 LEADER   k* = the candidate with the largest |z_k|; call = sign(z_k*)             ('the market moving hardest points the way')
  D2 GAP      k* = the candidate with the largest |z_k - z_NQ|; call = sign(z_k* - z_NQ) ('NASDAQ catches up with whoever is ahead of it')
  W = 5, 10, 30 s;  subset ALL or STRONG (the leader's |score| in the top third of the CONTROL moments' scores for that rule and W)
  = 2 x 3 x 2 = 12 cells.
OUTCOME  the +-7 race on the NQ mid from the click second: +1 if NQ gains 7 points before losing 7 within 600 s, -1 the other way,
  unresolved dropped.  MOMENTS  his clicks (side s) and CONTROLS = every 15th second of every window, >= 60 s from any click.
MEASURES  (a) at his clicks: share of calls equal to his side (binomial vs 50%);  (b) as a rule at the controls: share of calls that win the
  race, mean over windows minus 50% with a window-clustered t, and on each half of the windows by date;  (c) which market is k* at his
  clicks vs the controls (chi-square on the market families: S&P/Russell, QQQ, mega-caps, rates, FX, commodities, VIX).
POWER  with ~45 clicks a cell detects an agreement of ~70% at p < 0.01 (his own win rate on these races is ~88%); smaller leans are 'cannot
  tell'.  A LEAD needs agreement >= 65% at Holm p < 0.05 over the 12 cells AND the same cell winning >= 55% of control races on BOTH halves.

REGISTERED BEFORE THE FIRST RUN (2026-12-05)
  S0  Sanity: his side wins the NQ +-7 race at >= 80% of his resolved clicks.                                   (90%)
  P1  D1: agreement with his side 40-60% in all 6 cells; none passes Holm.                                      (80%)
  P2  D2: agreement 40-60% in all 6 cells; none passes Holm.                                                    (75%)
  P3  As rules at the controls every cell wins 46-54% of races (window-clustered |t| < 2.5).                    (80%)
  P4  The leader's family at his clicks is distributed like at the controls (chi-square p > 0.05, D1 W=10).     (75%)
  My prior that this produces a LEAD: 5-10%.

RESULT (2026-12-05 00:59 UTC, logs/his_second_leader.txt) - NO LEAD. 46 clicks, 5,113 controls; his side wins 39 of 45 NQ races (87%, S0 right).
  Agreement of the leader's call with his side: ALL cells 41-59% (n 46), STRONG cells 29-67% (n 14-21); smallest p 0.18, Holm 1.00 everywhere.
  As rules at the controls 49.1-51.7% of races; the one edge-of-registration cell (D2 W5 ALL: NQ catching up with whichever market moved most
  beyond it in 5 s) wins 51.7% (t +2.50, both halves 52.0 / 51.5%) - a real sliver, worth ~0.2 points of a 7-point race against a ~2-point
  spread, and his side agrees with it only 54%. Who leads at his clicks: mega-caps 46% (controls 44%), rates 26% (14%), commodities 2% (14%),
  chi-square p 0.12 - the rates share echoes s118's bond lean, post hoc and not significant.
  P1 / P2 WRONG only through the small STRONG cells (39% / 67%, 29% / 38%, none near significance); P3 WRONG by D2 W5's t 2.50 (51.7%);
  P4 right. Whatever he reads at the second, it is not 'the market ahead of NASDAQ right now'.

    python -m backtest.his_second_leader
"""
from __future__ import annotations

import pickle
import sys
from math import comb
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.his_post_click_lead import DARK, FUT, MEGA, on_grid, vix_series  # noqa: E402

DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_second_leader.txt"
CANDS = ["ES", "RTY", "ZN", "ZB", "6E", "6J", "GC", "CL", "QQQ", *MEGA, "VIX"]
FAMILY = {"ES": "S&P/Russell", "RTY": "S&P/Russell", "QQQ": "QQQ", "ZN": "rates", "ZB": "rates", "6E": "FX", "6J": "FX",
          "GC": "commodities", "CL": "commodities", "VIX": "VIX", **{m: "mega-caps" for m in MEGA}}
WS = (5, 10, 30)
RACE, HORIZON, CTRL_STEP, GAP = 7.0, 600, 15, 60


def windows():
    import backtest.his_tape as TP
    x = TP.entries()
    nq = pickle.loads((DATA / "nq_bbo1s.pkl").read_bytes())
    cr = pickle.loads((DATA / "cross_bbo1s.pkl").read_bytes())
    tr = pickle.loads((DATA / "nasdaq_basic_trades.pkl").read_bytes())
    vx = pd.read_parquet(DATA / "vx_bbo1s_windows.parquet")
    out = []
    for key, s in nq.items():
        a, b = pd.Timestamp(key[0]), pd.Timestamp(key[1])
        grid = pd.date_range(a, b, freq="1s")
        X = {"NQ": on_grid(s, grid)}
        for k, sym in FUT.items():
            v = cr.get((sym, key[0]))
            if v is not None:
                X[k] = on_grid(v, grid)
        T = tr.get(key)
        if T is not None:
            lit = T[~T.pub.isin(DARK)]
            sec = pd.to_datetime(lit.ns.to_numpy())
            for sym in ("QQQ",) + MEGA:
                m = (lit.sym == sym).to_numpy()
                if m.any():
                    X[sym] = on_grid(pd.Series(lit.px.to_numpy()[m], index=sec[m]), grid)
        X["VIX"] = on_grid(vix_series(vx, a, b), grid)
        cl = x[(x.utc >= a) & (x.utc <= b)]
        if len(cl):
            out.append(dict(a=a, grid=grid, X=X, clicks=[(r.utc, int(r.s)) for r in cl.itertuples()]))
    return sorted(out, key=lambda w: w["a"])


def signs(W, lag=10):
    sg = {}
    for k in CANDS:
        xs, ys = [], []
        for w in W:
            if k in w["X"]:
                a, b = w["X"][k], w["X"]["NQ"]
                ra, rb = a[lag:] - a[:-lag], b[lag:] - b[:-lag]
                ok = np.isfinite(ra) & np.isfinite(rb)
                xs.append(ra[ok][::lag])
                ys.append(rb[ok][::lag])
        if xs and sum(len(v) for v in xs) > 100:
            c = np.corrcoef(np.concatenate(xs), np.concatenate(ys))[0, 1]
            sg[k] = 1.0 if c >= 0 else -1.0
    return sg


def race(v: np.ndarray, i0: int) -> float:
    p0 = v[i0]
    if not np.isfinite(p0):
        return np.nan
    path = v[i0 + 1:i0 + 1 + HORIZON] - p0
    up, dn = np.flatnonzero(path >= RACE), np.flatnonzero(path <= -RACE)
    if not len(up) and not len(dn):
        return np.nan
    if not len(dn):
        return 1.0
    if not len(up):
        return -1.0
    return 1.0 if up[0] < dn[0] else -1.0


def zscores(w, sg, W):
    """{market: z array} for the W-second move ending at each second (z[i] uses p[i] - p[i - W])."""
    out = {}
    for k, v in w["X"].items():
        if k != "NQ" and k not in sg:
            continue
        d = np.full(len(v), np.nan)
        d[W:] = v[W:] - v[:-W]
        dd = d[np.isfinite(d)]
        if len(dd) < 200 or dd.std(ddof=1) <= 0:
            continue
        out[k] = (sg.get(k, 1.0) if k != "NQ" else 1.0) * d / dd.std(ddof=1)
    return out


def leader(Z, i, rule):
    """(market, call, |score|) for the moment i, or None."""
    if "NQ" not in Z or not np.isfinite(Z["NQ"][i]):
        return None
    best = None
    for k in CANDS:
        if k not in Z or not np.isfinite(Z[k][i]):
            continue
        sc = Z[k][i] if rule == "D1" else Z[k][i] - Z["NQ"][i]
        if best is None or abs(sc) > abs(best[2]):
            best = (k, sc, sc)
    if best is None or best[1] == 0:
        return None
    return best[0], float(np.sign(best[1])), abs(best[2])


def collect(Wl, sg):
    rows = []
    for wi, w in enumerate(Wl):
        n = len(w["grid"])
        nq = w["X"]["NQ"]
        offs = [int((t - w["a"]).total_seconds()) for t, _ in w["clicks"]]
        moments = [(i0, s, True) for i0, (_, s) in zip(offs, w["clicks"]) if max(WS) <= i0 < n - 1]
        moments += [(j, 0, False) for j in range(max(WS), n - 1, CTRL_STEP) if min(abs(j - o) for o in offs) >= GAP]
        Zs = {W: zscores(w, sg, W) for W in WS}
        for i0, s, his in moments:
            r = dict(w=wi, his=his, s=s, out=race(nq, i0))
            for W in WS:
                for rule in ("D1", "D2"):
                    L = leader(Zs[W], i0, rule)
                    if L:
                        r[f"{rule}_{W}_k"], r[f"{rule}_{W}_c"], r[f"{rule}_{W}_a"] = L
            rows.append(r)
    return pd.DataFrame(rows)


def binom_p(k, n):
    return float(stats.binomtest(k, n, 0.5).pvalue) if n else np.nan


def holm(ps):
    o = np.argsort(ps)
    m, adj, run = len(ps), np.empty(len(ps)), 0.0
    for r, i in enumerate(o):
        run = max(run, min(1.0, (m - r) * ps[i]))
        adj[i] = run
    return adj


def clustered(df, col):
    """Mean over windows of (win share - 0.5) and its t, for the rule calls in col vs the race outcome."""
    g = df.groupby("w").apply(lambda d: (d[col] == d.out).mean() - 0.5, include_groups=False)
    g = g.dropna()
    return float(g.mean()), float(g.mean() / (g.std(ddof=1) / np.sqrt(len(g)))) if len(g) > 2 else np.nan, len(g)


def main():
    Wl = windows()
    sg = signs(Wl)
    D = collect(Wl, sg)
    H, C = D[D.his], D[~D.his]
    half = len(Wl) // 2
    L = [f"backtest/his_second_leader.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; {len(Wl)} CME windows, {len(H)} of his clicks, "
         f"{len(C)} controls (every {CTRL_STEP} s, >= {GAP} s from a click); race +-{RACE:g} NQ points within {HORIZON} s",
         "   signs vs NQ: " + ", ".join(f"{k} {'+' if v > 0 else '-'}" for k, v in sg.items()), ""]
    Hr = H[H.out.notna()]
    s0 = float((Hr.s == Hr.out).mean())
    L.append(f"S0 his side wins the NQ race at {(Hr.s == Hr.out).sum()} of {len(Hr)} resolved clicks = {s0 * 100:.0f}%  "
             f"(controls: {C.out.notna().sum()} resolved, {np.mean(C.out.dropna() > 0) * 100:.0f}% up)")
    L += ["", f"   {'cell':<16}{'his n':>6}{'agree':>7}{'p':>8}{'Holm':>7} | {'ctrl n':>7}{'wins':>7}{'excess':>8}{'t(win)':>8}"
          f"{'half 1':>8}{'half 2':>8}"]
    cells, ps = [], []
    for rule in ("D1", "D2"):
        for W in WS:
            c, a = f"{rule}_{W}_c", f"{rule}_{W}_a"
            if c not in D:
                continue
            thr = float(np.nanquantile(C[a], 2 / 3))
            for sub in ("ALL", "STRONG"):
                h = H[H[c].notna()] if sub == "ALL" else H[H[c].notna() & (H[a] >= thr)]
                k_ = int((h[c] == h.s).sum())
                n_ = len(h)
                cc = C[C[c].notna() & C.out.notna()]
                if sub == "STRONG":
                    cc = cc[cc[a] >= thr]
                m, t, nw = clustered(cc, c)
                h1 = cc[cc.w < half]
                h2 = cc[cc.w >= half]
                cells.append(dict(cell=f"{rule} W{W} {sub}", n=n_, k=k_, agree=k_ / n_ if n_ else np.nan, cn=len(cc),
                                  win=float((cc[c] == cc.out).mean()), ex=m, t=t,
                                  h1=float((h1[c] == h1.out).mean()), h2=float((h2[c] == h2.out).mean())))
                ps.append(binom_p(k_, n_))
    adj = holm(np.array(ps))
    for r, p, q in zip(cells, ps, adj):
        r["p"], r["holm"] = p, q
        L.append(f"   {r['cell']:<16}{r['n']:>6}{r['agree'] * 100:>6.0f}%{p:>8.3f}{q:>7.2f} | {r['cn']:>7}{r['win'] * 100:>6.1f}%"
                 f"{r['ex'] * 100:>+7.1f}%{r['t']:>+8.2f}{r['h1'] * 100:>7.1f}%{r['h2'] * 100:>7.1f}%")
    # P4: who leads
    col = "D1_10_k"
    fam_h = H[col].dropna().map(FAMILY).value_counts()
    fam_c = C[col].dropna().map(FAMILY).value_counts()
    fams = sorted(set(fam_h.index) | set(fam_c.index))
    obs = np.array([fam_h.get(f, 0) for f in fams], float)
    exp = np.array([fam_c.get(f, 0) for f in fams], float)
    exp = exp / exp.sum() * obs.sum()
    keep = exp > 0
    chi = stats.chisquare(obs[keep], exp[keep])
    L += ["", "   leader's family, D1 W=10 (his clicks vs controls):"]
    for f in fams:
        L.append(f"     {f:<14} his {int(fam_h.get(f, 0)):>3} ({fam_h.get(f, 0) / fam_h.sum() * 100:4.0f}%)   controls "
                 f"{int(fam_c.get(f, 0)):>5} ({fam_c.get(f, 0) / fam_c.sum() * 100:4.0f}%)")
    L.append(f"     chi-square p {chi.pvalue:.3f}")
    # verdicts
    p1 = all(0.40 <= r["agree"] <= 0.60 and r["holm"] >= 0.05 for r in cells if r["cell"].startswith("D1"))
    p2 = all(0.40 <= r["agree"] <= 0.60 and r["holm"] >= 0.05 for r in cells if r["cell"].startswith("D2"))
    p3 = all(0.46 <= r["win"] <= 0.54 and abs(r["t"]) < 2.5 for r in cells)
    lead = [r["cell"] for r in cells if r["agree"] >= 0.65 and r["holm"] < 0.05 and r["h1"] >= 0.55 and r["h2"] >= 0.55]
    L += ["", "PREDICTIONS",
          f"  S0 his side wins >= 80% ({s0 * 100:.0f}%) -> {'RIGHT' if s0 >= 0.80 else 'WRONG'}",
          f"  P1 D1 agreement 40-60% in all cells, none passes Holm -> {'RIGHT' if p1 else 'WRONG'}",
          f"  P2 D2 agreement 40-60% in all cells, none passes Holm -> {'RIGHT' if p2 else 'WRONG'}",
          f"  P3 every cell wins 46-54% of control races, |t| < 2.5 -> {'RIGHT' if p3 else 'WRONG'}",
          f"  P4 leader family at his clicks like the controls (p {chi.pvalue:.3f}) -> {'RIGHT' if chi.pvalue > 0.05 else 'WRONG'}",
          "", "VERDICT: " + ("LEAD in " + ", ".join(lead) if lead else "NO LEAD - the market ahead of NASDAQ at his second does not carry his side")]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
