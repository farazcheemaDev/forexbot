"""THE US DOLLAR (DXY) BEFORE HIS CLICKS - his_china.py run on Exness DXYm (2026-12-14). Aligned as 'dollar weaker -> buy NASDAQ'
(DXY falling before his buys). s118 read euro / yen futures and Treasury futures on CME (46 clicks, to 2026-10-29): Holm 1.00.
REGISTERED  D1 no window survives Holm (85%); D2 the rule wins 45-55% (85%).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_dollar.txt"
WIN = [10, 30, 60, 120, 300]


def path(mt5, sym, u, pre, post):
    tk = mt5.copy_ticks_range(sym, (u - pd.Timedelta(seconds=pre)).tz_localize("UTC").to_pydatetime(),
                              (u + pd.Timedelta(seconds=post)).tz_localize("UTC").to_pydatetime(), mt5.COPY_TICKS_ALL)
    if tk is None or len(tk) < 5:
        return None
    t = (pd.to_datetime(tk["time_msc"], unit="ms") - u).total_seconds().to_numpy()
    m = (tk["bid"] + tk["ask"]) / 2
    ok = (tk["bid"] > 0) & (tk["ask"] > 0)
    return t[ok], m[ok]


def main():
    import MetaTrader5 as mt5
    from scipy.stats import wilcoxon
    from backtest.his_decompose import trades
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    X = trades()
    X["utc"] = pd.to_datetime(X.utc)
    X = X[X.utc >= "2026-01-01"].sort_values("utc").reset_index(drop=True)
    allu = X.utc.to_numpy()
    assert mt5.initialize(), mt5.last_error()
    rows, rule = [], []
    try:
        for x in X.itertuples():
            u = pd.Timestamp(x.utc)
            P = path(mt5, "DXYm", u, 1600, 1600)
            if P is None:
                continue
            t, m = P

            def mv(c, n):
                a = np.searchsorted(t, c - n, "right") - 1
                b = np.searchsorted(t, c, "right") - 1
                return np.nan if a < 0 or b < 0 else m[b] - m[a]
            ctl = [k * 60 for k in range(-20, 21) if abs(k) >= 2]
            ctl = [c for c in ctl if np.min(np.abs((allu - np.datetime64(u + pd.Timedelta(seconds=c))) / np.timedelta64(1, "s"))) >= 60]
            r = {"s": x.s}
            for n in WIN:
                his = -x.s * mv(0.0, n)                       # USD/CNH falling = dollar stronger = agrees with a buy
                cs = np.array([mv(float(c), n) for c in ctl])
                cs = cs[np.isfinite(cs)]
                if not np.isfinite(his) or len(cs) < 10:
                    continue
                v = np.concatenate([-cs, cs])                 # controls read on both sides
                r[f"r{n}"] = ((v < his).sum() + 0.5 * (v == his).sum()) / len(v)
                r[f"m{n}"] = his
            rows.append(r)
            N = path(mt5, "USTECm", u, 1300, 2000)
            if N is None:
                continue
            tn, mn = N
            for c in ctl:
                y = mv(float(c), 60)
                if not np.isfinite(y) or y == 0:
                    continue
                side = -np.sign(y)
                i = np.searchsorted(tn, c, "right") - 1
                if i < 0:
                    continue
                seg = side * (mn[i + 1:np.searchsorted(tn, c + 600, "right")] - mn[i])
                up, dn = np.flatnonzero(seg >= 7), np.flatnonzero(seg <= -7)
                if len(up) or len(dn):
                    rule.append(float(len(up) > 0 and (not len(dn) or up[0] < dn[0])))
    finally:
        mt5.shutdown()
    D = pd.DataFrame(rows)
    pr(f"backtest/his_dollar.py - {len(D)} of his NASDAQ clicks with Dollar Index ticks around them")
    ps = []
    for n in WIN:
        rk = D[f"r{n}"].dropna().to_numpy()
        p = wilcoxon(rk - 0.5).pvalue if len(rk) > 10 else np.nan
        ps.append(p)
        agree = (D[f"m{n}"].dropna() > 0).mean()
        pr(f"   last {n:>3} s: dollar moved his way (weaker before his buys / stronger before his sells) at {agree:.0%} of clicks; "
           f"mean rank vs same-sitting moments {rk.mean():.2f}  p {p:.3f}")
    ps = np.array(ps)
    o = np.argsort(ps)
    hp = np.empty_like(ps)
    run = 0.0
    for k, i in enumerate(o):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        hp[i] = run
    pr(f"   Holm-adjusted: {', '.join(f'{n}s {a:.2f}' for n, a in zip(WIN, hp))}")
    pr(f"\n  AS A RULE (NASDAQ's side from the dollar's last 60 s, at {len(rule):,} moments of his sittings): +-7 race won {np.mean(rule):.1%}")
    pr("\n  PREDICTIONS")
    pr(f"   C1 no window survives Holm -> {'RIGHT' if (hp >= 0.05).all() else 'WRONG'} (smallest {hp.min():.2f})")
    pr(f"   C2 rule 45-55% -> {'RIGHT' if 0.45 <= np.mean(rule) <= 0.55 else 'WRONG'} ({np.mean(rule):.1%})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
