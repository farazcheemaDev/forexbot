"""s168 - TAKEN vs SKIPPED at sub-second level: his clicks vs the SAME setup he passed on, in the same sitting (2026-12-12)

THE USER (2026-12-12): "we need to dig deep on this - if we crack it we have the recipe" (s166: the moments he takes and the ones he
skips look identical on 92 chart features). The one look left in public data (s167 discussion): the last seconds, at 100 ms, against
moments with the SAME setup and the SAME side that he did not take.
DATA (on disk, nothing bought)  his 46 statement clicks in 31 CME windows (backtest/his_tape.entries, corrected clocks): NQ trades with
  aggressor side (nq_trades_windows.pkl), MNQ trades with price and aggressor (mnq_trades_his.pkl), NQ bbo-1s mids (nq_bbo1s.pkl).
SETUP  B1 on CME: the sign of the NQ mid's 15-minute move. A control MATCHES a click when it is in the same window, 2-20 min away at the
  same second of the minute, >= 60 s from any click, and B1 relative to his side is the same (with / against him) as at the click.
  'Side' at a control = his click's side (the trade he would have made there).
FEATURES (aligned to his side; all from data BEFORE the click's second T - the click itself lands somewhere in [T, T+1))
  flow: NQ and MNQ aggressor volume, his way minus the other way, over the last 0.5 / 1 / 3 / 10 s; NQ prints >= 5 lots his way minus
  against (10 s); activity: trades in the last 1 s and 10 s vs the 60 s before (log ratio); price (MNQ prints): move his way over the
  last 0.5 / 1 / 3 / 10 s, the worst move against him in the last 10 s (the micro-dip of s113), and seconds since the last 10-s extreme
  in his direction; the aggressor run at the end (consecutive same-side prints, signed his way).
  Also, flagged as POSSIBLY AFTER THE CLICK: the same flow and price inside [T, T+1).
TESTS  per feature, each click ranked among ITS OWN matched controls (mid-rank 0..1); mean rank vs 0.5 by Wilcoxon on (rank - 0.5);
  Holm over the pre-click features. And the 100-ms profile of aligned NQ flow over the last 10 s: his clicks vs matched controls.
REGISTERED (2026-12-12, before the run)
  M1 no pre-click feature differs at Holm p < 0.05 (mean ranks 0.40-0.60)                                        (80%)
  M2 the 100-ms aligned flow profile of his clicks stays within 2 se of the controls' over the last 10 s          (75%)
  M3 inside the click's own second [T, T+1) the flow leans his way (rank > 0.5, p < 0.05) - the move starting      (60%)
RESULT (2026-12-12, logs/his_matched_subsec.txt / .png; 44 clicks, 769 matched controls: same window, same second of the minute, same
  15-min-move relation to his side) - TAKEN AND SKIPPED LOOK THE SAME BEFORE THE CLICK. 18 pre-click features, smallest Holm 0.42: the
  one lean is the price over the last 3 s moving AGAINST him more than at the matched moments (mean rank 0.39, raw p 0.023) - his
  known entry on a small dip (s30, s113, s125; as a rule s125 found it wins 49.5-50.9% on 231 days). M1 'wrong' only on that rank
  (0.39 < 0.40), not on Holm. The 100-ms profile of aligned NQ aggressor flow over the last 10 s is identical (0 of 100 bins beyond 2 se,
  largest |z| 1.98; M2 right). Inside his click's own second the PRICE already moves his way (rank 0.63, p 0.004) while aggressor flow
  is not yet clearly his way (NQ 0.56, p 0.17; MNQ 0.49) - M3 wrong as registered (flow), right for price: the move starts within
  the click's second, with no footprint in the 10 s before it.
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_matched_subsec.txt"
PNG = ROOT / "logs" / "his_matched_subsec.png"
NS = 1_000_000_000


def feats(T_ns, s, nq, mq):
    """aligned features at the start of second T (ns), side s; nq/mq = (ns, size, aggr[, px]) arrays sorted by ns"""
    f = {}
    def flow(arr, a, b):
        i, j = np.searchsorted(arr[0], [a, b])
        return s * float((arr[1][i:j] * arr[2][i:j]).sum()), j - i
    for w in (0.5, 1, 3, 10):
        f[f"nq_flow_{w}s"] = flow(nq, T_ns - int(w * NS), T_ns)[0]
        f[f"mnq_flow_{w}s"] = flow(mq, T_ns - int(w * NS), T_ns)[0]
    i, j = np.searchsorted(nq[0], [T_ns - 10 * NS, T_ns])
    big = nq[1][i:j] >= 5
    f["nq_big_10s"] = s * float((nq[2][i:j][big]).sum())
    n1 = np.diff(np.searchsorted(nq[0], [T_ns - NS, T_ns]))[0]
    n10 = np.diff(np.searchsorted(nq[0], [T_ns - 10 * NS, T_ns]))[0]
    n60 = np.diff(np.searchsorted(nq[0], [T_ns - 70 * NS, T_ns - 10 * NS]))[0]
    f["act_1s"] = np.log((n1 + 1) / (n60 / 60 + 1))
    f["act_10s"] = np.log((n10 + 1) / (n60 / 6 + 1))
    k = np.searchsorted(mq[0], T_ns) - 1
    if k < 0:
        return None
    p0 = mq[3][k]
    for w in (0.5, 1, 3, 10):
        kk = np.searchsorted(mq[0], T_ns - int(w * NS)) - 1
        f[f"px_{w}s"] = s * (p0 - mq[3][kk]) if kk >= 0 else np.nan
    a, b = np.searchsorted(mq[0], [T_ns - 10 * NS, T_ns])
    seg = mq[3][a:b]
    if len(seg) > 1:
        path = s * (seg - seg[0])
        f["dip_10s"] = float(path.min())
        ext = np.argmax(path)
        f["since_ext_10s"] = (T_ns - mq[0][a + ext]) / NS
    else:
        f["dip_10s"], f["since_ext_10s"] = np.nan, np.nan
    ag = nq[2][max(i, j - 50):j]
    run = 0
    if len(ag):
        last = ag[-1]
        for v in ag[::-1]:
            if v != last:
                break
            run += 1
        run *= s * last
    f["aggr_run"] = run
    f["IN_nq_flow"] = flow(nq, T_ns, T_ns + NS)[0]
    f["IN_mnq_flow"] = flow(mq, T_ns, T_ns + NS)[0]
    kk = np.searchsorted(mq[0], T_ns + NS) - 1
    f["IN_px"] = s * (mq[3][kk] - p0)
    prof = []
    for q in range(100):
        prof.append(flow(nq, T_ns - (100 - q) * NS // 10, T_ns - (99 - q) * NS // 10)[0])
    f["_prof"] = np.array(prof)
    return f


def main():
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    import backtest.his_tape as TP
    X = TP.entries()
    NT = pickle.loads((DATA / "nq_trades_windows.pkl").read_bytes())
    MT = pickle.loads((DATA / "mnq_trades_his.pkl").read_bytes())
    BB = pickle.loads((DATA / "nq_bbo1s.pkl").read_bytes())
    rows = []
    for key, tr in NT.items():
        a, b = pd.Timestamp(key[0]), pd.Timestamp(key[1])
        cl = X[(X.utc >= a) & (X.utc <= b)]
        if not len(cl) or key not in MT or key not in BB:
            continue
        nq = tuple(tr.sort_values("ns")[c].to_numpy() for c in ("ns", "size", "aggr"))
        m = MT[key].sort_values("ns")
        mq = tuple(m[c].to_numpy() for c in ("ns", "size", "aggr", "px"))
        mid = BB[key]
        mid = mid[~mid.index.duplicated(keep="last")].sort_index()
        grid = pd.date_range(a, b, freq="1s")
        g = mid.reindex(mid.index.union(grid)).ffill().reindex(grid).to_numpy(float)
        offs = [int((pd.Timestamp(r.utc) - a).total_seconds()) for r in cl.itertuples()]

        def b1(i):
            return int(np.sign(g[i] - g[i - 900])) if i >= 900 and np.isfinite(g[i]) and np.isfinite(g[i - 900]) else 0

        for ci, (r, i0) in enumerate(zip(cl.itertuples(), offs)):
            s = int(r.s)
            bc = b1(i0)
            if bc == 0:
                continue
            rel = bc * s
            T_ns = int((a + pd.Timedelta(seconds=i0)).value)
            f = feats(T_ns, s, nq, mq)
            if f is None:
                continue
            f.update(click=f"{key[0]}#{ci}", his=1, rel=rel)
            rows.append(f)
            for kk in list(range(-20, -1)) + list(range(2, 21)):
                j = i0 + 60 * kk
                if j < 900 or j >= len(g) - 2 or min(abs(j - o) for o in offs) < 60 or b1(j) * s != rel:
                    continue
                fc = feats(int((a + pd.Timedelta(seconds=j)).value), s, nq, mq)
                if fc is not None:
                    fc.update(click=f"{key[0]}#{ci}", his=0, rel=rel)
                    rows.append(fc)
    D = pd.DataFrame(rows)
    feats_pre = [c for c in D.columns if c not in ("click", "his", "rel", "_prof") and not c.startswith("IN_")]
    feats_in = [c for c in D.columns if c.startswith("IN_")]
    nh = int(D.his.sum())
    pr(f"backtest/his_matched_subsec.py - {nh} of his clicks with a CME setup reading, {int((1 - D.his).sum())} matched controls "
       f"({D[D.his == 1].rel.eq(1).sum()} clicks with the 15-min move on his side, {D[D.his == 1].rel.eq(-1).sum()} against)")

    def ranks(c):
        rk = []
        for cid, G in D.groupby("click"):
            h = G[G.his == 1][c].to_numpy(float)
            q = G[G.his == 0][c].to_numpy(float)
            q = q[np.isfinite(q)]
            if len(h) and np.isfinite(h[0]) and len(q) >= 3:
                rk.append((np.sum(q < h[0]) + 0.5 * np.sum(q == h[0])) / len(q))
        rk = np.array(rk)
        p = stats.wilcoxon(rk - 0.5).pvalue if len(rk) > 5 and np.any(rk != 0.5) else 1.0
        return rk.mean() if len(rk) else np.nan, len(rk), p

    res = [(c, *ranks(c)) for c in feats_pre]
    ps = np.array([r[3] for r in res])
    hb = np.empty(len(ps))
    run = 0.0
    for r_, i in enumerate(np.argsort(ps)):
        run = max(run, min(1.0, (len(ps) - r_) * ps[i]))
        hb[i] = run
    pr("\nPRE-CLICK (data before his click's second), each click ranked among its own matched controls; > 0.5 = more his way:")
    for (c, m, n, p), h in sorted(zip(res, hb), key=lambda x: x[0][3]):
        pr(f"  {c:<16} mean rank {m:.2f}  (n {n})  p {p:.3f}  Holm {h:.3f}")
    pr("\nINSIDE THE CLICK'S OWN SECOND [T, T+1) - possibly after his click:")
    for c in feats_in:
        m, n, p = ranks(c)
        pr(f"  {c:<16} mean rank {m:.2f}  (n {n})  p {p:.3f}")
    # 100-ms profile
    P = np.stack(D._prof.to_numpy())
    ph = P[D.his.to_numpy() == 1]
    pc = P[D.his.to_numpy() == 0]
    mh, mc = ph.mean(0), pc.mean(0)
    se = np.sqrt(ph.var(0, ddof=1) / len(ph) + pc.var(0, ddof=1) / len(pc))
    zmax = np.nanmax(np.abs((mh - mc) / np.where(se > 0, se, np.nan)))
    out_bins = int(np.sum(np.abs(mh - mc) > 2 * se))
    pr(f"\n100-MS PROFILE of aligned NQ flow, last 10 s: bins beyond 2 se {out_bins} of 100 (about 5 by chance); largest |z| {zmax:.2f}")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    x = np.arange(-10, 0, 0.1) + 0.05
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(x, np.cumsum(mh), label=f"his clicks (n {len(ph)})", color="#2a7")
    ax.plot(x, np.cumsum(mc), label=f"same setup he skipped (n {len(pc)})", color="#888")
    ax.axhline(0, color="k", lw=0.5)
    ax.set_xlabel("seconds before the click's second")
    ax.set_ylabel("cumulative NQ aggressor flow his way (lots)")
    ax.set_title("Last 10 s at 100 ms: his clicks vs matched skipped moments")
    ax.legend()
    fig.tight_layout()
    fig.savefig(PNG, dpi=120)
    m1 = all(h >= 0.05 for h in hb) and all(0.40 <= r[1] <= 0.60 for r in res if r[1] == r[1])
    pr("\n  PREDICTIONS")
    pr(f"   M1 no pre-click feature at Holm < 0.05 (ranks 0.40-0.60) -> {'RIGHT' if m1 else 'WRONG'}")
    pr(f"   M2 100-ms profile within 2 se (<= ~5 bins out of 100, |z| < 3.5) -> {'RIGHT' if out_bins <= 10 and zmax < 3.5 else 'WRONG'}")
    mi, ni, pi = ranks("IN_nq_flow")
    pr(f"   M3 flow inside the click's second leans his way -> {'RIGHT' if mi > 0.5 and pi < 0.05 else 'WRONG'}")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
