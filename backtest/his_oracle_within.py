"""Same endpoint, same sitting: his +-7 race vs moments of his own sitting whose move at 60/90/120 s matched his to +-2 points (s217; companion of his_oracle_match.py)."""
import os, sys, numpy as np, pandas as pd
os.environ["HIS_TICKS_EXT"]="1"; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from backtest.his_decompose import trades, ticks, mid_path, at, race
from scipy import stats
X, C = trades(), ticks(); rng = np.random.default_rng(7)
rows = []
for r in X.itertuples():
    v = C.get(r.d)
    if v is None: continue
    ts, mid = v[0], v[1]
    q = mid_path(ts, mid, r.t, r.s, 1800)
    if q is None or ts[-1] < r.t + 1800: continue
    hm = {h: at(*q, h) for h in (60, 90, 120)}; hr = {k: race(*q, k) for k in (5, 7, 10)}
    ctl = []
    for o in rng.uniform(-1200, 1200, 900):
        if abs(o) < 60: continue
        c = mid_path(ts, mid, r.t + o, 1, 1800)
        if c is None or ts[-1] < r.t + o + 1800: continue
        for s in (1, -1):
            p = (c[0], s * c[1])
            ctl.append([at(*p, 60), at(*p, 90), at(*p, 120), race(*p, 5), race(*p, 7), race(*p, 10)])
        if len(ctl) >= 600: break
    ctl = np.array(ctl, float)
    rows.append(dict(d=r.d, **{f"m{h}": hm[h] for h in hm}, **{f"r{k}": hr[k] for k in hr}, ctl=ctl))
print("clicks", len(rows))
for hi, h in enumerate((60, 90, 120)):
    for ki, k in enumerate((5, 7, 10)):
        act, exp, n, ex_lo = [], [], 0, []
        for z in rows:
            if np.isnan(z[f"r{k}"]): continue
            c = z["ctl"]; sel = (np.abs(c[:, hi] - z[f"m{h}"]) <= 2) & ~np.isnan(c[:, 3 + ki])
            if sel.sum() < 8: continue
            act.append(z[f"r{k}"]); exp.append(c[sel, 3 + ki].mean())
        act, exp = np.array(act), np.array(exp)
        # Poisson-binomial z
        zsc = (act.sum() - exp.sum()) / np.sqrt(np.sum(exp * (1 - exp)))
        print(f"match m{h} +-2 pts within sitting, race +-{k}: his {act.mean()*100:5.1f}%  same-endpoint same-sitting {exp.mean()*100:5.1f}%  n {len(act)}  z {zsc:+.2f}")
# day-clustered: per day mean diff
h, k = 90, 7
d = []
for z in rows:
    c = z["ctl"]; sel = (np.abs(c[:, 1] - z["m90"]) <= 2) & ~np.isnan(c[:, 4])
    if sel.sum() >= 8 and not np.isnan(z["r7"]): d.append((z["d"], z["r7"] - c[sel, 4].mean()))
dd = pd.DataFrame(d, columns=["d", "x"]).groupby("d").x.mean()
print(f"m90 / r7 day-clustered: mean diff {dd.mean()*100:+.1f} pts, t {dd.mean()/(dd.std(ddof=1)/np.sqrt(len(dd))):+.2f}, days {len(dd)}, days positive {np.mean(dd>0)*100:.0f}%")
# only clicks whose 90-s endpoint was >= +7: -7-first rate
a, e = [], []
for z in rows:
    if z["m90"] >= 7 and not np.isnan(z["r7"]):
        c = z["ctl"]; sel = (np.abs(c[:, 1] - z["m90"]) <= 2) & ~np.isnan(c[:, 4])
        if sel.sum() >= 8: a.append(1 - z["r7"]); e.append(1 - c[sel, 4].mean())
print(f"ended >= +7 at 90 s: his -7-first {np.mean(a)*100:.1f}% ({int(np.sum(a))} of {len(a)}), same-sitting same-endpoint {np.mean(e)*100:.1f}%  P(<= his) {stats.poisson.cdf(np.sum(a), np.sum(e)):.3f}")
