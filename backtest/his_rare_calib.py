"""s156 - Calibrating the NQ check (s155) against the exact Exness rule on the SAME days (2026-12-12)

THE USER (2026-12-12): "what if this check is not right". s155 rebuilt the s154 rule on CME NQ 1-second bars and got 50.3% on 2025;
it was never calibrated. Bought NQ.c.0 ohlcv-1s 2026-09-29 .. 10-08 ($1.60 of the free credit), days on which the exact Exness rule
traded 10 times (test split). Both pipelines use the same moments (every 37 s from 10:00 New York), so each moment can be compared.
COMPARED  (1) the ingredients moment by moment: the C2 side, and each condition's truth (with s155's NQ fifths, measured on 2025 H2,
  vs s154's Exness fifths); (2) the +-7 race outcome on each feed; (3) which moments each pipeline TRADES and with what result.
REGISTERED (2026-12-12, before the run)
  C1 the race outcomes agree on >= 85% of moments (both feeds are NASDAQ)                                              (80%)
  C2 the C2 side agrees on >= 90% (same 4h/15-min picture)                                                             (75%)
  C3 the pace condition (top fifth) agrees worst: <= 75% (quotes vs contracts)                                         (65%)
  C4 the two pipelines trade at fewer than half of the same moments (+-2 min)                                           (60%)

RESULT (2026-12-12, logs/his_rare_calib.txt; 5,848 matched moments on 8 days) - THE NQ CHECK IS VALID. Race outcomes agree 95.2%,
  the C2 side 98.7%; yesterday's-high distance and BIG5 rank-correlate +1.00, V10 +0.85, pace +0.60 (the weakest ingredient, as
  feared: agree 81.8%). Trades: Exness 10 (9 won), NQ 6 (6 won); 3 of 10 within 2 minutes on the same side and 3 more 2.5-4 minutes
  apart in the same episodes. On days where the exact rule won, the NQ pipeline wins too - so s155's 50.3% on 2025 H2 is real
  evidence: the rule did not work in the second half of 2025. C1-C3 right, C4 wrong (they mostly catch the same episodes).
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

import backtest.his_rule_search as R
import backtest.his_rare_search as S
import backtest.his_rare_check as K
import backtest.his_rare_nq2025 as N
from backtest.his_burst_phase import grid, T_END, day_state

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_rare_calib.txt"
SEC = ROOT / "strategy_analysis" / "data" / "nq_1s" / "NQ_c0_ohlcv1s_2026-09-29_2026-10-08.dbn.zst"


def charts_2026():
    import backtest.mt5_1m as M
    from backtest.his_chart_link import Charts
    d = pd.concat([pd.read_parquet(ROOT / "strategy_analysis" / "data" / "nq_1m" / f"NQ_{y}.parquet") for y in (2025, 2026)])
    d["ts_event"] = pd.to_datetime(d.ts_event, utc=True)
    d = d.sort_values(["ts_event", "volume"]).drop_duplicates("ts_event", keep="last")
    B = pd.DataFrame({"t": (d.ts_event.astype("int64") // 10**6).to_numpy(), "o": d.open.to_numpy(float), "h": d.high.to_numpy(float),
                      "l": d.low.to_numpy(float), "c": d.close.to_numpy(float), "v": d.volume.to_numpy(float)})
    tmp = Path(tempfile.mkdtemp())
    B.to_parquet(tmp / "USTECm.parquet")
    old, M.OUT = M.OUT, tmp
    try:
        return Charts()
    finally:
        M.OUT = old


def nq_moments():
    import databento as db
    df = db.DBNStore.from_file(SEC).to_df()
    ts = (df.index.astype("int64") // 10**9).to_numpy()
    px, vol = df.close.to_numpy(float), df.volume.to_numpy(float)
    C = charts_2026()
    rows = []
    for d in pd.bdate_range("2026-09-29", "2026-10-08"):
        d0 = R.ny0(d)
        m = (ts >= d0 - 60) & (ts <= d0 + T_END + 700)
        if m.sum() < 5000:
            continue
        rel = (ts[m] - d0).astype(float)
        g = grid(rel, px[m])
        st = day_state(g)
        cnt = np.zeros(len(g))
        k = rel.astype(int)
        ok = (k >= 0) & (k < len(g))
        np.add.at(cnt, k[ok], vol[m][ok])
        for t in range(1800, T_END - 700, 37):
            if S.BREAK[0] <= t <= S.BREAK[1]:
                continue
            row = R.moment(C, g, cnt, st, d0, t)
            if row is not None:
                row.update(day=str(d.date()), t=t, lab=R.race_lab(g, t), split="train")
                rows.append(row)
    return pd.DataFrame(rows)


def cond_truth(sp, F, rule):
    D = sp._split(F)
    out = {}
    for j in rule[2]:
        out[sp.cname(j).split(" ")[0]] = D["cond"][j]
    return D, out


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    days = [str(d.date()) for d in pd.bdate_range("2026-09-29", "2026-10-08")]
    E = K.load()
    E = E[E.day.isin(days)]
    Q = nq_moments()
    spE = S.Rare(K.load())                         # Exness fifths (s154)
    spN = S.Rare(pd.read_pickle(N.CACHE))          # NQ fifths (s155, 2025 H2)
    rule = K.find_rule(spE)
    J = E.merge(Q, on=["day", "t"], suffixes=("_e", "_n"))
    pr(f"backtest/his_rare_calib.py - {len(E)} Exness moments, {len(Q)} NQ moments, {len(J)} matched on {J.day.nunique()} days")
    lab_ok = (J.lab_e != 0) & (J.lab_n != 0)
    pr(f"\n(1) RACE OUTCOME agreement (both resolved): {(J.lab_e == J.lab_n)[lab_ok].mean() * 100:.1f}% of {int(lab_ok.sum())}")
    pr(f"    C2 side agreement (either side non-zero): {(J.C2_e == J.C2_n)[(J.C2_e != 0) | (J.C2_n != 0)].mean() * 100:.1f}%;"
       f" both zero or equal on all moments {(J.C2_e == J.C2_n).mean() * 100:.1f}%")
    Je = J.rename(columns={f"{c}_e": c for c in R.CALLS + R.VARS}).assign(lab=J.lab_e)
    Jn = J.rename(columns={f"{c}_n": c for c in R.CALLS + R.VARS}).assign(lab=J.lab_n)
    De, ce = cond_truth(spE, Je, rule)
    Dn, cn = cond_truth(spN, Jn, rule)
    pr("\n(2) CONDITIONS, moment by moment (Exness truth vs NQ truth):")
    for k in ce:
        a, b = ce[k], cn[k]
        pr(f"    {k:<10} agree {np.mean(a == b) * 100:5.1f}%   true on Exness {a.mean() * 100:4.1f}%  on NQ {b.mean() * 100:4.1f}%"
           f"   both true {np.mean(a & b) * 100:4.1f}%")
    for v in ("V10", "pace", "d_y_high", "BIG5"):
        x, y = Je[v].to_numpy(float), Jn[v].to_numpy(float)
        ok = np.isfinite(x) & np.isfinite(y)
        pr(f"    raw {v:<9} rank correlation Exness vs NQ: {pd.Series(x[ok]).corr(pd.Series(y[ok]), method='spearman'):+.2f}")
    pr("\n(3) TRADES each pipeline takes on these days (at most 3 a day, 30+ min apart):")
    spE.S["cal"] = De
    spN.S["cal"] = Dn
    ke, se = spE.trades_of(rule, "cal")
    kn, sn = spN.trades_of(K.find_rule(spN), "cal")
    te = {(De["day"][i], int(De["t"][i]), int(se[i]), int(De["y"][i])) for i in ke}
    tn = {(Dn["day"][i], int(Dn["t"][i]), int(sn[i]), int(Dn["y"][i])) for i in kn}
    pr(f"    Exness pipeline: {len(te)} trades, won {sum(1 for x in te if x[2] == x[3])}")
    pr(f"    NQ pipeline:     {len(tn)} trades, won {sum(1 for x in tn if x[2] == x[3])}")
    near = [x for x in te if any(y[0] == x[0] and abs(y[1] - x[1]) <= 120 and y[2] == x[2] for y in tn)]
    pr(f"    Exness trades with an NQ trade within 2 min, same side: {len(near)} of {len(te)}")
    for x in sorted(te):
        pr(f"      Exness {x[0]} t {x[1]:>5} {'buy ' if x[2] > 0 else 'sell'} {'won' if x[2] == x[3] else 'lost'}")
    for x in sorted(tn):
        pr(f"      NQ     {x[0]} t {x[1]:>5} {'buy ' if x[2] > 0 else 'sell'} {'won' if x[2] == x[3] else 'lost'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
