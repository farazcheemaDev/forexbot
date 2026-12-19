"""CAN PUBLIC CROSS-MARKET DATA CALL NASDAQ'S NEXT HOUR AT HIS CLOCK TIMES? (2026-12-05)

s119-s121 left one lead with a strategy path that does not need him: his side tends to be right about the NEXT HOUR (implied hour
accuracy ~0.76, fragile: +22..+33 points vs +9 for a hindsight 7-point winner). If any public market calls NQ's next hour at
10:30-15:00 New York, that is a book in its own right. nq_scalp_ml.py tested NQ's own price / volume up to 30 min (IC <= 0.016);
cross-market features at 60 min were never tested.
DATA  CME NQ 1-minute (front contract by session volume, 2010-06..2026-10) + HistData minutes (S&P SPXUSD, DAX GRXEUR, USDJPY,
  EURUSD, AUDUSD, gold XAUUSD; 2010/11..2026-09), all by UTC minute, each read as of the minute (last close at or before).
MOMENTS  every 15 min 10:30 .. 15:00 New York on NQ cash days; TARGET sign of NQ's move over the next 60 min.
FEATURES (signed so + = good for NQ: yen and gold flipped)  the market's move over the last 30 and 60 min (log); S&P and DAX also as
  'ahead of NQ' (their move minus NQ's); NQ's own 30 / 60 min and its move since 09:30.
TESTS  A: each feature alone as a rule (trade NQ the way it points) - hit rate of the next-hour sign, tune / holdout (60 / 40 by date);
  B: walk-forward logistic (train on years before, test each year 2014-2026) - AUC per year, pooled hit rate of the most confident 20%;
  C: his clicks - his side vs each feature's sign (n ~45, Holm).

REGISTERED BEFORE THE FIRST RUN (2026-12-05)
  D1  No single feature calls the next hour above 53% on both halves. (80%)
  D2  Walk-forward AUC 0.49-0.53 pooled; its most confident 20% right under 54%. (80%)
  D3  At his clicks no feature agrees with his side over 70% with Holm < 0.05. (85%)

RESULT (2026-12-04 23:40 UTC, logs/his_hour_drivers.txt)
  A. No single cross-market feature calls NQ's next hour beyond 53% on both halves (best: SPX60 50.5% / 53.0%).
  B. Walk-forward logistic: pooled AUC 0.524; 2014-20 ~0.50 (0.474-0.532), 2021-26 0.540-0.557 every year; most confident 20% right
     56.6%. D2 WRONG: a real but small next-hour signal (intraday momentum + 'S&P ahead of NQ'), strong only since 2021.
  C. His clicks: no feature agrees with his side beyond 62% (Holm 1.00); SPX-NQ30 38% (he leans AGAINST 'S&P ahead'). His next hour
     +10.3 bp, 72% his way.
  D. The model itself agrees with his side 22 of 45 (49%); in its confident 20%, 8 of 20. His hour tilt is NOT this model.
  CORRECTION 2026-12-05 (same day, after hour_book_registered.py's parity gate found histdata_1m.dst_gap: from 2019 HistData's stamps
     are an hour early in the US/EU daylight-saving gap weeks): re-run on the corrected data (log before the fix kept as
     logs/his_hour_drivers_pre_dstfix.txt): pooled AUC 0.512 (2014-20 0.49-0.53, 2021-26 0.487 / 0.567 / 0.550 / 0.520 / 0.497 /
     0.509 - no regime); confident 20% right 54.9%; the model agrees with his side 23 of 45 (51%). The one-trade-a-day book below is
     +1.17 bp gross 2014-20 (t 1.1) and +0.11 bp 2021-26 (t 0.1): THE LEAD WAS THE BUG. The registered test (hour_book_registered.py)
     is DEAD on both data versions. The numbers below are the pre-fix ones, kept for the record.
  POST HOC (session scratch, numbers kept here; the 2021 split was CHOSEN AFTER LOOKING at B): one trade a day at the model's most
     confident call (top 20%), 60-min hold: 2021-26 +3.98 bp gross (t 2.89, n 997), +2.71 net of 1.27 bp; 2014-20 +1.75 bp (t 1.7).
     Daily correlation with the NOISE book (nq_noise.py) -0.025 (2014-20) / +0.031 (2021-26); on noise-flat days +1.36 bp (n 553) /
     +1.7 bp (n 375); same sign as noise when both trade 55.6% / 57.0%. A LEAD for a second NASDAQ book, nearly uncorrelated with
     noise; it needs a registered forward / out-of-split test before anything else. D1 right, D2 wrong, D3 right.

    python -m backtest.his_hour_drivers
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA = ROOT / "strategy_analysis" / "data"
LOG = ROOT / "logs" / "his_hour_drivers.txt"
NY = "America/New_York"
HD = {"SPX": ("SPXUSD", 1), "DAX": ("GRXEUR", 1), "JPY": ("USDJPY", 1), "EUR": ("EURUSD", -1), "AUD": ("AUDUSD", 1),
      "GOLD": ("XAUUSD", -1)}
# USDJPY up = yen weaker = risk-on (+); EURUSD up = dollar weaker: sign by convention -1 here is 'dollar up = +'? keep raw and let
# section A report both directions via the hit rate (a rule below 50% is a rule the other way).


def load_nq() -> pd.Series:
    parts = []
    for f in sorted((DATA / "nq_1m").glob("NQ_*.parquet")):
        d = pd.read_parquet(f, columns=["ts_event", "close", "volume", "instrument_id"])
        loc = d.ts_event.dt.tz_convert(NY)
        d["sess"] = (loc + pd.Timedelta(hours=6)).dt.strftime("%Y-%m-%d")
        vol = d.groupby(["sess", "instrument_id"]).volume.sum().reset_index()
        front = vol.sort_values("volume").drop_duplicates("sess", keep="last").set_index("sess").instrument_id
        d = d[d.instrument_id.to_numpy() == front.reindex(d.sess).to_numpy()]
        parts.append(d[["ts_event", "close"]])
    d = pd.concat(parts).drop_duplicates("ts_event").sort_values("ts_event")
    return pd.Series(d.close.to_numpy(float), index=d.ts_event.dt.tz_convert("UTC").dt.tz_localize(None).values.astype("datetime64[ns]"))


def load_hd(sym) -> pd.Series:
    d = pd.read_parquet(DATA / "histdata" / f"{sym}.parquet", columns=["t", "c"])
    idx = pd.to_datetime(d.t.to_numpy(), unit="ms").values.astype("datetime64[ns]") + np.timedelta64(60, "s")   # close of the minute
    return pd.Series(d.c.to_numpy(float), index=idx).sort_index()


def at(s: pd.Series, T: np.ndarray) -> np.ndarray:
    i = np.searchsorted(s.index.values, T, "right") - 1
    v = np.where(i >= 0, s.values[np.clip(i, 0, None)], np.nan)
    stale = np.where(i >= 0, (T - s.index.values[np.clip(i, 0, None)]) > np.timedelta64(5, "m"), True)
    return np.where(stale, np.nan, v)


def moments(nq: pd.Series) -> pd.DataFrame:
    idx = pd.DatetimeIndex(nq.index).tz_localize("UTC").tz_convert(NY)
    mins = idx.hour * 60 + idx.minute
    keep = (mins >= 10 * 60 + 30) & (mins <= 15 * 60) & (mins % 15 == 0) & (idx.dayofweek < 5)
    T = nq.index.values[keep] + np.timedelta64(60, "s")          # the close of that minute = decision time
    day = idx[keep].strftime("%Y-%m-%d")
    open930 = {}
    m930 = (mins == 9 * 60 + 30)
    for ts, dd in zip(nq.index.values[m930], idx[m930].strftime("%Y-%m-%d")):
        open930[dd] = ts
    t930 = np.array([open930.get(d, np.datetime64("NaT")) for d in day], dtype="datetime64[ns]")
    return pd.DataFrame({"T": T, "day": day, "t930": t930})


def features(M: pd.DataFrame, nq: pd.Series, hd: dict) -> pd.DataFrame:
    T = M["T"].to_numpy()
    F = pd.DataFrame(index=M.index)
    p0 = at(nq, T)
    F["y"] = np.log(at(nq, T + np.timedelta64(60, "m")) / p0)
    for k in (30, 60):
        F[f"NQ{k}"] = np.log(p0 / at(nq, T - np.timedelta64(k, "m")))
    ok930 = ~np.isnat(M.t930.to_numpy())
    p930 = np.full(len(T), np.nan)
    p930[ok930] = at(nq, M.t930.to_numpy()[ok930] + np.timedelta64(60, "s"))
    F["NQday"] = np.log(p0 / p930)
    for name, s in hd.items():
        q0 = at(s, T)
        for k in (30, 60):
            F[f"{name}{k}"] = np.log(q0 / at(s, T - np.timedelta64(k, "m")))
        if name in ("SPX", "DAX"):
            for k in (30, 60):
                F[f"{name}-NQ{k}"] = F[f"{name}{k}"] - F[f"NQ{k}"]
    return F


def main():
    from scipy.stats import binomtest
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    nq = load_nq()
    hd = {k: load_hd(v[0]) for k, v in HD.items()}
    M = moments(nq)
    F = features(M, nq, hd)
    F["day"] = M.day.to_numpy()
    F = F[np.isfinite(F.y) & (F.y != 0)]
    feats = [c for c in F.columns if c not in ("y", "day")]
    days = sorted(F.day.unique())
    cut = days[int(len(days) * 0.6)]
    L = [f"backtest/his_hour_drivers.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; {len(F)} moments on {len(days)} NQ days "
         f"{days[0]} .. {days[-1]}; tune < {cut} <= holdout; target = sign of NQ's next 60 min", "",
         "A. EACH FEATURE AS A RULE (trade NQ the way it moved): next-hour hit rate", f"   {'feature':<10}{'n':>8}{'tune':>8}{'holdout':>9}"]
    up = (F.y > 0).to_numpy()
    best = []
    for f in feats:
        v = F[f].to_numpy()
        m = np.isfinite(v) & (v != 0)
        hit = (np.sign(v) > 0) == up
        tu = m & (F.day < cut).to_numpy()
        ho = m & (F.day >= cut).to_numpy()
        a, b = hit[tu].mean(), hit[ho].mean()
        best.append((f, a, b))
        L.append(f"   {f:<10}{m.sum():>8}{a * 100:>7.1f}%{b * 100:>8.1f}%")
    both = [(f, a, b) for f, a, b in best if min(a, b) > 0.53 or max(a, b) < 0.47]
    L.append(f"   features beyond 53% (either direction) on BOTH halves: {[f for f, _, _ in both] or 'none'}")
    # B: walk-forward logistic
    F["year"] = F.day.str[:4].astype(int)
    X = F[feats].copy()
    preds, ys, yrs = [], [], []
    L += ["", "B. WALK-FORWARD LOGISTIC (all features, standardised on the training years; test each year)"]
    for Y in range(2014, 2027):
        tr = (F.year < Y).to_numpy() & X.notna().all(axis=1).to_numpy()
        te = (F.year == Y).to_numpy() & X.notna().all(axis=1).to_numpy()
        if te.sum() < 100:
            continue
        mu, sd = X[tr].mean(), X[tr].std()
        mdl = LogisticRegression(C=0.1, max_iter=500).fit(((X[tr] - mu) / sd).to_numpy(), up[tr])
        pr = mdl.predict_proba(((X[te] - mu) / sd).to_numpy())[:, 1]
        auc = roc_auc_score(up[te], pr)
        L.append(f"   {Y}: n {te.sum():>5}  AUC {auc:.3f}")
        preds.append(pr), ys.append(up[te]), yrs.append(np.full(te.sum(), Y))
    P, Yv = np.concatenate(preds), np.concatenate(ys)
    conf = np.abs(P - 0.5)
    top = conf >= np.quantile(conf, 0.8)
    right = ((P > 0.5) == Yv)
    yearly = [roc_auc_score(y, p) for p, y in zip(preds, ys)]
    L.append(f"   pooled AUC {roc_auc_score(Yv, P):.3f}; mean of yearly AUCs {np.mean(yearly):.3f} (se {np.std(yearly, ddof=1) / np.sqrt(len(yearly)):.3f});"
             f" all calls right {right.mean() * 100:.1f}%; most confident 20% right {right[top].mean() * 100:.1f}% (n {top.sum()})")
    # C: his clicks
    import backtest.his_tape as TP
    x = TP.entries()
    Tc = pd.to_datetime(x.utc).values.astype("datetime64[ns]")
    Mh = pd.DataFrame({"T": Tc, "day": pd.to_datetime(x.utc).dt.tz_localize("UTC").dt.tz_convert(NY).dt.strftime("%Y-%m-%d").to_numpy()})
    t930 = []
    for d in Mh.day:
        ts = pd.Timestamp(d + " 09:30", tz=NY).tz_convert("UTC").tz_localize(None).to_datetime64()
        t930.append(ts)
    Mh["t930"] = np.array(t930, dtype="datetime64[ns]")
    Fh = features(Mh, nq, hd)
    L += ["", f"C. HIS CLICKS ({len(Fh)}): his side vs the feature's sign (feature measured to the minute before the click)",
          f"   {'feature':<10}{'n':>4}{'with him':>10}{'p':>8}{'Holm':>7}"]
    rows = []
    s = x.s.to_numpy()
    for f in feats:
        v = Fh[f].to_numpy()
        m = np.isfinite(v) & (v != 0)
        k = int(((np.sign(v) == s) & m).sum())
        n = int(m.sum())
        rows.append([f, n, k / n if n else np.nan, binomtest(k, n, 0.5).pvalue if n else 1.0])
    order = np.argsort([r[3] for r in rows])
    run, holm = 0.0, {}
    for q, ix in enumerate(order):
        run = max(run, min(1.0, rows[ix][3] * (len(rows) - q)))
        holm[ix] = run
    for ix, r in enumerate(rows):
        L.append(f"   {r[0]:<10}{r[1]:>4}{r[2] * 100:>9.0f}%{r[3]:>8.3f}{holm[ix]:>7.3f}")
    hv = Fh["y"].to_numpy() * s
    L.append(f"   his next-60-min move (NQ log, his way): mean {np.nanmean(hv) * 1e4:+.1f} bp, his way {np.nanmean(hv[np.isfinite(hv)] > 0) * 100:.0f}% "
             f"(n {np.isfinite(hv).sum()})")
    # D: the model (trained on every year before 2026) at his clicks
    tr = (F.year < 2026).to_numpy() & X.notna().all(axis=1).to_numpy()
    mu, sd = X[tr].mean(), X[tr].std()
    mdl = LogisticRegression(C=0.1, max_iter=500).fit(((X[tr] - mu) / sd).to_numpy(), up[tr])
    okh = Fh[feats].notna().all(axis=1).to_numpy()
    ph = mdl.predict_proba(((Fh.loc[okh, feats] - mu) / sd).to_numpy())[:, 1]
    agree = (np.sign(ph - 0.5) == s[okh])
    kk = int(agree.sum())
    strong = np.abs(ph - 0.5) >= np.quantile(np.abs(P - 0.5), 0.8)
    L += ["", f"D. THE MODEL (trained on 2010-2025) AT HIS CLICKS: agrees with his side {kk} of {okh.sum()} "
          f"({kk / okh.sum() * 100:.0f}%, p {binomtest(kk, int(okh.sum()), 0.5).pvalue:.3f}); clicks where it is in its most confident 20%: "
          f"{int(strong.sum())}, agreeing {int((agree & strong).sum())}"]
    d1 = not both
    d2 = 0.49 <= roc_auc_score(Yv, P) <= 0.53 and right[top].mean() < 0.54
    d3 = all(not (r[2] > 0.70 and holm[ix] < 0.05) for ix, r in enumerate(rows))
    L += ["", "PREDICTIONS", f"  D1 no feature beyond 53% on both halves -> {'RIGHT' if d1 else 'WRONG'}",
          f"  D2 pooled AUC 0.49-0.53, top 20% under 54% -> {'RIGHT' if d2 else 'WRONG'}",
          f"  D3 no feature over 70% with him at Holm < 0.05 -> {'RIGHT' if d3 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
