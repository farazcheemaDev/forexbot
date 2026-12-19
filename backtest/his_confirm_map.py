"""s167 - THE CONFIRMATION MAP: every confirmation we can read, on every one of his clicks (2026-12-12)

THE USER (2026-12-12): "first we need to map out which [confirmations] we think we already had on the trades he did; there we can see
the correlations of confirmations". Descriptive (in sample) - a map, not a test.
CLICKS  his 46 corrected NASDAQ clicks with tick features (his_tactics_him rows) + the 2 new clicks of 2026-12-09 (features live from MT5,
  the same moment() function). CONTROLS: the same sittings' moments (+-2..20 min, same second of the minute).
CONFIRMATIONS (each gives a side: +1 buy / -1 sell / 0 none)
  the 34 readings of s152: 4h A1-A7, daily D1-D5, 1-min B1-B8, combined C1-C6, ticks T10 T30 T60 T300 FX SW BU F1;
  LEVELS: LV1m / LV4h / LVyd = buy if nearer the support than the resistance (the bounce / room side), sell otherwise;
  RULES: S1-S4 of the frozen side list (S5 = B1).
MAP  +1 = the confirmation gave HIS side, -1 = the opposite side, 0 = none. Per confirmation: how often present, how often his side.
  Per click: confirmations with him / against him. CONFLUENCE at a moment = |sum of the confirmations' sides| (how one-sided the
  chart is, regardless of direction): his clicks vs the controls; and whether the majority side is his.
  Correlation of confirmations (phi of their sides) over the control moments (structure) and at his clicks.
OUT  logs/his_confirm_map.txt, logs/his_confirm_map.csv (click x confirmation), logs/his_confirm_map.png (the map).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import backtest.his_rule_search as R
from backtest.his_side_shortlist import rule_sides, features
from backtest.his_tactics_him import CACHE as ROWS
from backtest.his_chart_link import NAMES as CNAMES

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_confirm_map.txt"
CSV = ROOT / "logs" / "his_confirm_map.csv"
PNG = ROOT / "logs" / "his_confirm_map.png"
NEW = [("2026-12-09", 14402, 1), ("2026-12-09", 14524, 1)]          # 13:30:02 and 13:32:04 New York (UTC+5 by basis fit, s164)
TNAMES = {"T10": "last 10 s move", "T30": "last 30 s move", "T60": "last 60 s move", "T300": "last 5 min move",
          "FX": "fade 3-min extreme", "SW": "sweep reclaim", "BU": "burst side", "F1": "forming 1-min candle",
          "LV1m": "nearer 1-min level (bounce)", "LV4h": "nearer 4h level (bounce)", "LVyd": "nearer yday level (bounce)",
          "S1": "15-min move, away from y-low", "S2": "re-join 30-59 s extreme", "S3": "with a completed sweep",
          "S4": "against 60 s, quiet 10 s"}


def conf_sides(D: pd.DataFrame) -> pd.DataFrame:
    X = pd.DataFrame(index=D.index)
    for c in R.CALLS:
        X[c] = D[c].fillna(0).astype(int).to_numpy()
    for k, sup, res in (("LV1m", "d_1m_sup", "d_1m_res"), ("LV4h", "d_4h_sup", "d_4h_res"), ("LVyd", "d_y_low", "d_y_high")):
        a, b = D[sup].to_numpy(float), D[res].to_numpy(float)
        X[k] = np.where(np.isfinite(a) & np.isfinite(b), np.where(a < b, 1, -1), 0)
    rs = pd.DataFrame([rule_sides(r) for r in D[["B1", "FX", "SW", "T60", "d_y_low", "ext_age", "V10"]].to_dict("records")],
                      index=D.index)
    for k in ("S1", "S2", "S3", "S4"):
        X[k] = rs[k].to_numpy()
    return X


def label(c):
    return f"{c} {CNAMES.get(c, TNAMES.get(c, ''))}"


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    F = pd.read_pickle(ROWS)
    H = F[F.kind == "his"].sort_values("click", kind="stable").reset_index(drop=True)
    C = F[F.kind == "ctl"].reset_index(drop=True)
    new = []
    for d, t, s in NEW:
        f = features(d, t)
        if f is not None:
            f.update(day=d, t=t, side=s, kind="his", click=999)
            new.append(f)
    if new:
        H = pd.concat([H, pd.DataFrame(new)], ignore_index=True)
    XH, XC = conf_sides(H), conf_sides(C)
    side = H.side.to_numpy()
    M = XH.to_numpy() * side[:, None]                        # +1 with him, -1 against, 0 none
    cols = list(XH.columns)
    pr(f"backtest/his_confirm_map.py - {len(H)} of his clicks ({len(new)} new), {len(cols)} confirmations, {len(C)} same-sitting controls")
    pr("\nPER CONFIRMATION (in sample): present at his clicks, and how often it gave HIS side")
    rows = []
    for j, c in enumerate(cols):
        pres = int((M[:, j] != 0).sum())
        agr = int((M[:, j] > 0).sum())
        p = stats.binomtest(agr, pres, 0.5).pvalue if pres else 1.0
        rows.append((c, pres, agr, agr / pres if pres else np.nan, p, (XC[c] != 0).mean()))
    T = pd.DataFrame(rows, columns=["conf", "present", "with_him", "share", "p_raw", "present_ctl"]).sort_values("share", ascending=False)
    for r in T.itertuples():
        pr(f"  {label(r.conf):<44} present {r.present:2d}/{len(H)}  his side {r.with_him:2d} = {r.share * 100 if r.present else 0:4.0f}%  "
           f"(p {r.p_raw:.3f})   present at controls {r.present_ctl * 100:3.0f}%")
    pr(f"  (with {len(cols)} looks, about {len(cols) * 0.05:.1f} would show p < 0.05 by chance)")
    pr("\nPER CLICK: confirmations with him / against him")
    w, a = (M > 0).sum(1), (M < 0).sum(1)
    for i in range(len(H)):
        pr(f"  {H.day[i]} t {int(H.t[i]):5d} {'BUY ' if side[i] > 0 else 'SELL'}  with {w[i]:2d}  against {a[i]:2d}  net {w[i] - a[i]:+3d}")
    pr(f"  mean with {w.mean():.1f}, against {a.mean():.1f}; clicks where more confirmations were with him than against: "
       f"{int((w > a).sum())} of {len(H)} (ties {int((w == a).sum())})")
    pr("\nCONFLUENCE (how one-sided the confirmations are, any direction)")
    netH = XH.to_numpy().sum(1)
    netC = XC.to_numpy().sum(1)
    u = stats.mannwhitneyu(np.abs(netH), np.abs(netC))
    pr(f"  |net| at his clicks mean {np.abs(netH).mean():.1f} vs controls {np.abs(netC).mean():.1f}; rank {u.statistic / (len(netH) * len(netC)):.2f} "
       f"(p {u.pvalue:.2f})")
    maj = np.sign(netH)
    k = int((maj == side).sum())
    nz = int((maj != 0).sum())
    pr(f"  the majority side of all confirmations = his side at {k} of {nz} clicks (p {stats.binomtest(k, nz, 0.5).pvalue:.2f})")
    pr("\nCORRELATIONS between confirmations (sides, over the control moments; |phi| >= 0.6 pairs)")
    S = XC.astype(float)
    corr = S.corr()
    pairs = []
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            v = corr.iloc[i, j]
            if np.isfinite(v) and abs(v) >= 0.6:
                pairs.append((abs(v), v, cols[i], cols[j]))
    for _, v, x, y in sorted(pairs, reverse=True)[:25]:
        pr(f"  {v:+.2f}  {label(x)}  ~  {label(y)}")
    n_eff = np.linalg.matrix_rank(np.nan_to_num(corr.to_numpy()))
    ev = np.linalg.eigvalsh(np.nan_to_num(corr.to_numpy()))
    ev = ev[ev > 0]
    pr(f"  {len(cols)} confirmations behave like about {ev.sum() ** 2 / (ev ** 2).sum():.0f} independent ones (participation ratio)")
    out_csv = pd.concat([H[["day", "t", "side"]].reset_index(drop=True), pd.DataFrame(M, columns=cols)], axis=1)
    out_csv.to_csv(CSV, index=False)
    # map image
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    order = list(T.conf)
    Mo = pd.DataFrame(M, columns=cols)[order].to_numpy()
    fig, ax = plt.subplots(figsize=(max(12, len(order) * 0.32), max(8, len(H) * 0.2)))
    from matplotlib.colors import ListedColormap
    ax.imshow(Mo, cmap=ListedColormap(["#d9534f", "#f2f2f2", "#5cb85c"]), vmin=-1, vmax=1, aspect="auto", interpolation="nearest")
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels([f"{c} {T.set_index('conf').loc[c, 'share'] * 100:.0f}%" for c in order], rotation=90, fontsize=7)
    ax.set_yticks(range(len(H)))
    ax.set_yticklabels([f"{H.day[i]} {'B' if side[i] > 0 else 'S'}{' NEW' if H.click[i] == 999 else ''}" for i in range(len(H))], fontsize=6)
    ax.set_title("His clicks x confirmations: green = gave his side, red = the opposite side, grey = none "
                 "(columns sorted by how often they gave his side; in sample)", fontsize=9)
    fig.tight_layout()
    fig.savefig(PNG, dpi=130)
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
