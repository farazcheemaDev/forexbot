"""THE FROZEN SIDE LIST: five rules that might call HIS SIDE, scored only on his NEW trades (registered 2026-12-12)

WHY  The user (2026-12-12): "we just need to know his side". With 46 clicks a search always finds 'perfect' side rules by luck (s162:
  14 of 14, the shuffled-sides median). Searching for his side needs ~250 clicks; testing FIVE rules fixed in advance needs ~30-40 new
  ones. So five candidates are frozen here, before his next trades exist, and judged on those trades only.
WHICH TRADES COUNT  NASDAQ trades opened at or after FORWARD_FROM (as backtest/his_shortlist.py: the day after the last trade read),
  inside 10:00-19:18 New York (the window the features are defined on; pre-market clicks are listed as 'not scorable').
FEATURES  exactly the studies' (backtest/his_rule_search.moment on the day's Exness USTECm ticks from MT5 and the Exness 1-minute
  chart); filter edges PINNED below as numbers (from the s152 Exness train moments).
THE RULES (side +1 buy / -1 sell; a rule FIRES only when its condition holds)
  S1 with the 15-min move, away from yesterday's low  B1 != 0 and d_y_low > 239.81 -> B1          s162 top: 16 of 20 (later 1 of 4)
  S2 re-join a 30-59 s old 3-min high / low           30 <= ext_age <= 59 and FX != 0 -> -FX      s148
  S3 with a just-completed sweep (its second push)     SW != 0 -> -SW                             s149: 5 of 6
  S4 against the last 60 s when the last 10 s are quiet  T60 != 0 and V10 <= -0.102881 -> -T60     s158b: 16 of 24
  S5 with the 15-min move                              B1 != 0 -> B1                              s162/s163: 28 of 46
PASS  per rule, on the new clicks where it fires: agreement with his side above 0.50 at one-sided binomial p < 0.05, Holm across the
  five. His sides are balanced (24 sells / 22 buys in sample), so 0.50 is chance.
STOP  when S5 (fires on nearly every click) has 40 new scored clicks, or on 2027-12-31, whichever first. Each rule is then CONFIRMED
  or DEAD; before that its running count is printed as 'recording'. A change to any rule makes the registry hash differ and the
  script refuses to score.
    python -m backtest.his_side_shortlist <statement.csv> [--clock=5]   (MT5 open; refreshes the 1-minute chart first)
    python -m backtest.his_side_shortlist --reference                   (the 46 known clicks: IN SAMPLE, not a test)
    python -m backtest.his_side_shortlist --parity                      (recomputes 4 known clicks live from MT5 vs the cache)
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
LOG = ROOT / "logs" / "his_side_shortlist.txt"

REGISTRY = {
    "registered": "2026-12-12 UTC",
    "forward_from_utc": "2026-11-17 00:00",
    "symbol": "NASDAQ", "window_s": [1800, 35300],
    "S1": {"call": "B1", "flip": 1, "d_y_low_gt": 239.81},
    "S2": {"call": "FX", "flip": -1, "ext_age": [30, 59]},
    "S3": {"call": "SW", "flip": -1},
    "S4": {"call": "T60", "flip": -1, "V10_le": -0.102881},
    "S5": {"call": "B1", "flip": 1},
    "base": 0.5, "p": 0.05, "family": "holm",
    "stop_S5_clicks": 40, "stop_date": "2027-12-31",
}
REGISTRY_SHA256 = "5ff5e564de3ef6bca4c2bcda13feb8ad7f06ac81d512ba3ddf247911f18a46fe"
NAMES = {"S1": "with 15-min move, away from y-low", "S2": "re-join 30-59 s old extreme", "S3": "with a completed sweep",
         "S4": "against last 60 s, quiet 10 s", "S5": "with the 15-min move"}


def digest() -> str:
    return hashlib.sha256(json.dumps(REGISTRY, sort_keys=True).encode()).hexdigest()


def rule_sides(row) -> dict:
    """side each rule gives at a moment (0 = does not fire)"""
    R = REGISTRY
    g = lambda k: row.get(k, 0) if row.get(k, 0) == row.get(k, 0) else 0
    out = {}
    out["S1"] = int(g("B1")) if g("B1") and row.get("d_y_low", np.nan) > R["S1"]["d_y_low_gt"] else 0
    a = row.get("ext_age", np.nan)
    out["S2"] = -int(g("FX")) if g("FX") and a == a and R["S2"]["ext_age"][0] <= a <= R["S2"]["ext_age"][1] else 0
    out["S3"] = -int(g("SW")) if g("SW") else 0
    out["S4"] = -int(g("T60")) if g("T60") and row.get("V10", np.nan) <= R["S4"]["V10_le"] else 0
    out["S5"] = int(g("B1")) if g("B1") else 0
    return out


def features(day, t):
    """the studies' moment() at second t (from 09:30 New York) of that New York day, live from MT5"""
    import MetaTrader5 as mt5
    import backtest.his_rule_search as R
    from backtest.his_burst_phase import grid, day_state
    from backtest.his_chart_link import Charts
    from backtest.his_microstructure import day_ticks
    assert mt5.initialize(), mt5.last_error()
    try:
        v = day_ticks(mt5, pd.Timestamp(day))
    finally:
        mt5.shutdown()
    if v is None:
        return None
    ts, mid = v[0], v[1]
    g = grid(ts, mid)
    st = day_state(g)
    sec = np.floor(ts).astype(np.int64)
    cnt = np.bincount(sec[(sec >= 0) & (sec < len(g))], minlength=len(g)).astype(float)
    return R.moment(Charts(), g, cnt, st, R.ny0(pd.Timestamp(day)), int(t))


def judge(rows):
    out = []
    for k in ("S1", "S2", "S3", "S4", "S5"):
        f = [(s, h) for s, h in ((r["rules"][k], r["side"]) for r in rows) if s != 0]
        n = len(f)
        a = sum(1 for s, h in f if s == h)
        p = stats.binomtest(a, n, REGISTRY["base"], "greater").pvalue if n else 1.0
        out.append((k, n, a, p))
    ps = np.array([o[3] for o in out])
    holm = np.empty(5)
    run = 0.0
    for r, i in enumerate(np.argsort(ps)):
        run = max(run, min(1.0, (5 - r) * ps[i]))
        holm[i] = run
    return [(o[0], o[1], o[2], o[3], h) for o, h in zip(out, holm)]


def report(rows, head, stop_ok, lines):
    lines.append(head)
    lines.append(f"clicks scored: {len(rows)}")
    for k, n, a, p, h in judge(rows):
        st = ("CONFIRMED" if h < 0.05 else "DEAD") if stop_ok else "recording"
        lines.append(f"  {k} {NAMES[k]:<36} fires {n:3d}  agrees {a:3d} = {a / max(n, 1) * 100:4.0f}%  p {p:.3f}  Holm {h:.3f}  {st}")


def main(argv):
    if digest() != REGISTRY_SHA256:
        sys.exit(f"REGISTRY CHANGED: {digest()} vs pinned {REGISTRY_SHA256} - refusing to score")
    clock = 5.0
    for a in argv:
        if a.startswith("--clock="):
            clock = float(a.split("=")[1])
    args = [a for a in argv if not a.startswith("--")]
    lines = [f"backtest/his_side_shortlist.py  registry {digest()[:12]}"]
    if "--reference" in argv or "--parity" in argv:
        from backtest.his_tactics_him import CACHE as ROWS
        F = pd.read_pickle(ROWS)
        H = F[F.kind == "his"].sort_values("click", kind="stable")
        if "--parity" in argv:
            keys = ["B1", "FX", "SW", "T60", "d_y_low", "ext_age", "V10"]
            for r in H.iloc[[0, 12, 30, 45]].itertuples():
                live = features(r.day, r.t)
                same = live is not None and all(np.isclose(live[k], getattr(r, k), equal_nan=True) for k in keys)
                lines.append(f"  parity {r.day} t {r.t}: {'SAME' if same else 'DIFFERENT'}  cache "
                             f"{[round(float(getattr(r, k)), 3) for k in keys]}  live {[round(float(live[k]), 3) for k in keys] if live else None}")
            print("\n".join(lines))
            return
        rows = [dict(rules=rule_sides(r._asdict()), side=int(r.side)) for r in H.itertuples()]
        report(rows, "REFERENCE - IN SAMPLE (the 46 clicks the rules came from; NOT a test)", False, lines)
        print("\n".join(lines))
        (ROOT / "logs" / "his_side_shortlist_reference.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return
    S = pd.read_csv(args[0])
    S = S[S.symbol.str.upper().str.startswith(REGISTRY["symbol"])]
    import backtest.mt5_1m as M
    first = None
    todo = []
    for r in S.itertuples():
        o = pd.to_datetime(r.open_time, dayfirst=True) - pd.Timedelta(hours=clock)
        if o < pd.Timestamp(REGISTRY["forward_from_utc"]):
            continue
        ny = o.tz_localize("UTC").tz_convert("America/New_York").tz_localize(None)
        t = int((ny - ny.normalize() - pd.Timedelta(hours=9, minutes=30)).total_seconds())
        todo.append((ny.normalize(), t, 1 if r.side.upper() == "BUY" else -1, ny))
        first = ny.normalize() if first is None or ny.normalize() < first else first
    if todo:
        M.fetch(["USTECm"], str((first - pd.Timedelta(days=40)).date()))
    rows, skipped = [], []
    w0, w1 = REGISTRY["window_s"]
    for day, t, s, ny in todo:
        if not (w0 <= t <= w1):
            skipped.append(f"{ny:%Y-%m-%d %H:%M:%S} NY (outside 10:00-19:18)")
            continue
        f = features(day, t)
        if f is None:
            skipped.append(f"{ny:%Y-%m-%d %H:%M:%S} NY (no ticks / chart)")
            continue
        rows.append(dict(rules=rule_sides(f), side=s))
    n5 = sum(1 for r in rows if r["rules"]["S5"] != 0)
    stop = n5 >= REGISTRY["stop_S5_clicks"] or pd.Timestamp.now() >= pd.Timestamp(REGISTRY["stop_date"])
    report(rows, f"FORWARD - NASDAQ clicks from {REGISTRY['forward_from_utc']} UTC", stop, lines)
    lines.append(f"  not scorable: {len(skipped)}" + ("".join(f"\n    {x}" for x in skipped)))
    lines.append(f"  stop when S5 has {REGISTRY['stop_S5_clicks']} new clicks or {REGISTRY['stop_date']}: S5 has {n5}")
    print("\n".join(lines))
    LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
