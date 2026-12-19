"""s155 - The frozen rare-setup rule on data it has never seen: CME NQ futures, 1-second bars, 2025-07-14 .. 2025-12-31 (2026-12-12)

BOUGHT  Databento GLBX.MDP3 NQ.c.0 ohlcv-1s, $19.53 of the free credit (the user: "buy whatever the free credit gets us"; $21.15
  left before, $1.62 after). Days Databento marks degraded: 2025-09-17, 2025-09-24, 2025-11-28 (kept; reported).
THE RULE (frozen in his_rare_search.py, s154): C2 (4h trend and 15-min momentum agree -> that side) & d_y_high in its 2nd-3rd fifth
  & V10 in its 1st-3rd fifth & BIG5 in its 1st-2nd fifth & pace in its top fifth; at most 3 trades a day, 30+ min apart; +-7 race
  within 600 s.
HOW IT IS REBUILT  the same code (his_rule_search.moment, his_rare_search.Rare) on NQ instead of Exness: the 1-minute and 4h chart
  readings from NQ minute bars (Databento, front contract by volume each minute), the per-second price = the last trade of each
  second (forward-filled), PACE = contracts traded per second (Exness counted quotes - the one ingredient that is not the same).
  The fifths are re-measured on THIS sample (the price level and the activity measure differ from Exness 2026), so the rule is
  frozen in RANK terms; nothing in it is chosen here. 10:00 - 19:18 New York, the 17:00 - 18:05 break masked as in s154.
PASS (written before the run)  >= 60% of resolved races on >= 30 trades, one-sided binomial p < 0.05, AND positive after a 0.5-point
  futures cost (one tick in, one out) on the +-7 bracket.
REGISTERED (2026-12-12, before the run)
  F1 the rule does NOT pass: 45-58% of races                                                                        (70%)
  F2 the mirror (other side) loses about as much as the rule gains                                                  (60%)

RESULT (2026-12-12, logs/his_rare_nq2025.txt) - NO PASS: THE RULE DOES NOT CARRY TO NQ 2025. 83 of 165 = 50.3% of races on 69 days
  (p 0.50); the mirror 49.7%, C2 alone 50.0%. After a 0.5-point futures cost the +-7 bracket loses -0.46 points a trade (10/10:
  -0.11, 15/10: -0.39). Months 36-58%. F1 right (50.3%), F2 trivially right (both ~50). Caveat: PACE is contracts per second here,
  quotes per second on Exness; every other ingredient is rebuilt exactly. The s154 lead's out-of-sample record is now: Exness test
  73.5% (34), fresh 7 of 10, NQ 2025 H2 50.3% (165).
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import backtest.his_rule_search as R
import backtest.his_rare_search as S
import backtest.his_rare_check as K
from backtest.his_burst_phase import grid, T_END, day_state

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_rare_nq2025.txt"
SEC = ROOT / "strategy_analysis" / "data" / "nq_1s" / "NQ_c0_ohlcv1s_2025-07-14_2025-12-31.dbn.zst"
CACHE = ROOT / "strategy_analysis" / "data" / "nq_1s" / "rare_moments_2025H2.pkl"


def minute_bars():
    d = pd.concat([pd.read_parquet(ROOT / "strategy_analysis" / "data" / "nq_1m" / f"NQ_{y}.parquet") for y in (2025,)])
    d["ts_event"] = pd.to_datetime(d.ts_event, utc=True)
    d = d.sort_values(["ts_event", "volume"]).drop_duplicates("ts_event", keep="last")      # front contract = busiest each minute
    return pd.DataFrame({"t": (d.ts_event.astype("int64") // 10**6).to_numpy(), "o": d.open.to_numpy(float),
                         "h": d.high.to_numpy(float), "l": d.low.to_numpy(float), "c": d.close.to_numpy(float),
                         "v": d.volume.to_numpy(float)})


def charts_on_nq():
    import backtest.mt5_1m as M
    from backtest.his_chart_link import Charts
    tmp = Path(tempfile.mkdtemp())
    minute_bars().to_parquet(tmp / "USTECm.parquet")
    old, M.OUT = M.OUT, tmp
    try:
        return Charts()
    finally:
        M.OUT = old


def seconds():
    import databento as db
    df = db.DBNStore.from_file(SEC).to_df()
    ts = (df.index.astype("int64") // 10**9).to_numpy()
    return ts, df.close.to_numpy(float), df.volume.to_numpy(float)


def build():
    if CACHE.exists():
        return pd.read_pickle(CACHE)
    C = charts_on_nq()
    ts, px, vol = seconds()
    ny = pd.to_datetime(ts, unit="s", utc=True).tz_convert("America/New_York")
    days = ny.normalize().tz_localize(None)
    rows = []
    for d in pd.unique(days):
        if pd.Timestamp(d).weekday() >= 5:
            continue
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
            if row is None:
                continue
            row.update(day=str(pd.Timestamp(d).date()), t=t, lab=R.race_lab(g, t), split="train")
            rows.append(row)
        print(f"  {pd.Timestamp(d).date()}  moments {len(rows)}", flush=True)
    M = pd.DataFrame(rows)
    pd.to_pickle(M, CACHE)
    return M


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    M = build()
    sp = S.Rare(M)                               # fifths measured on this sample
    rule = K.find_rule(sp)
    pr(f"backtest/his_rare_nq2025.py - NQ 1-second bars 2025-07-14..12-31: {len(M)} moments on {M.day.nunique()} days")
    pr(f"rule (frozen, in rank terms): {sp.name(rule)}")
    ts, px, _ = seconds()
    G = {}

    def path_pnl(day, t, s, tp, sl, cost):
        if day not in G:
            d0 = R.ny0(pd.Timestamp(day))
            m = (ts >= d0 - 60) & (ts <= d0 + T_END + 700)
            G[day] = grid((ts[m] - d0).astype(float), px[m])
        g = G[day]
        p = s * (g[t + 1:t + 601] - g[t])
        up, dn = np.flatnonzero(p >= tp), np.flatnonzero(p <= -sl)
        if len(up) and (not len(dn) or up[0] < dn[0]):
            return tp - cost
        if len(dn):
            return -sl - cost
        return p[-1] - cost

    for lab, r in (("RULE", rule), ("mirror", (rule[0], -1, rule[2])), ("C2 alone", (rule[0], 1, ()))):
        k, side = sp.trades_of(r, "train")
        D = sp.S["train"]
        y = D["y"][k]
        win = side[k] == y
        p = stats.binomtest(int(win.sum()), len(win), 0.5, "greater").pvalue if len(win) else 1.0
        pr(f"\n{lab}: {int(win.sum())}/{len(win)} = {win.mean() * 100:.1f}% of resolved +-7 races (one-sided p {p:.3f}) on "
           f"{len(set(D['day'][k]))} days")
        if lab == "RULE" and len(k):
            for tp, sl in ((7, 7), (10, 10), (15, 10)):
                for cost in (0.5, 2.16):
                    v = np.array([path_pnl(D["day"][i], int(D["t"][i]), int(side[i]), tp, sl, cost) for i in k])
                    pr(f"   bracket {tp}/{sl}, cost {cost} pts: mean {v.mean():+.2f} points a trade, total {v.sum():+.0f}")
            mon = pd.Series(win.astype(float)).groupby(pd.to_datetime(D["day"][k]).to_period("M")).agg(["mean", "size"])
            pr("   by month: " + ", ".join(f"{m_} {r_['mean'] * 100:.0f}%/{int(r_['size'])}" for m_, r_ in mon.iterrows()))
            sides = pd.Series(win).groupby(side[k]).agg(["mean", "size"])
            pr("   by side: " + ", ".join(f"{'buy' if i > 0 else 'sell'} {r_['mean'] * 100:.0f}% of {int(r_['size'])}" for i, r_ in sides.iterrows()))
            deg = np.isin(D["day"][k], ["2025-09-17", "2025-09-24", "2025-11-28"])
            pr(f"   trades on Databento's degraded days: {int(deg.sum())}")
            ok = len(win) >= 30 and win.mean() >= 0.60 and p < 0.05
            v77 = np.array([path_pnl(D["day"][i], int(D["t"][i]), int(side[i]), 7, 7, 0.5) for i in k])
            pr(f"   -> {'PASS' if ok and v77.mean() > 0 else 'no pass'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
