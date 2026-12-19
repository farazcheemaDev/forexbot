"""THE NASDAQ STUDIES NOT YET RUN ON GOLD - four of them, in one file, predictions first (2026-12-06)

THE USER (2026-12-06): "after everything we have done and studied on nasdaq can we apply our studies on gold also" -> "run all of them on gold".
Already run on gold before today (doc 02): the noise rule and the opening-range breakout (fx_intraday_pub.py: fail), the dip-buy (fx_capit.py: dead),
the scalping menus (cfd_scalp.py / cfd_bigtarget.py: dead), fading a stretch (gold_fade_stretch.py), the inside bar (inside_bar_break.py), bursts,
positioning, the roll, sessions and news jumps (gold_focus.py), the NFP straddle (gold_news_ticks.py: a weak lead). The four never run on gold:

  G1  BEFORE THE FED   long gold from 24 h before each FOMC statement to 5 min before (pre_fomc_vendor.legs, unchanged), 1.72bp (Exness gold spread
                       1.22 + 0.5 slippage, fx_intraday_pub's convention); HistData XAUUSD (DST-gap fixed). Gold has no known sign here, so the
                       verdict is two-sided: a LEAD needs pooled |t| >= 2 with both halves (first 60% of statements / the rest) of the same sign.
  G2  MARKET PROFILE   nq_profile.py's nine rules (80% rule, back to POC, fade the value edge, acceptance, value migration x2, IB break x2, open drive),
                       unchanged, on a gold session of 09:30-16:00 New York (390 one-minute bars, nq_profile's window; gold is electronic and active
                       then) built with fx_intraday_pub.session_df; tick 0.10, cost 1.72bp. HistData has no volume, so the VOL construction weights
                       every minute equally (a minute-count profile) - the plateau check is weaker than on NQ. nq_profile's gate decides.
  G3  ML SCALPING      nq_scalp_ml.py's walk-forward ridge / boosting on the same 390-minute gold sessions, the 13 price features (its 4 volume
                       features dropped), horizons 3 / 5 / 15 / 30 min, test years 2014-2026, top 10% / 2% / 0.5% of predictions; costs 1.72bp
                       (Exness) and 0.25bp (futures-like). A cell counts if net > 0 with day-clustered t >= 3.
  G4  VOLATILITY GATE  the noise rule on gold's own session (fx_intraday_pub INSTR['gold'], 08:20 New York, 310 min), traded only when gold's
                       volatility index GVZ closed above its 1-year median the day before (the VXN gate's twin, nq_noise V3); VIX as the plateau.
                       PASS: gated net > 0 with t >= 2 on BOTH halves (tune = first 60% of sessions).

REGISTERED BEFORE THE FIRST RUN (2026-12-06; prior that any of the four gives a LEAD or PASS: ~10%)
  G1  Gold before the Fed: pooled |t| < 2, or the halves disagree in sign - no lead.                                   (70%)
  G2  0 of 9 profile cells pass; no LEAD.                                                                              (90%)
  G3  Pooled out-of-sample rank IC < 0.03 for every model and horizon; 0 of 18 cells net > 0 with t >= 3 at 1.72bp.    (90%)
  G4  The GVZ-gated noise rule is not positive with t >= 2 on both halves; neither is the VIX-gated one.               (85%)

RESULT (2026-12-06 14:00 UTC, logs/gold_from_nasdaq.txt) - NOTHING; G1-G4 all RIGHT.
  G1  130 statements: +0.035% a statement (t +0.50), won 45%; halves -0.009% / +0.101%; NASDAQ's pre-Fed drift is not in gold.
  G2  0 of 9 profile cells pass or lead; best R4 acceptance holdout +1.21bp (tune -1.06); the '80% rule' touches the far edge 36-37% vs 37-39%
      on random days; R7 open drive underpowered (82 holdout trades) and -8..-11bp.
  G3  pooled IC +0.022 at best (3 min), against 0.058-0.175 needed at 1.72bp; 0 of 18 cells net-positive with t >= 3; at 0.25bp 2 cells
      positive, none significant.
  G4  ungated noise -0.54bp a day; GVZ-gated -0.10bp (tune +0.73, holdout -0.90); VIX-gated -0.36bp. The NASDAQ gate does not transfer.
  With the earlier gold files, every NASDAQ study has now been run on gold; the only gold result standing is the NFP straddle (weak lead).

    python -m backtest.gold_from_nasdaq        writes logs/gold_from_nasdaq.txt
"""
from __future__ import annotations

import sys
from math import sqrt
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import backtest.fx_intraday_pub as FX  # noqa: E402
import backtest.his_hour_drivers as D  # noqa: E402
import backtest.nq_profile as P  # noqa: E402
import backtest.nq_scalp_ml as ML  # noqa: E402
import backtest.pre_fomc_vendor as PF  # noqa: E402
from backtest.fx_anomalies import yf_daily  # noqa: E402
from backtest.his_exit_shape import clustered_t  # noqa: E402

LOG = ROOT / "logs" / "gold_from_nasdaq.txt"
COST_BP = FX.INSTR["gold"][4] + FX.SLIP          # 1.72
OUT: list[str] = []


def say(s=""):
    print(s, flush=True)
    OUT.append(s)


def tstat(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return float(x.mean() / (x.std(ddof=1) / sqrt(len(x)))) if len(x) > 2 and x.std() > 0 else 0.0


def gold_ny_sessions():
    FX.INSTR["gold_ny"] = ("XAUUSD", "America/New_York", "09:30", 390, FX.INSTR["gold"][4])
    A, dates, prev = FX.session_df(pd.read_parquet(FX.HD / "XAUUSD.parquet"), "gold_ny")
    A["v"] = np.ones_like(A["c"])
    return A, dates, prev


# ------------------------------------------------------------------ G1
def g1():
    say("G1  GOLD BEFORE THE FED (long from 24 h before each FOMC statement to 5 min before; HistData XAUUSD; 1.72bp)")
    PF.COST = COST_BP / 1e4
    d = PF.legs(D.load_hd("XAUUSD"), PF.statements())
    r = d.r.to_numpy()
    k = int(len(r) * 0.6)
    t, t1, t2 = tstat(r), tstat(r[:k]), tstat(r[k:])
    say(f"   {len(r)} statements {pd.Timestamp(d.st.iloc[0]):%Y-%m}..{pd.Timestamp(d.st.iloc[-1]):%Y-%m}: mean {r.mean():+.3f}% (t {t:+.2f}), won {np.mean(r > 0) * 100:.0f}%; "
        f"first 60% {r[:k].mean():+.3f}% (t {t1:+.2f}), rest {r[k:].mean():+.3f}% (t {t2:+.2f})")
    yr = d.assign(y=pd.to_datetime(d.st).dt.year).groupby("y").r.mean()
    say("   by year: " + ", ".join(f"{y} {v:+.2f}" for y, v in yr.items()))
    lead = abs(t) >= 2 and np.sign(r[:k].mean()) == np.sign(r[k:].mean())
    say(f"   -> {'LEAD' if lead else 'no lead'}")
    return lead


# ------------------------------------------------------------------ G2
def g2(A, dates):
    say("\nG2  MARKET PROFILE (nq_profile's nine rules on gold 09:30-16:00 New York, tick 0.10, 1.72bp; VOL = minute-count profile)")
    P.TICK, P.COST_BP = 0.10, COST_BP
    roll = np.zeros(len(dates), bool)
    roll[0] = True
    cut = int(P.TUNE * len(dates))
    say(f"   {len(dates)} sessions {dates[0]:%Y-%m}..{dates[-1]:%Y-%m}; tune {cut}, holdout {len(dates) - cut}")
    _, stats, verdicts = P.analyze(A, dates, roll, cut)
    say(f"   {'cell':<34}{'n tune|hold':>13}{'net tune':>10}{'net hold':>10}{'ex t tune':>10}{'ex t hold':>10}{'Holm':>7}  verdict")
    for c in P.CELLS:
        tu, ho = stats["tpo", c]
        say(f"   {c:<34}{tu['n']:>6}|{ho['n']:<6}{tu['net']:>+10.2f}{ho['net']:>+10.2f}{tu['tex']:>+10.2f}{ho['tex']:>+10.2f}{ho.get('padj', 1):>7.2f}  {verdicts[c]}")
    tu, ho = stats["tpo", P.CELLS[0]]
    say(f"   80% rule far-edge touch {tu['hit'] * 100:.1f}% | {ho['hit'] * 100:.1f}% vs random days {tu['ehit'] * 100:.1f}% | {ho['ehit'] * 100:.1f}%")
    return [c for c, v in verdicts.items() if v in ("PASS", "LEAD")]


# ------------------------------------------------------------------ G3
def g3(A, dates, prev):
    say("\nG3  ML SCALPING (nq_scalp_ml's walk-forward, 13 price features, gold 09:30-16:00 New York; test years 2014-2026)")
    X, Y, sess, _ = ML.build(A, dates, prev)
    year = dates.year.to_numpy()[sess]
    test_years = [y for y in sorted(set(year)) if y >= 2014]
    cols = [i for i, c in enumerate(ML.FEATS) if c not in ML.VOLUME]
    models = ML.make_models()
    costs = (COST_BP, 0.25)
    say(f"   {len(X):,} decisions; sigma of the forward move (bp): " + ", ".join(f"{h}m {np.nanstd(Y[h]):.1f}" for h in ML.HORIZONS)
        + "; skill needed at 1.72bp: " + ", ".join(f"{h}m {ML.required_ic(costs[0], np.nanstd(Y[h])):.3f}" for h in ML.HORIZONS))
    say(f"   {'model':<9}{'h':>3}{'IC':>8}{'top':>6}{'trades':>8}{'gross':>8}{'net@1.72':>9}{'t':>6}{'net@0.25':>9}{'t':>6}")
    ics, cells = [], []
    for name in ("ridge", "boosting"):
        for h in ML.HORIZONS:
            if name == "boosting" and h not in (3, 15):
                continue
            pred = ML.walk_forward(X, Y[h], year, models[name], cols, test_years)
            ok = np.isfinite(pred) & np.isfinite(Y[h])
            ic = ML.rank_ic(pred[ok], Y[h][ok])
            ics.append(ic)
            for q in ML.QS:
                sel, n1 = ML.top_trades(pred, Y[h], year, q, costs[0])
                _, n2 = ML.top_trades(pred, Y[h], year, q, costs[1])
                m1, t1 = clustered_t(n1, sess[sel])
                m2, t2 = clustered_t(n2, sess[sel])
                cells.append((name, h, q, m1, t1, m2, t2))
                say(f"   {name:<9}{h:>3}{ic:>+8.3f}{q * 100:>5.1f}%{int(sel.sum()):>8}{n1.mean() + costs[0]:>+8.2f}{m1:>+9.2f}{t1:>+6.1f}{m2:>+9.2f}{t2:>+6.1f}")
    good = [c for c in cells if c[3] > 0 and c[4] >= 3]
    say(f"   largest IC {max(ics):+.3f}; cells net > 0 with t >= 3 at 1.72bp: {len(good)} of {len(cells)}; positive at 0.25bp: {sum(c[5] > 0 for c in cells)}")
    return max(ics), good


# ------------------------------------------------------------------ G4
def prior_flag(series: pd.Series, dates) -> np.ndarray:
    s = series.dropna()
    med = s.rolling(252).median()
    f = (s > med).astype(float).where(med.notna())
    idx = pd.DatetimeIndex(s.index).normalize()
    f.index = idx
    f = f[~f.index.duplicated(keep="last")]
    out = []
    for d in pd.DatetimeIndex(dates):
        prior = f[f.index < d]
        out.append(prior.iloc[-1] if len(prior) else np.nan)
    return np.array(out, float)


def g4():
    say("\nG4  VOLATILITY GATE ON THE NOISE RULE (gold 08:20 New York, 310 min; trade only when the gauge closed above its 1-year median the day before)")
    A, dates, prev = FX.session("gold")
    g, _, nt = FX.noise(A, prev)
    net = g - COST_BP / 1e4 * nt
    cut = int(len(net) * FX.TUNE)
    idx = np.arange(len(net))
    res = {}
    for lab, sym in (("GVZ", "^GVZ"), ("VIX", "^VIX")):
        fl = prior_flag(yf_daily(sym).Close, dates)
        on = fl == 1.0
        a, b = on & (idx < cut), on & (idx >= cut)
        ok = (net[a].mean() > 0 and tstat(net[a]) >= 2 and net[b].mean() > 0 and tstat(net[b]) >= 2)
        res[lab] = ok
        say(f"   {lab}: on {on.mean() * 100:.0f}% of {len(net)} sessions; on-days {net[on].mean() * 1e4:+.2f}bp (t {tstat(net[on]):+.2f}), off-days "
            f"{net[(fl == 0.0)].mean() * 1e4:+.2f}bp; tune {net[a].mean() * 1e4:+.2f} (t {tstat(net[a]):+.2f}), holdout {net[b].mean() * 1e4:+.2f} "
            f"(t {tstat(net[b]):+.2f}) -> {'PASS' if ok else 'no'}")
    say(f"   ungated: {net.mean() * 1e4:+.2f}bp a day (t {tstat(net):+.2f})")
    return res


def main():
    say(f"backtest/gold_from_nasdaq.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; HistData XAUUSD minutes (DST-gap fixed); cost {COST_BP:.2f}bp a trade")
    say("")
    l1 = g1()
    A, dates, prev = gold_ny_sessions()
    l2 = g2(A, dates)
    ic, l3 = g3(A, dates, prev)
    l4 = g4()
    say("\nPREDICTIONS")
    say(f"  G1 no lead before the Fed -> {'RIGHT' if not l1 else 'WRONG'}")
    say(f"  G2 0 of 9 profile cells pass or lead -> {'RIGHT' if not l2 else 'WRONG (' + ', '.join(l2) + ')'}")
    say(f"  G3 IC < 0.03 and 0 cells t >= 3 at 1.72bp (IC {ic:+.3f}, {len(l3)} cells) -> {'RIGHT' if ic < 0.03 and not l3 else 'WRONG'}")
    say(f"  G4 neither gate passes -> {'RIGHT' if not any(l4.values()) else 'WRONG'}")
    LOG.write_text("\n".join(OUT) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
