"""SMT divergence between gold and silver at his metal clicks (s226, 2026-12-19).

SMT (ICT): the traded metal takes out its recent low (high) within the last W seconds while the other metal does NOT take out
its matching low (high) -> 'smart money' disagrees -> expect UP (DOWN). Lows / highs = the extreme of the L seconds before the
W-second check window. Grids: strategy_analysis/data/push_atlas_metals (Exness XAUUSDm / XAGUSDm mid, 1 s, 04:00-16:20 NY).
His clicks: all gold / silver entries in the statements (his_gold_split.py's list), split 2 Feb frenzy vs the calm 11.
Rule: every 20 s on every 2026 day, when SMT fires, take its side; +-X race (X = median 90-s move of the past 30 min), entry
+2 s, 600 s; by month halves; plus the break-even after Exness's spread.

PREDICTIONS (before the run): SMT fires at a minority of his clicks (20-40%); where it fires it agrees with his side ~50-65%;
as a rule 49-53% on gold, and silver's quote-grid bounce may show a lean that the spread kills.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.his_clock_check import to_utc  # noqa: E402
from backtest.his_kmeans import race  # noqa: E402

METAL = ROOT / "strategy_analysis" / "data" / "push_atlas_metals"
LOG = ROOT / "logs" / "his_smt_metals.txt"
R = ROOT / "strategy_analysis"
SYM = {"GOLD": ("XAUUSDm", "XAGUSDm"), "SILVER": ("XAGUSDm", "XAUUSDm")}
CELLS = [(L, W) for L in (300, 900, 1800, 3600) for W in (30, 120)]


def clicks():
    x = pd.read_csv(R / "statement_trades.csv", parse_dates=["open_time"])
    x = x[x.symbol.str.startswith(("GOLD", "SILVER"))]
    rows = pd.DataFrame({"sym": x.symbol.str.split().str[0], "side": x.side, "entry": to_utc(x.open_time, 4.0, 5.0)})
    for f in ("his_statement_2026-10_trades.csv", "his_statement_2026-12_account2_trades.csv"):
        n = pd.read_csv(R / f)
        n = n[n.symbol.str.startswith(("GOLD", "SILVER"))]
        t = pd.to_datetime(n.open_time, format="%d-%m-%Y %H:%M:%S")
        rows = pd.concat([rows, pd.DataFrame({"sym": n.symbol.str.split().str[0], "side": n.side,
                                              "entry": t - pd.Timedelta(hours=5)})])
    rows = rows[rows.entry >= "2026-01-01"].drop_duplicates().reset_index(drop=True)
    ny = rows.entry.dt.tz_localize("UTC").dt.tz_convert("America/New_York")
    rows["day"] = ny.dt.date.astype(str)
    rows["k"] = ((ny - ny.dt.normalize()).dt.total_seconds() - 4 * 3600).astype(int)
    rows["s"] = np.where(rows.side == "BUY", 1, -1)
    return rows


def smt(a, b, ks, L, W):
    """+1 bullish, -1 bearish, 0 none, at each k (causal: uses a, b up to k). Prior window [k-L-W, k-W), recent [k-W, k]."""
    def mm(x):
        s = pd.Series(x)
        rmin, rmax = s.rolling(W + 1).min().to_numpy(), s.rolling(W + 1).max().to_numpy()
        pmin = s.rolling(L).min().shift(W + 1).to_numpy()
        pmax = s.rolling(L).max().shift(W + 1).to_numpy()
        return rmin[ks], rmax[ks], pmin[ks], pmax[ks]
    ra_lo, ra_hi, pa_lo, pa_hi = mm(a)
    rb_lo, rb_hi, pb_lo, pb_hi = mm(b)
    lo = (ra_lo < pa_lo) & (rb_lo >= pb_lo)
    hi = (ra_hi > pa_hi) & (rb_hi <= pb_hi)
    out = np.where(lo & ~hi, 1.0, np.where(hi & ~lo, -1.0, 0.0))
    bad = np.isnan(ra_lo) | np.isnan(pa_lo) | np.isnan(rb_lo) | np.isnan(pb_lo)
    out[bad] = 0.0
    return out


def racex(m, ks, s, X, H=600, LAG=2):
    from numpy.lib.stride_tricks import sliding_window_view as sw
    ok = (ks + LAG + 1 + H <= len(m)) & (X > 0)
    out = np.full(len(ks), np.nan)
    kk = ks[ok]
    rel = (sw(m, H)[kk + LAG + 1] - m[kk + LAG][:, None]) * s[ok][:, None] / X[ok][:, None]
    up, dn = rel >= 1, rel <= -1
    fu = np.where(up.any(1), up.argmax(1), H)
    fd = np.where(dn.any(1), dn.argmax(1), H)
    out[ok] = np.where(fu < fd, 1.0, np.where(fd < fu, 0.0, np.nan))
    return out


def xscale(m, ks):
    d90 = np.r_[np.full(90, np.nan), np.abs(m[90:] - m[:-90])]
    return np.array([np.nanmedian(d90[max(k - 1800, 0):k + 1:15]) for k in ks])


def main():
    C = clicks()
    lines = [f"backtest/his_smt_metals.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; {len(C)} metal clicks", "",
             "AT HIS CLICKS: SMT fires / agrees with his side (calm = not 2026-02-02; frenzy = 2026-02-02)"]
    for L, W in CELLS:
        res = {"calm": [], "frenzy": []}
        for r in C.itertuples():
            f = METAL / f"{r.day}.npz"
            if not f.exists() or not (L + W <= r.k < 44400 - 700):
                continue
            z = np.load(f)
            a, b = z[f"{SYM[r.sym][0]}_mid"], z[f"{SYM[r.sym][1]}_mid"]
            sig = smt(a, b, np.array([r.k]), L, W)[0]
            res["frenzy" if r.day == "2026-02-02" else "calm"].append((sig, r.s))
        txt = []
        for g, v in res.items():
            v = np.array(v) if v else np.zeros((0, 2))
            fire = v[v[:, 0] != 0] if len(v) else v
            agree = (fire[:, 0] == fire[:, 1]).sum() if len(fire) else 0
            txt.append(f"{g} fires {len(fire)}/{len(v)}, agrees {agree}/{len(fire)}")
        lines.append(f"  L {L // 60:2d} min, W {W:3d} s | " + " | ".join(txt))
    lines += ["", "AS A RULE (every 20 s, 2026, take the SMT side; +-X race, X = median 90-s move): win % by month half, n"]
    for sym in ("GOLD", "SILVER"):
        ta, tb = SYM[sym]
        for L, W in CELLS:
            res = {0: [], 1: []}
            for f in sorted(METAL.glob("*.npz")):
                z = np.load(f)
                a, b = z[f"{ta}_mid"], z[f"{tb}_mid"]
                if np.isnan(a).mean() > 0.2 or np.isnan(b).mean() > 0.2:
                    continue
                ks = np.arange(L + W + 1800, 44400 - 700, 20)
                sig = smt(a, b, ks, L, W)
                on = sig != 0
                if not on.any():
                    continue
                kk, ss = ks[on], sig[on]
                af = pd.Series(a).ffill().bfill().to_numpy()
                X = xscale(af, kk)
                won = racex(af, kk, ss, X)
                res[pd.Timestamp(f.stem).month % 2] += list(won[np.isfinite(won)])
            a0, a1 = (np.mean(res[h]) * 100 if res[h] else np.nan for h in (0, 1))
            lines.append(f"  {sym:6s} L {L // 60:2d} min W {W:3d} s | {a0:5.1f}% ({len(res[0]):,}) / {a1:5.1f}% ({len(res[1]):,})")
            print(lines[-1], flush=True)
    lines += ["", "Break-even after the spread (s224): gold race needs about (X + spread) / 2X; silver's spread exceeds X -> >100%."]
    LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
