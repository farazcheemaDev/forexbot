"""THE BIG PICTURE AROUND EVERY CLICK: 30 minutes before and after, the day, the candles, the volume (2026-12-05)

THE USER (2026-12-05): "look at all the angles, charts and everything ... be in his shoes at that time of the day, at that exact second,
30 mins before and after ... the candles ... no stone unturned". Every earlier file looked at ONE angle (a feature, a level, a market, a
second). This one lays every click out on the same frame and asks which frame his side lives in:
  A  THE PATH  his-way move from 30 minutes before to 30 minutes after, on CME NQ 1-minute closes (front contract by the session's volume),
     against control moments at the same New York clock time (+-20 min) on the other 2026 days, random side. Is his call a 1-minute call
     (s77), or a 30-minute one?
  B  THE MINUTE  where his entry price sits among the Exness mids of the +-60 s around it (0 = the best price of those two minutes for his
     side, 1 = the worst). Does he pick the turn?
  C  THE CONTEXT  at the minute before his click, signed his way: the day's move (from the 18:00 globex open and from 09:30), the last 30 /
     10 / 5 / 1 minutes, the distance from the session VWAP, the position in the day's and the 30-minute range, the 30-minute range against
     its usual size at that time of day, the last 5 minutes' volume against its usual size; each as 'with' / 'against' his side and as a
     rank among the controls.
  D  THE CLOCK  his clicks by New York and Pakistan time, by weekday, and the sittings (clicks within 30 minutes of each other).
  E  THE CHARTS  logs/his_big_picture/page_NN.png: every click on 1-minute candles, 30 minutes either side, with volume, the session VWAP,
     the day's open, his entry and exit marked - the chart he had in front of him, drawn the same way for every trade.

REGISTERED BEFORE THE FIRST RUN (2026-12-05)
  B1  The +30-minute move is his way in 40-65% of clicks and its mean is within 8 points of the control's (his call is short-lived, s77).
      (70%)
  B2  His entry sits in the best third of its +-60 s window more often than the control's ~33%, but in under 60% of clicks. (55%)
  B3  No context feature agrees with his side in more than 70% of the clicks it calls, and none survives Holm at 0.05. (75%)

RESULT (2026-12-05, logs/his_big_picture.txt, logs/his_big_picture/page_01..08.png; 45 clicks - #39 at 18:30 New York opens a new globex
  session and has no 30 minutes before it) - B2, B3 right; B1 WRONG: HIS SIDE IS STILL RIGHT AN HOUR LATER.
  A  his-way move from the last complete minute: +1 min +8.8 (71%), +5 +10.5, +10 +12.2, +30 +22.6 (67%, t 2.8 vs random-side controls
     at the same clock time), +60 +35.6 (71%); 30-min adverse excursion -26 vs -48 for controls (t 5.0). First click of each of the 31
     sittings only: +30 +23.6 (21/31), +60 +39.5, median +35 (23/30, p 0.005). Same-day moments within 30 min on HIS side carry about
     half of it (+60: +21.8; +-3 h: +4.1) but nothing at +1..+5 min (+0.2..+1.2): the first minutes are his moment, the hour is the
     hour's direction he is on. NULL (scratch, 7,007 random 2026 moments with the side picked in hindsight to win the +-7 race): such a
     winner drifts +7.7 / +9.4 / +10.0 / +10.0 at +1 / +5 / +30 / +60 min and stops; his first clicks vs that null t 0.75 / 1.30 / 1.72
     at +10 / +30 / +60 (20 of 30 beat it at +60) - SUGGESTIVE, NOT PROVEN. Out of sample (his 7 newer clicks, 3 sittings, Exness MT5
     minutes): first clicks his way at +30 min 3 of 3 (+17, +37, +19), at +60 min 2 of 3.
  B  his entry among the +-60 s Exness mids: mean rank 0.33 (control 0.49), best third 54% vs 29% (p 0.001) - but split, the 60 s BEFORE
     give 0.43 vs 0.48 (a slight pullback entry, s114) and the 60 s AFTER 0.24 vs 0.50: it is the move after, not a picked turn.
  C  the context at his click is ORDINARY on every axis: with the day's move 46-47%, the last 30 / 10 / 5 / 1 min 47-55%, above / below
     VWAP 40%, day-range and 30-min-range position 47-51% (ranks 0.48-0.54, every Holm 1.00); 30-min range 1.12x usual (rank 0.50),
     last-5-min volume 0.91x usual (rank 0.45). He buys after down-runs and up-runs alike, at the day's high or low alike.
  D  10:30-12:00 New York 14 and 14:00-16:00 11 of 45 (20:00 and 23:00 Pakistan time); Fri 14, Mon 13, Tue 8, Wed 6, Thu 4; 30 sittings,
     most a single click; inside a sitting the next click changes side 5 of 15 times (2026-09-14: a losing buy, then five sells as the
     afternoon rolled over).
  E  read by eye: no repeated picture - fades of a spike top (#1, #12), buys at the low of a 30-min slide (#8, #16, #23), buys after a
     V turned (#4, #26, #34), sells inside a downtrend (#36, #45, #46), entries in flat tape (#14, #19, #37); C confirms none is a habit.

    python -m backtest.his_big_picture
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.his_level_memory import TICKS  # noqa: E402

NQ = ROOT / "strategy_analysis" / "data" / "nq_1m" / "NQ_2026.parquet"
OUT = ROOT / "logs" / "his_big_picture"
LOG = ROOT / "logs" / "his_big_picture.txt"
OFFS = [-30, -15, -10, -5, -2, -1, 1, 2, 5, 10, 15, 30]
RNG = np.random.default_rng(1205)
NY = "America/New_York"


def load_nq() -> pd.DataFrame:
    """1-minute bars of the contract with the most volume in each globex session (18:00 New York to 17:00), indexed by UTC minute."""
    d = pd.read_parquet(NQ)
    loc = d.ts_event.dt.tz_convert(NY)
    d["sess"] = (loc + pd.Timedelta(hours=6)).dt.strftime("%Y-%m-%d")        # 18:00 belongs to the next day's session
    vol = d.groupby(["sess", "instrument_id"]).volume.sum().reset_index()
    front = vol.sort_values("volume").drop_duplicates("sess", keep="last").set_index("sess").instrument_id
    d = d[d.instrument_id.to_numpy() == front.reindex(d.sess).to_numpy()]
    d = d.drop_duplicates("ts_event").set_index("ts_event").sort_index()
    return d


def session_frame(d: pd.DataFrame, sess: str) -> pd.DataFrame:
    s = d[d.sess == sess].copy()
    loc = s.index.tz_convert(NY)
    s["mny"] = (loc.hour * 60 + loc.minute).to_numpy()                       # New York minute of day
    s["cum_pv"] = (s.close * s.volume).cumsum()
    s["cum_v"] = s.volume.cumsum()
    s["vwap"] = s.cum_pv / s.cum_v
    return s


def context(s: pd.DataFrame, i: int, usual_rng: float, usual_vol: float) -> dict:
    """Context at bar i (the last COMPLETE minute before the click); raw signs, + = up."""
    c = s.close.to_numpy()
    h, lo = s.high.to_numpy(), s.low.to_numpy()
    mny = s.mny.to_numpy()
    p = c[i]
    f = {}
    f["day move from 18:00"] = p - s.open.iloc[0]
    cash = np.flatnonzero(mny == 9 * 60 + 30)
    if len(cash) and cash[0] <= i:
        f["day move from 09:30"] = p - s.open.iloc[cash[0]]
    for k in (30, 10, 5, 1):
        if i - k >= 0:
            f[f"last {k} min"] = p - c[i - k]
    f["above VWAP"] = p - s.vwap.iloc[i]
    hi, lw = h[:i + 1].max(), lo[:i + 1].min()
    if hi > lw:
        f["day range position (0.5 = middle)"] = (p - lw) / (hi - lw) - 0.5
    a = max(0, i - 29)
    hi30, lo30 = h[a:i + 1].max(), lo[a:i + 1].min()
    if hi30 > lo30:
        f["30-min range position"] = (p - lo30) / (hi30 - lo30) - 0.5
    f["_rng30"] = (hi30 - lo30) / usual_rng if usual_rng > 0 else np.nan
    v5 = s.volume.to_numpy()[max(0, i - 4):i + 1].sum()
    f["_vol5"] = v5 / usual_vol if usual_vol > 0 else np.nan
    return f


def path(s: pd.DataFrame, i: int, side: int) -> dict:
    c = s.close.to_numpy()
    out = {}
    for k in OFFS:
        j = i + k
        out[k] = side * (c[j] - c[i]) if 0 <= j < len(c) else np.nan
    j1 = min(len(c), i + 31)
    if i + 1 < j1:
        up = side * (s.high.to_numpy()[i + 1:j1] - c[i]) if side > 0 else side * (s.low.to_numpy()[i + 1:j1] - c[i])
        dn = side * (s.low.to_numpy()[i + 1:j1] - c[i]) if side > 0 else side * (s.high.to_numpy()[i + 1:j1] - c[i])
        out["mfe30"], out["mae30"] = up.max(), dn.min()
    return out


def minute_rank(ts, mid, t, side):
    """0 = his entry is the best price of the +-60 s for his side, 1 = the worst."""
    i = np.searchsorted(ts, t, "right") - 1
    if i < 0:
        return np.nan
    a, b = np.searchsorted(ts, t - 60, "left"), np.searchsorted(ts, t + 60, "right")
    w = mid[a:b]
    if len(w) < 20:
        return np.nan
    e = mid[i]
    return float(np.mean(side * (w - e) < 0)) if side > 0 else float(np.mean(side * (w - e) < 0))


def usual(d: pd.DataFrame, sessions: list, sess: str, mny: int):
    """Median 30-minute range and 5-minute volume at this New York minute over the 20 sessions before."""
    k = sessions.index(sess)
    rr, vv = [], []
    for s2 in sessions[max(0, k - 20):k]:
        f = SESS[s2]
        j = np.flatnonzero(f.mny.to_numpy() == mny)
        if not len(j) or j[0] < 30:
            continue
        j = j[0]
        rr.append(f.high.to_numpy()[j - 29:j + 1].max() - f.low.to_numpy()[j - 29:j + 1].min())
        vv.append(f.volume.to_numpy()[j - 4:j + 1].sum())
    return (np.median(rr) if rr else np.nan), (np.median(vv) if vv else np.nan)


SESS: dict = {}


def draw(rows, d):
    OUT.mkdir(parents=True, exist_ok=True)
    per = 6
    for p0 in range(0, len(rows), per):
        fig, axes = plt.subplots(per, 1, figsize=(13, 3.3 * per))
        for ax, r in zip(np.atleast_1d(axes), rows[p0:p0 + per]):
            s = SESS[r["sess"]]
            i = r["i"]
            a, b = max(0, i - 30), min(len(s), i + 32)
            w = s.iloc[a:b]
            x = np.arange(len(w))
            up = (w.close >= w.open).to_numpy()
            ax.vlines(x, w.low, w.high, color=np.where(up, "#2e7d32", "#c62828"), lw=0.8)
            ax.bar(x, (w.close - w.open).abs().clip(lower=0.25), bottom=np.minimum(w.open, w.close),
                   color=np.where(up, "#66bb6a", "#ef5350"), width=0.7)
            ax.plot(x, w.vwap, color="#6a1b9a", lw=1, label="session VWAP")
            ax.axhline(s.open.iloc[0], color="grey", lw=0.6, ls=":", label="18:00 open")
            cash = np.flatnonzero(s.mny.to_numpy() == 9 * 60 + 30)
            if len(cash) and cash[0] <= i:
                ax.axhline(s.open.iloc[cash[0]], color="black", lw=0.6, ls="--", label="09:30 open")
            ex = i + 1 - a + r["sec"] / 60.0
            ax.axvline(ex, color="#1565c0", lw=1.2)
            ax.scatter([ex], [r["px"]], marker="^" if r["side"] > 0 else "v", s=90, color="#1565c0", zorder=5)
            xo = ex + r["hold"] / 60.0
            ax.scatter([xo], [r["px"] + r["side"] * r["pts"]], marker="x", s=60, color="black", zorder=5)
            lo_, hi_ = w.low.min(), w.high.max()
            ax.set_ylim(lo_ - 0.25 * (hi_ - lo_), hi_ + 0.05 * (hi_ - lo_))
            ax2 = ax.twinx()
            ax2.bar(x, w.volume, color="#90a4ae", width=0.7, alpha=0.5)
            ax2.set_ylim(0, w.volume.max() * 4)
            ax2.set_yticks([])
            ax.set_title(f"#{r['n']}  {r['ny']:%a %Y-%m-%d %H:%M:%S} New York  {'BUY' if r['side'] > 0 else 'SELL'} "
                         f"{r['pts']:+.2f} pts in {r['hold']:.0f} s   (CME NQ 1-min, 30 min each side; blue = his entry, x = his exit)",
                         fontsize=9)
            ax.tick_params(labelsize=7)
            ax.set_xticks(x[::5])
            ax.set_xticklabels([f"{k - (i - a)}" for k in x[::5]], fontsize=7)
        for ax in np.atleast_1d(axes)[len(rows[p0:p0 + per]):]:
            ax.axis("off")
        fig.tight_layout()
        fig.savefig(OUT / f"page_{p0 // per + 1:02d}.png", dpi=72)
        plt.close(fig)


def main():
    from scipy.stats import binomtest
    import backtest.his_tape as TP
    x = TP.entries()
    d = load_nq()
    sessions = sorted(d.sess.unique())
    for s in sessions:
        SESS[s] = session_frame(d, s)
    ticks = {pd.Timestamp(k).normalize(): v for k, v in pickle.loads(TICKS.read_bytes()).items() if v is not None}
    rows = []
    for r in x.itertuples():
        T = pd.Timestamp(r.utc).tz_localize("UTC") if pd.Timestamp(r.utc).tzinfo is None else pd.Timestamp(r.utc)
        loc = T.tz_convert(NY)
        sess = (loc + pd.Timedelta(hours=6)).strftime("%Y-%m-%d")
        if sess not in SESS:
            continue
        s = SESS[sess]
        m0 = T.floor("min")
        j = np.searchsorted(s.index.values, m0.to_datetime64(), "left") - 1   # the last complete minute before the click
        if j < 31:
            continue
        mny = int(s.mny.iloc[j])
        ur, uv = usual(d, sessions, sess, mny)
        rows.append(dict(n=r.Index + 1, sess=sess, i=j, side=int(r.s), ny=loc, sec=(T - m0).total_seconds(), px=float(r.open_price),
                         pts=float(r.s) * (float(r.close_price) - float(r.open_price)),
                         hold=(pd.Timestamp(r.close_time) - pd.Timestamp(r.open_time)).total_seconds(),
                         d=pd.Timestamp(r.d), t=float(r.t), mny=mny,
                         ctx=context(s, j, ur, uv), path=path(s, j, int(r.s))))
    # controls: same New York minute +-20 on the other sessions, random side
    ctl = []
    for r in rows:
        others = [s2 for s2 in sessions if s2 != r["sess"]]
        for s2 in RNG.choice(others, size=min(30, len(others)), replace=False):
            f = SESS[s2]
            jj = np.flatnonzero(np.abs(f.mny.to_numpy() - (r["mny"] + int(RNG.integers(-20, 21)))) == 0)
            if not len(jj) or jj[0] < 31 or jj[0] + 31 >= len(f):
                continue
            jj = jj[0]
            side = int(RNG.choice([-1, 1]))
            ur, uv = usual(d, sessions, s2, int(f.mny.iloc[jj]))
            ctl.append(dict(n=r["n"], side=side, ctx=context(f, jj, ur, uv), path=path(f, jj, side)))
    L = [f"backtest/his_big_picture.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; {len(rows)} clicks on CME NQ 1-min "
         f"(front contract by session volume), {len(ctl)} controls (same NY minute +-20 on other 2026 sessions, random side)", ""]
    # A
    L.append("A. THE PATH, points HIS WAY from the close of the last complete minute before the click (control = random side)")
    L.append(f"   {'minutes':>8}{'his mean':>10}{'median':>8}{'his way':>9}{'ctl mean':>10}{'ctl sd':>8}{'t vs ctl':>10}")
    pa = {}
    for k in OFFS + ["mfe30", "mae30"]:
        hv = np.array([r["path"].get(k, np.nan) for r in rows], float)
        cv = np.array([c["path"].get(k, np.nan) for c in ctl], float)
        hv, cv = hv[np.isfinite(hv)], cv[np.isfinite(cv)]
        t = (hv.mean() - cv.mean()) / np.sqrt(hv.var(ddof=1) / len(hv) + cv.var(ddof=1) / len(cv))
        pa[k] = (hv, cv)
        L.append(f"   {str(k):>8}{hv.mean():>10.2f}{np.median(hv):>8.2f}{np.mean(hv > 0) * 100:>8.0f}%{cv.mean():>10.2f}{cv.std():>8.2f}{t:>10.2f}")
    # B
    ranks, cr = [], []
    for r in rows:
        dd = ticks.get(r["d"].normalize())
        if dd is None:
            continue
        ts, mid = dd[0], dd[1]
        if not (ts[0] + 60 <= r["t"] <= ts[-1] - 60):
            continue
        ranks.append(minute_rank(ts, mid, r["t"], r["side"]))
        for c in RNG.uniform(r["t"] - 1200, r["t"] + 1200, size=40):
            if ts[0] + 60 <= c <= ts[-1] - 60:
                cr.append(minute_rank(ts, mid, c, int(RNG.choice([-1, 1]))))
    ranks, cr = np.array([v for v in ranks if np.isfinite(v)]), np.array([v for v in cr if np.isfinite(v)])
    best3 = np.mean(ranks < 1 / 3)
    L += ["", f"B. THE MINUTE: his entry among the Exness mids of the +-60 s (0 = best for his side), {len(ranks)} clicks on tick days",
          f"   his mean {ranks.mean():.2f}, median {np.median(ranks):.2f}; best third {best3 * 100:.0f}%, worst third "
          f"{np.mean(ranks > 2 / 3) * 100:.0f}%  | control mean {cr.mean():.2f}, best third {np.mean(cr < 1 / 3) * 100:.0f}% "
          f"(p one-sided {binomtest(int((ranks < 1 / 3).sum()), len(ranks), np.mean(cr < 1 / 3), alternative='greater').pvalue:.3f})"]
    # C
    keys = [k for k in rows[0]["ctx"] if not k.startswith("_")] + [k for k in ("day move from 09:30",) if k not in rows[0]["ctx"]]
    keys = list(dict.fromkeys(keys))
    L += ["", "C. THE CONTEXT at the minute before his click: does his side go WITH it (+) or AGAINST it?",
          f"   {'feature':<36}{'n':>4}{'with him':>10}{'p':>8}{'Holm':>7}{'rank':>7}{'his mean':>10}"]
    cres = []
    for k in keys:
        hv = np.array([r["side"] * r["ctx"][k] for r in rows if k in r["ctx"]], float)
        cv = np.array([c["side"] * c["ctx"][k] for c in ctl if k in c["ctx"]], float)
        nz = hv[hv != 0]
        kk = int((nz > 0).sum())
        p = binomtest(kk, len(nz), 0.5).pvalue if len(nz) else 1.0
        rk = np.mean([(np.sum(cv < v) + 0.5 * np.sum(cv == v)) / len(cv) for v in hv]) if len(cv) else np.nan
        cres.append([k, len(nz), kk / len(nz) if len(nz) else np.nan, p, rk, hv.mean()])
    order = np.argsort([c[3] for c in cres])
    run = 0.0
    holm = {}
    for q, ix in enumerate(order):
        run = max(run, min(1.0, cres[ix][3] * (len(cres) - q)))
        holm[ix] = run
    for ix, c in enumerate(cres):
        L.append(f"   {c[0]:<36}{c[1]:>4}{c[2] * 100:>9.0f}%{c[3]:>8.3f}{holm[ix]:>7.3f}{c[4]:>7.2f}{c[5]:>10.2f}")
    for lab, key in (("30-min range vs its usual size at that minute", "_rng30"), ("last-5-min volume vs its usual size", "_vol5")):
        hv = np.array([r["ctx"].get(key, np.nan) for r in rows], float)
        cv = np.array([c["ctx"].get(key, np.nan) for c in ctl], float)
        hv, cv = hv[np.isfinite(hv)], cv[np.isfinite(cv)]
        rk = np.mean([(np.sum(cv < v) + 0.5 * np.sum(cv == v)) / len(cv) for v in hv])
        L.append(f"   {lab:<48} his median {np.median(hv):.2f}x, control median {np.median(cv):.2f}x, his rank {rk:.2f}")
    # D
    pk = [(r["ny"] + pd.Timedelta(hours=10 if r["ny"].dst() else 10)).hour for r in rows]
    nyh = [r["ny"].hour + r["ny"].minute / 60 for r in rows]
    bins = [0, 4, 8, 9.5, 10.5, 12, 14, 16, 20, 24]
    hist = np.histogram(nyh, bins=bins)[0]
    L += ["", "D. THE CLOCK", "   New York hour bands: " + "  ".join(f"{bins[q]:g}-{bins[q + 1]:g}h {hist[q]}" for q in range(len(hist)))]
    pkt = [(r["ny"].tz_convert("Asia/Karachi")).hour for r in rows]
    L.append("   Pakistan hour: " + "  ".join(f"{h}:00 {pkt.count(h)}" for h in sorted(set(pkt))))
    wd = pd.Series([r["ny"].strftime("%a") for r in rows]).value_counts()
    L.append("   weekday: " + "  ".join(f"{k} {v}" for k, v in wd.items()))
    srt = sorted(rows, key=lambda r: r["ny"])
    sit, cur = [], [srt[0]]
    for r in srt[1:]:
        if (r["ny"] - cur[-1]["ny"]).total_seconds() <= 1800:
            cur.append(r)
        else:
            sit.append(cur)
            cur = [r]
    sit.append(cur)
    L.append(f"   sittings (clicks within 30 min): {len(sit)}; sizes " + " ".join(str(len(q)) for q in sit))
    flips = sum(1 for q in sit for a, b in zip(q, q[1:]) if a["side"] != b["side"])
    pairs = sum(len(q) - 1 for q in sit)
    L.append(f"   inside a sitting the next click changes side {flips} of {pairs} times")
    # per trade table
    L += ["", "PER CLICK (his way): day = from 18:00; d930 = from 09:30; m30/m5/m1 = last 30/5/1 min; vwap = above VWAP; "
          "pos = day-range position; +1/+5/+30 = path after; rng30, vol5 = vs usual"]
    L.append(f"   {'#':>3} {'New York':<20}{'side':>5}{'day':>7}{'d930':>7}{'m30':>7}{'m5':>6}{'m1':>6}{'vwap':>7}{'pos':>6}"
             f"{'+1':>6}{'+5':>6}{'+30':>7}{'rng30':>6}{'vol5':>6}{'pts':>7}")
    for r in rows:
        c, s = r["ctx"], r["side"]

        def g(k, mult=1.0):
            v = c.get(k, np.nan)
            return s * v * mult if np.isfinite(v) else np.nan
        L.append(f"   {r['n']:>3} {r['ny']:%a %m-%d %H:%M:%S} {'BUY' if s > 0 else 'SELL':>5}{g('day move from 18:00'):>7.0f}"
                 f"{g('day move from 09:30'):>7.0f}{g('last 30 min'):>7.0f}{g('last 5 min'):>6.0f}{g('last 1 min'):>6.1f}"
                 f"{g('above VWAP'):>7.0f}{g('day range position (0.5 = middle)'):>6.2f}{r['path'][1]:>6.1f}{r['path'][5]:>6.1f}"
                 f"{r['path'][30]:>7.1f}{c['_rng30']:>6.2f}{c['_vol5']:>6.2f}{r['pts']:>7.2f}")
    draw(rows, d)
    hv30, cv30 = pa[30]
    b1 = 0.40 <= np.mean(hv30 > 0) <= 0.65 and abs(hv30.mean() - cv30.mean()) <= 8
    b2 = np.mean(cr < 1 / 3) < best3 < 0.60
    b3 = all(c[2] <= 0.70 for c in cres) and all(h >= 0.05 for h in holm.values())
    L += ["", "PREDICTIONS",
          f"  B1 +30 min his way 40-65%, mean within 8 points of control ({np.mean(hv30 > 0) * 100:.0f}%, {hv30.mean():+.1f} vs "
          f"{cv30.mean():+.1f}) -> {'RIGHT' if b1 else 'WRONG'}",
          f"  B2 best third more often than control but under 60% ({best3 * 100:.0f}% vs {np.mean(cr < 1 / 3) * 100:.0f}%) -> "
          f"{'RIGHT' if b2 else 'WRONG'}",
          f"  B3 no context feature over 70% with him, none Holm < 0.05 -> {'RIGHT' if b3 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
