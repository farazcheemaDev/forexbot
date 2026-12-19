"""RETAIL ORDER FLOW BEFORE HIS CLICKS: sub-penny retail prints in QQQ + the mega-caps, and micro-futures split by size (2026-12-15)

THE USER (2026-12-14): "look for clues, anything you have missed, run agents". A data-scout agent found two fields on disk that no
earlier section ever read:
  (1) SUB-PENNY PRINTS. Off-exchange (FINRA TRF, publishers 82 / 83) prints of QQQ, NVDA, MSFT, AAPL, AMZN, GOOGL, META, AVGO, TSLA whose
      price carries a fraction of a cent are retail orders filled by wholesalers. The standard rule (Boehmer, Jones, Zhang, Zhang 2021):
      fraction of a cent in (0.6, 1.0) = a retail BUY, in (0, 0.4) = a retail SELL, 0.4-0.6 left out. his_darkpool / his_lit_flow signed
      these prints by the tick rule and never used the fraction.
  (2) MICRO NASDAQ FUTURES (MNQ) BY SIZE. mnq_trades_his.pkl was always pooled; here 1-2 lot trades (retail) and 5+ lot trades apart,
      and retail minus large.
DATA   the cached 31 windows around his statement clicks (Jan-Sep 2026), 46 clicks; controls = his_lit_flow's (the same sitting,
       +-1..20 minutes on whole minutes, >= 60 s from any click); the +-7 race on Exness ticks (his_race_curve.race2).
READ   signed volume (his way > 0) over the 5 / 15 / 60 / 120 s before the click: A his side vs the sign; B his moment's rank among his
       sitting's moments (Wilcoxon); C trading WITH the top-quintile reading at the sitting moments vs the baseline.
REGISTERED (2026-12-15, before the run)
  R1 A within 35-65% for every reading (75%)      R2 B within 0.40-0.60 (75%)      R3 C within 5 points of the baseline (75%)
RESULT (2026-12-15, logs/his_retail_flow.txt) - R1, R2 RIGHT; R3 WRONG on the low side (rules 48-55% vs the 55.7% baseline).
  6.09M retail sub-penny prints identified (66% buys, $47.3bn); 2.47M outright MNQ trades (81% are 1-2 lots, 7% 5+). 46 clicks, 1,763
  sitting moments. Retail buying minus selling over 5-120 s: his side agrees 44-64%, ranks 0.43-0.58; MNQ 1-2 lots, 5+ lots and their
  difference: 39-57%, ranks 0.45-0.53; smallest p 0.09 (Holm 1.00); trading with the top-quintile reading 48-55% (below the baseline).
  Neither the retail crowd nor the micro-futures traders by size move before his clicks.
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import backtest.his_tape as TP  # noqa: E402
from backtest.his_race_curve import race2  # noqa: E402

DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_retail_flow.txt"
W = (5, 15, 60, 120)


def main():
    from scipy.stats import binomtest, wilcoxon
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    x = TP.entries()
    eq = pickle.loads((DATA / "nasdaq_basic_trades.pkl").read_bytes())
    E = pd.concat(eq.values(), ignore_index=True)
    E = E[E.pub.isin([82, 83])]
    frac = np.round((E.px.to_numpy() * 100) % 1, 4)
    sign = np.where((frac > 0.6) & (frac < 1.0), 1, np.where((frac > 0) & (frac < 0.4), -1, 0))
    E = E.assign(sign=sign)
    E = E[E.sign != 0].sort_values("ns")
    pr(f"backtest/his_retail_flow.py - retail (sub-penny) prints identified: {len(E):,} "
       f"(buys {(E.sign > 0).mean():.0%}); notional {(E.px * E.sz).sum() / 1e9:.1f} $bn")
    mq = pickle.loads((DATA / "mnq_trades_his.pkl").read_bytes())
    M = pd.concat(mq.values(), ignore_index=True)
    M = M[~M.sym.str.contains("-")].sort_values("ns")
    pr(f"  micro-futures trades: {len(M):,} outright; 1-2 lots {(M['size'] <= 2).mean():.0%} of trades, 5+ lots {(M['size'] >= 5).mean():.0%}")
    flows = {
        "retail_shares": (E.ns.to_numpy(), np.r_[0.0, np.cumsum(E.sign * E.sz * E.px)]),
        "retail_count": (E.ns.to_numpy(), np.r_[0.0, np.cumsum(E.sign)]),
    }
    for nm, sel in (("mnq_small", M["size"] <= 2), ("mnq_large", M["size"] >= 5)):
        g = M[sel]
        flows[nm] = (g.ns.to_numpy(), np.r_[0.0, np.cumsum(g.aggr * g["size"])])
    ticks = pickle.loads(TP.TICKS.read_bytes())
    rows = []
    for r in x.itertuples():
        day = ticks.get(r.d)
        if day is None:
            continue
        ts, mid, _ = day
        base = (r.d + pd.Timedelta(hours=9, minutes=30)).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None).value
        others = x[x.d == r.d].t.to_numpy()
        starts = [("his", r.t)] + [("near", r.t + 60 * m) for m in list(range(-20, 0)) + list(range(1, 21))
                                   if np.min(np.abs(others - (r.t + 60 * m))) >= 60]
        for who, t in starts:
            at = base + int(t * 1e9)
            f = {}
            for nm, (ns, cum) in flows.items():
                j = np.searchsorted(ns, at, "right")
                for w in W:
                    i = np.searchsorted(ns, at - w * 10**9, "right")
                    f[f"{nm}_{w}s"] = r.s * (cum[j] - cum[i])
            for w in W:
                f[f"mnq_small_minus_large_{w}s"] = f[f"mnq_small_{w}s"] - f[f"mnq_large_{w}s"] / 5
            rows.append(dict(entry=r.Index, who=who, s=r.s, up=race2(ts, mid, t, 1, 600, 7, 7), **f))
    D = pd.DataFrame(rows)
    H, N = D[D.who == "his"], D[D.who == "near"]
    nb = N.dropna(subset=["up"])
    base = np.where(nb.s > 0, nb.up, 1 - nb.up).mean()
    pr(f"  {len(H)} of his entries, {len(N)} sitting moments; baseline (his side at the sitting moments) {base:.1%}")
    pr(f"\n  {'reading (his way > 0)':<30}{'A agree':>9}{'p':>7}{'B rank':>8}{'p':>7}{'C rule':>8}")
    res = []
    for k in [c for c in D.columns if c.endswith("s") and c not in ("who", "s")]:
        v = H[k][H[k] != 0]
        ag = (v > 0).mean() if len(v) else np.nan
        pa = binomtest(int((v > 0).sum()), len(v)).pvalue if len(v) else np.nan
        rk = []
        for _, g in D.groupby("entry"):
            h, n = g[g.who == "his"], g[g.who == "near"]
            if len(h) and len(n) >= 10:
                rk.append((n[k] < h[k].iat[0]).mean() + 0.5 * (n[k] == h[k].iat[0]).mean())
        rk = np.array(rk)
        pb = wilcoxon(rk - 0.5).pvalue if len(rk) > 5 and np.any(rk != 0.5) else np.nan
        hi = nb[(nb[k] >= nb[k].quantile(0.8)) & (nb[k] > 0)]
        rule = np.where(hi.s > 0, hi.up, 1 - hi.up).mean() if len(hi) else np.nan
        res.append((k, ag, pa, rk.mean(), pb, rule))
        pr(f"   {k:<30}{ag:>8.0%}{pa:>7.2f}{rk.mean():>8.2f}{pb:>7.2f}{rule:>8.0%}")
    A_ = [r[1] for r in res if np.isfinite(r[1])]
    B_ = [r[3] for r in res]
    C_ = [r[5] for r in res if np.isfinite(r[5])]
    ps = sorted((r[2], r[0]) for r in res if np.isfinite(r[2])) + sorted((r[4], r[0] + " rank") for r in res if np.isfinite(r[4]))
    m = len(ps)
    pr(f"\n  smallest p: {min(ps)[1]} {min(ps)[0]:.3f} (Holm over {m}: {min(1, min(ps)[0] * m):.2f})")
    pr("\n  PREDICTIONS")
    pr(f"   R1 A 35-65% -> {'RIGHT' if min(A_) >= 0.35 and max(A_) <= 0.65 else 'WRONG'} ({min(A_):.0%} .. {max(A_):.0%})")
    pr(f"   R2 B 0.40-0.60 -> {'RIGHT' if min(B_) >= 0.40 and max(B_) <= 0.60 else 'WRONG'} ({min(B_):.2f} .. {max(B_):.2f})")
    pr(f"   R3 C within 5 points of {base:.0%} -> {'RIGHT' if all(abs(c - base) <= 0.05 for c in C_) else 'WRONG'} ({min(C_):.0%} .. {max(C_):.0%})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
