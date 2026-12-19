"""s125 - THE MICRO-DIP: is the small pullback just before his clicks a rule anyone can trade? (2026-12-06)

THE USER (2026-12-06): "run the micro dip test". s113 (his_subsecond.py) found, on CME prints, that the price moves his way by ~+0.7 points
from T-5 s to T-3 s and then gives it back to ~+0.07 by T-0.5 s - a small push his way, then a small pullback - and he clicks into it; the
market then drifts his way ~a point every 5 s. If that shape, wherever it appears, is followed by a move in the push's direction, part of
his side is a micro pattern we can trade ourselves. This tests the shape as a rule on every second of the Exness tick days.

DATA  Exness USTECm ticks (mid and spread, ms; 09:30-19:30 New York): 182 days 2026-01..09 (ustec_tick_days.pkl; split by date: first
  60% TUNE, rest HOLDOUT) and 49 later days 2026-09-15..11-20 never used in any rule here (fresh/ustec_tick_days_fresh.pkl) = FRESH.
  Prices are as of each instant (the last tick at or before it).
THE SHAPE  at decision second t: a = p(t-3) - p(t-5) (the push), b = p(t-0.5) - p(t-3) (the pullback). S(A, B) fires when |a| >= A,
  sign(b) = -sign(a), |b| >= B; side = sign(a) (with the push, into the pullback - what he did). Cells S(0.5, 0.4), S(1.0, 0.75),
  S(2.0, 1.5) (points; the first is s113's own size).
PURE REVERSAL (the simpler cousin)  R(X): side = -sign(p(t-0.5) - p(t-5)) when |that move| >= X; X = 1, 2, 4 points.
TRADE  entry at t at the mid; the +-7 race on the mid (first passage within 600 s; unresolved dropped); NET = 7 x (+1 / -1) - the Exness
  spread at t (points). Break-even win share = (7 + spread) / 14 (~0.65 at a ~2-point spread). After a signal no new one for 30 s.
  t-statistics clustered by day.
AT HIS CLICKS  for his 46 statement clicks on the Exness days: the share whose shape fires WITH his side, against the share of all
  seconds where it fires (either side) - is his click enriched for the shape?

REGISTERED BEFORE THE FIRST RUN (2026-12-06)
  D1  S(0.5, 0.4) fires with his side at his clicks at least 1.5 x as often as it fires at ordinary seconds.        (55%)
  D2  As a rule, no cell wins >= 56% of races on both TUNE and HOLDOUT, and every cell's net per trade is < 0 after
      the Exness spread on every period.                                                                           (85%)
  D3  The pure-reversal cells R(X) win 47-53% on every period.                                                     (80%)
  Prior of a TRADABLE lead (win share >= break-even on TUNE, HOLDOUT and FRESH): ~3%; of a real but untradable lean (>= 52.5% with
  day-clustered t >= 3 on all three periods): ~25%.

RESULT (2026-12-06 14:52 UTC, logs/his_microdip.txt) - NO EDGE. D2, D3 right; D1 wrong (x1.42, just under 1.5).
  As a rule every cell wins 49.5-50.9% of +-7 races on TUNE (109 days), HOLDOUT (73) and FRESH (49): the push-then-pullback shape and the plain
  seconds-scale reversal carry NO direction (21,950-99,747 signals a cell). Net -1.1..-2.4 points a trade = the spread. At his 42 clicks the
  shape appears with his side 7 times, against him 3 (S(0.5,0.4)): his clicks sit in a pullback a little more often than chance (x1.42), but
  the pullback itself predicts nothing - it is his habit of entering on a small dip (s30, s113), not the source of his side.

    python -m backtest.his_microdip
"""
from __future__ import annotations

import pickle
import sys
from math import sqrt
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_microdip.txt"
RACE, HORIZON, GAP = 7.0, 600, 30
SHAPES = ((0.5, 0.4), (1.0, 0.75), (2.0, 1.5))
REVS = (1.0, 2.0, 4.0)


def asof(ts, v, u):
    i = np.searchsorted(ts, u, "right") - 1
    return np.where(i >= 0, v[np.clip(i, 0, None)], np.nan)


def races(p: np.ndarray) -> np.ndarray:
    """+1 / -1 / nan: which of +7 / -7 the 1-second mid path reaches first within HORIZON seconds of each second."""
    n = len(p)
    out = np.full(n, np.nan)
    open_ = np.isfinite(p).copy()
    for h in range(1, HORIZON + 1):
        if not open_.any():
            break
        q = np.full(n, np.nan)
        q[:n - h] = p[h:]
        d = q - p
        up, dn = open_ & (d >= RACE), open_ & (d <= -RACE)
        both = up & dn
        out[up & ~both] = 1.0
        out[dn & ~both] = -1.0
        out[both] = np.nan
        open_ &= ~(up | dn)
    return out


def day_frame(ts, mid, spr):
    end = int(ts[-1]) - 1
    g = np.arange(6, end, dtype=float)
    p = asof(ts, mid, g)
    a = asof(ts, mid, g - 3) - asof(ts, mid, g - 5)
    b = asof(ts, mid, g - 0.5) - asof(ts, mid, g - 3)
    m = asof(ts, mid, g - 0.5) - asof(ts, mid, g - 5)
    return dict(g=g, p=p, a=a, b=b, m=m, spr=asof(ts, spr, g), out=races(p))


def signal(F, kind, x, y=None):
    if kind == "S":
        fire = (np.abs(F["a"]) >= x) & (np.sign(F["b"]) == -np.sign(F["a"])) & (np.abs(F["b"]) >= y)
        side = np.sign(F["a"])
    else:
        fire = np.abs(F["m"]) >= x
        side = -np.sign(F["m"])
    fire &= np.isfinite(F["out"]) & (side != 0)
    idx, last = [], -10**9
    for i in np.flatnonzero(fire):
        if F["g"][i] - last >= GAP:
            idx.append(i)
            last = F["g"][i]
    idx = np.array(idx, int)
    return idx, side[idx]


def summarize(rows):
    if not rows:
        return dict(n=0, win=np.nan, net=np.nan, t=0.0, be=np.nan)
    d = pd.DataFrame(rows, columns=["day", "win", "net", "spr"])
    g = d.groupby("day").net.agg(["sum", "count"])
    per = g["sum"] / g["count"]
    w = g["count"] / g["count"].mean()
    t = float(per.mean() / (per.std(ddof=1) / sqrt(len(per)))) if len(per) > 2 else 0.0
    return dict(n=len(d), win=float(d.win.mean()), net=float(d.net.mean()), t=t, be=float(((RACE + d.spr) / (2 * RACE)).mean()),
                twin=float(((d.groupby("day").win.mean() - 0.5).mean()) / ((d.groupby("day").win.mean()).std(ddof=1) / sqrt(d.day.nunique()))))


def main():
    import backtest.his_tape as TP
    old = pickle.loads((DATA / "ustec_tick_days.pkl").read_bytes())
    fresh = pickle.loads((DATA / "fresh" / "ustec_tick_days_fresh.pkl").read_bytes())
    days = sorted(old)
    cut = days[int(len(days) * 0.6)]
    periods = {"TUNE": [d for d in days if d < cut], "HOLDOUT": [d for d in days if d >= cut], "FRESH": sorted(fresh)}
    cells = [("S", a, b) for a, b in SHAPES] + [("R", x, None) for x in REVS]
    rows = {(c, per): [] for c in cells for per in periods}
    fire_any = {c: [0, 0] for c in cells}                 # seconds where the cell fires (either side), seconds counted (TUNE+HOLDOUT)
    x = TP.entries()
    his = {c: [0, 0, 0] for c in cells}                   # fires with his side, fires against him, clicks counted
    for per, dl in periods.items():
        src = fresh if per == "FRESH" else old
        for d in dl:
            if src.get(d) is None:
                continue
            ts, mid, spr = src[d][:3]
            if len(ts) < 1000:
                continue
            F = day_frame(np.asarray(ts, float), np.asarray(mid, float), np.asarray(spr, float))
            for c in cells:
                kind, u, v = c
                idx, side = signal(F, kind, u, v)
                for i, s in zip(idx, side):
                    o = F["out"][i]
                    rows[(c, per)].append((d, float(s == o), RACE * s * o - F["spr"][i], F["spr"][i]))
                if per != "FRESH":
                    if kind == "S":
                        f = (np.abs(F["a"]) >= u) & (np.sign(F["b"]) == -np.sign(F["a"])) & (np.abs(F["b"]) >= v)
                    else:
                        f = np.abs(F["m"]) >= u
                    fire_any[c][0] += int(np.nansum(f))
                    fire_any[c][1] += int(np.isfinite(F["a"]).sum())
            if per != "FRESH":
                for r in x[x.d == d].itertuples():
                    i = int(round(r.t)) - 6
                    if not (0 <= i < len(F["g"])):
                        continue
                    for c in cells:
                        kind, u, v = c
                        if kind == "S":
                            ok = abs(F["a"][i]) >= u and np.sign(F["b"][i]) == -np.sign(F["a"][i]) and abs(F["b"][i]) >= v
                            sd = np.sign(F["a"][i])
                        else:
                            ok = abs(F["m"][i]) >= u
                            sd = -np.sign(F["m"][i])
                        his[c][2] += 1
                        if ok:
                            his[c][0 if sd == r.s else 1] += 1
    L = [f"backtest/his_microdip.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; Exness USTECm ticks; TUNE {len(periods['TUNE'])} days, "
         f"HOLDOUT {len(periods['HOLDOUT'])} (from {cut:%Y-%m-%d}), FRESH {len(periods['FRESH'])}; +-{RACE:g} race, net of the spread at entry", ""]
    L.append(f"   {'cell':<14}" + "".join(f"{p + ' n':>10}{'win':>7}{'BE':>6}{'net':>7}{'t':>6}" for p in periods))
    res = {}
    for c in cells:
        lab = f"S({c[1]:g},{c[2]:g})" if c[0] == "S" else f"R({c[1]:g})"
        line = f"   {lab:<14}"
        for per in periods:
            s = summarize(rows[(c, per)])
            res[(c, per)] = s
            line += f"{s['n']:>10}{s['win'] * 100:>6.1f}%{s['be'] * 100:>5.0f}%{s['net']:>+7.2f}{s['t']:>+6.1f}"
        L.append(line)
    L += ["", "   AT HIS CLICKS (statement clicks on the Exness days): fires with his side / against him / clicks, vs the share of all seconds it fires"]
    d1 = None
    for c in cells:
        lab = f"S({c[1]:g},{c[2]:g})" if c[0] == "S" else f"R({c[1]:g})"
        w, a_, n = his[c]
        base = fire_any[c][0] / max(fire_any[c][1], 1)
        ratio = (w / n) / (base / 2) if n and base else np.nan        # his side is one of two sides: compare with half the firing share
        if c == ("S", 0.5, 0.4):
            d1 = ratio
        L.append(f"   {lab:<14} with him {w:>3}, against {a_:>3}, of {n:>3} clicks ({w / max(n, 1) * 100:4.1f}% with him) | fires at "
                 f"{base * 100:4.1f}% of seconds -> enrichment with his side x{ratio:.2f}")
    ok_d2 = all(not (res[(c, 'TUNE')]['win'] >= 0.56 and res[(c, 'HOLDOUT')]['win'] >= 0.56) for c in cells) and \
        all(res[(c, p)]['net'] < 0 for c in cells for p in periods if res[(c, p)]['n'])
    ok_d3 = all(0.47 <= res[(c, p)]['win'] <= 0.53 for c in cells if c[0] == "R" for p in periods if res[(c, p)]['n'])
    tradable = [c for c in cells if all(res[(c, p)]['n'] and res[(c, p)]['win'] >= res[(c, p)]['be'] for p in periods)]
    lean = [c for c in cells if all(res[(c, p)]['n'] and res[(c, p)]['win'] >= 0.525 and res[(c, p)]['twin'] >= 3 for p in periods)]
    L += ["", "PREDICTIONS",
          f"  D1 S(0.5,0.4) with his side enriched >= 1.5x (x{d1:.2f}) -> {'RIGHT' if d1 is not None and d1 >= 1.5 else 'WRONG'}",
          f"  D2 no cell >= 56% on TUNE and HOLDOUT, every net < 0 -> {'RIGHT' if ok_d2 else 'WRONG'}",
          f"  D3 R cells win 47-53% everywhere -> {'RIGHT' if ok_d3 else 'WRONG'}",
          "", "VERDICT: " + ("TRADABLE in " + str(tradable) if tradable else ("real lean (untradable) in " + str(lean) if lean else
                                                                              "NO EDGE - the micro-dip is not a rule"))]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
