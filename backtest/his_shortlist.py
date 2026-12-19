"""THE FROZEN SHORT LIST: the six things we will check on his NEW trades, and nothing else (registered 2026-12-11)

WHY  The council (2026-12-11): 148 studies on 57-59 trades - more feature hunting mostly finds flukes. Freeze the few leads that
  recurred, write the pass lines and a stop date now, score only these on trades we have not seen, and stop.
WHICH TRADES COUNT  NASDAQ trades opened at or after FORWARD_FROM (the day after the last trade in any statement read so far:
  2026-11-16 18:38, second account). Statement times are on the app clock (UTC+5 unless --clock says otherwise).
THE LEADS (each computed on the Exness USTECm tick mid, pulled from MT5 around the trade)
  L1 EDGE         +7 before -7 within 600 s from his click. Pass: win share above 0.55 (same-sitting moments) at one-sided
                  binomial p < 0.05.                                                    In sample: 84-88% (s32, s146).
  L2 PUSH AFTER   his-way move from the click to +90 s, and over the 60 s BEFORE it. Pass: mean +90 s > 0 at t >= 2 AND the
                  mean before within +-2 points (nothing leads).                       In sample: +8.6 at 96 s; before ~0 (s141).
  L3 TURN AFTER   his-way move from his close to +120 s. Pass: mean < 0 at t <= -2.    In sample: -8.5, t -2.6 (s146).
  L4 CLICK DELAY  the click's second of the minute in 5..24. Pass: share above 20/60 at p < 0.05.   In sample 24/46 (s73);
                  drifting (1 of 7, s108).
  L5 RE-JOIN      when the last 3-minute high/low is 30-59 s old, he trades WITH the move (away from that extreme's fade).
                  Pass: share above 0.55 at p < 0.05 (few events expected).            In sample 9 of 10 (s148), 6 of 7 (s149).
  L6 BUSY LAST 10 S  ticks in the last 10 s / the 60 s before divided by 6. Pass: mean log ratio > 0 at t >= 2.
                                                                                       In sample rank 0.58-0.61 (s138).
STOP   at 51 new NASDAQ trades (59 + 51 = 110) or on 2027-10-31, whichever first. Each lead is then CONFIRMED (passes, Holm
  across the six) or DEAD. Before the stop each is printed with its running numbers and 'recording'. No lead is added, dropped
  or redefined; a change makes the registry hash differ and the script refuses to score.
    python -m backtest.his_shortlist <statement.csv> [--clock=5]   (MT5 open; statement columns as his_statement_*_trades.csv)
    python -m backtest.his_shortlist --reference                   (the same checks on the known 2026 trades: IN SAMPLE, not scored)
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_shortlist.txt"

REGISTRY = {
    "registered": "2026-12-11 19:00 UTC",
    "forward_from_utc": "2026-11-17 00:00",
    "symbol": "NASDAQ", "race_pts": 7, "race_s": 600,
    "L1": {"base": 0.55, "p": 0.05},
    "L2": {"after_s": 90, "before_s": 60, "t": 2.0, "before_abs_max": 2.0},
    "L3": {"after_close_s": 120, "t": -2.0},
    "L4": {"sec_lo": 5, "sec_hi": 24, "base": 20 / 60, "p": 0.05},
    "L5": {"age_lo": 30, "age_hi": 59, "look_s": 180, "base": 0.55, "p": 0.05},
    "L6": {"last_s": 10, "prior_s": 60, "t": 2.0},
    "stop_new_trades": 51, "stop_date": "2027-10-31", "family": "holm",
}
REGISTRY_SHA256 = "0411c4669aba85dd22b5dce899b0eb7227f9e557db37a5098013cc6a1a762cd7"


def digest() -> str:
    return hashlib.sha256(json.dumps(REGISTRY, sort_keys=True).encode()).hexdigest()


def pull(o_utc, c_utc):
    import MetaTrader5 as mt5
    assert mt5.initialize(), mt5.last_error()
    tk = mt5.copy_ticks_range("USTECm", (o_utc - pd.Timedelta(minutes=5)).tz_localize("UTC").to_pydatetime(),
                              (max(c_utc, o_utc + pd.Timedelta(seconds=600)) + pd.Timedelta(minutes=3)).tz_localize("UTC").to_pydatetime(),
                              mt5.COPY_TICKS_ALL)
    if tk is None or len(tk) < 50:
        return None
    t = (pd.to_datetime(tk["time_msc"], unit="ms") - o_utc).total_seconds().to_numpy()
    return t, (tk["bid"] + tk["ask"]) / 2


def check(o_utc, c_utc, s):
    p = pull(o_utc, c_utc)
    if p is None:
        return None
    t, mid = p
    at = lambda x: mid[max(np.searchsorted(t, x, "right") - 1, 0)]
    R = REGISTRY
    m0 = at(0.0)
    i0 = np.searchsorted(t, 0.0, "right") - 1
    path = s * (mid[i0:] - m0)
    tt = t[i0:]
    w = tt <= R["race_s"]
    up, dn = np.flatnonzero(path[w] >= R["race_pts"]), np.flatnonzero(path[w] <= -R["race_pts"])
    race = np.nan if not len(up) and not len(dn) else float(len(up) > 0 and (not len(dn) or up[0] < dn[0]))
    hold = (c_utc - o_utc).total_seconds()
    g = np.array([at(float(x)) for x in range(-180, 1)])
    ih, il = int(np.argmax(g)), int(np.argmin(g))
    age, fade = (180 - ih, -1) if ih >= il else (180 - il, 1)
    n_last = np.sum((t > -10) & (t <= 0))
    n_prior = np.sum((t > -70) & (t <= -10))
    return dict(race=race,
                before=s * (m0 - at(-60.0)), after90=s * (at(90.0) - m0),
                turn=s * (at(hold + 120.0) - at(hold)),
                sec=o_utc.second, ext_age=age, with_move=float(s == -fade),
                busy=np.log((n_last + 1) / (n_prior / 6 + 1)))


def judge(T: pd.DataFrame) -> list[tuple]:
    R = REGISTRY
    out = []
    x = T.race.dropna()
    p1 = stats.binomtest(int(x.sum()), len(x), R["L1"]["base"], "greater").pvalue if len(x) else 1.0
    out.append(("L1 edge", f"{int(x.sum())} of {len(x)} = {x.mean() * 100 if len(x) else 0:.0f}% vs 55%", p1))
    a = T.after90
    ta = a.mean() / (a.std() / np.sqrt(len(a))) if len(a) > 1 else 0.0
    p2 = stats.t.sf(ta, len(a) - 1) if len(a) > 1 and abs(T.before.mean()) <= R["L2"]["before_abs_max"] else 1.0
    out.append(("L2 push after", f"+90 s {a.mean():+.1f} (t {ta:+.1f}), before {T.before.mean():+.1f}", p2))
    b = T.turn
    tb = b.mean() / (b.std() / np.sqrt(len(b))) if len(b) > 1 else 0.0
    out.append(("L3 turn after exit", f"+120 s after close {b.mean():+.1f} (t {tb:+.1f})", stats.t.cdf(tb, len(b) - 1) if len(b) > 1 else 1.0))
    k = int(T.sec.between(R["L4"]["sec_lo"], R["L4"]["sec_hi"]).sum())
    out.append(("L4 click delay 5-24 s", f"{k} of {len(T)} (base 33%)", stats.binomtest(k, len(T), R["L4"]["base"], "greater").pvalue if len(T) else 1.0))
    e = T[T.ext_age.between(R["L5"]["age_lo"], R["L5"]["age_hi"])]
    k5 = int(e.with_move.sum())
    out.append(("L5 re-join 30-59 s", f"{k5} of {len(e)} with the move", stats.binomtest(k5, len(e), R["L5"]["base"], "greater").pvalue if len(e) else 1.0))
    bz = T.busy
    tz = bz.mean() / (bz.std() / np.sqrt(len(bz))) if len(bz) > 1 else 0.0
    out.append(("L6 busy last 10 s", f"log ratio {bz.mean():+.2f} (t {tz:+.1f})", stats.t.sf(tz, len(bz) - 1) if len(bz) > 1 else 1.0))
    ps = np.array([o[2] for o in out])
    order = np.argsort(ps)
    holm = np.empty(6)
    run = 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (6 - r) * ps[i]))
        holm[i] = run
    return [(o[0], o[1], o[2], h) for o, h in zip(out, holm)]


def main(argv):
    if digest() != REGISTRY_SHA256:
        sys.exit(f"REGISTRY CHANGED: {digest()} vs pinned {REGISTRY_SHA256} - refusing to score")
    clock = 5.0
    args = [a for a in argv if not a.startswith("--clock=")]
    for a in argv:
        if a.startswith("--clock="):
            clock = float(a.split("=")[1])
    ref = "--reference" in args
    rows = []
    if ref:
        from backtest.his_decompose import trades
        X = trades()
        for r in X.itertuples():
            o = pd.Timestamp(r.utc)
            rows.append((o, o + pd.Timedelta(seconds=float(r.hold)), int(r.s)))
    else:
        S = pd.read_csv(args[0])
        S = S[S.symbol.str.upper().str.startswith(REGISTRY["symbol"])]
        for r in S.itertuples():
            o = pd.to_datetime(r.open_time, dayfirst=True) - pd.Timedelta(hours=clock)
            c = pd.to_datetime(r.close_time, dayfirst=True) - pd.Timedelta(hours=clock)
            if o >= pd.Timestamp(REGISTRY["forward_from_utc"]):
                rows.append((o, c, 1 if r.side.upper() == "BUY" else -1))
    res = [dict(open_utc=o, **v) for o, c, s in rows if (v := check(o, c, s)) is not None]
    T = pd.DataFrame(res)
    head = ("REFERENCE - IN SAMPLE (the trades the leads came from; NOT a test)" if ref
            else f"FORWARD - NASDAQ trades opened from {REGISTRY['forward_from_utc']} UTC")
    lines = [f"backtest/his_shortlist.py  registry {digest()[:12]} (pinned)", head, f"trades scored: {len(T)}"]
    if len(T):
        stop = (not ref) and (len(T) >= REGISTRY["stop_new_trades"] or pd.Timestamp.now() >= pd.Timestamp(REGISTRY["stop_date"]))
        for name, txt, p, h in judge(T):
            st = ("CONFIRMED" if h < 0.05 else "DEAD") if stop else ("in sample" if ref else "recording")
            lines.append(f"  {name:<24}{txt:<44} p {p:.3f}  Holm {h:.3f}  {st}")
        if not ref:
            lines.append(f"  stop at {REGISTRY['stop_new_trades']} new trades or {REGISTRY['stop_date']}: {len(T)} so far")
    print("\n".join(lines))
    if not ref:
        LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    else:
        (ROOT / "logs" / "his_shortlist_reference.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
