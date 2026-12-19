"""THE CROSS-MARKET HOUR BOOK, REGISTERED - one NASDAQ trade a day from a next-hour model, judged on data it has never seen
(2026-12-05)

Origin: backtest/his_hour_drivers.py (s122). A walk-forward logistic on NQ / S&P / DAX / yen / euro / aussie / gold 30- and 60-minute
moves called NQ's next hour with AUC ~0.55 every year 2021-26. Post hoc (the 2021 split was chosen AFTER looking, and the top-20%
threshold was a quantile of the TEST predictions): one trade a day at the most confident call, +2.71 bp net in 2021-26 (t 2.9),
+1.75 bp gross in 2014-20 (t 1.7). This file freezes the rule and reads it ONCE on two stretches nobody has looked at.

RULES (frozen 2026-12-05, before any of the data below was read; RULES_SHA256 is printed with every run)
  features   exactly his_hour_drivers.features(): NQ30, NQ60, NQday, SPX30/60, SPX-NQ30/60, DAX30/60, DAX-NQ30/60, JPY30/60, EUR30/60,
             AUD30/60, GOLD30/60 (log moves; NASDAQ as of the close of the decision minute, the others as of its start, 5-minute
             staleness -> no decision)
  moments    New York 10:30, 10:45 ... 15:00 on weekdays (15-minute grid), decision at the close of that minute
  model      LogisticRegression(C=0.1) on features standardised with the TRAINING mean / sd; target = NASDAQ up over the next 60 min
  threshold  |p - 0.5| at or above the 80th percentile of the model's own fitted |p - 0.5| on its TRAINING rows (no test quantile)
  trade      the FIRST moment of each day over the threshold; side = sign(p - 0.5); hold 60 minutes; one trade a day
  cost       1.27 bp a trade (the NASDAQ noise study's all-in figure); fill at the decision price (a 1-minute-late fill is reported
             beside it, not judged)

TEST B - BACK IN TIME (never inspected: his_hour_drivers printed AUCs only from 2014)
  train 2014-01-01 .. 2026-09-30 (NQ futures minutes + HistData), test 2010-06 .. 2013-12-31.
  PASS B: mean net > 0 AND t >= 2.0 (per-trade, one trade a day = independent days).
TEST A - FORWARD (unseen: HistData ends 2026-10-01, the NQ minutes 2026-10-29, nothing after was ever scored)
  train 2010-06 .. 2026-09-30 (everything), test 2026-10-01 .. 2026-12-04 on Exness MT5 minutes built from ticks
  (USTECm for NASDAQ, US500m, DE30m, USDJPYm, EURUSDm, AUDUSDm, XAUUSDm; same time conventions as the training series).
  ~45 trades cannot confirm +2.7 bp (se ~6 bp). Registered reading: KILL if the mean net is below +2.71 - 2 se; otherwise 'alive,
  unconfirmed'. Before A is read, a PARITY gate on 2026-01 .. 2026-09 (feature values only, returns not read): every feature's
  correlation between the Exness build and the training build must be >= 0.90, else A is reported as 'data mismatch' and not judged.
VERDICT: a CANDIDATE book only if B passes and A is not killed. Otherwise the lead is dead (the 2021-26 result stays post hoc).

AMENDMENT 2026-12-05 (after the first run; rules unchanged): the first run's parity gate failed (min correlation 0.77) and led to a
DATA BUG in HistData (histdata_1m.dst_gap: from 2019 its stamps are one hour early in the ~4 US/EU daylight-saving gap weeks a year,
a look-ahead in the cross-market features). The parquets were rebuilt; this file was re-run on the corrected data unchanged. The first
run's log is kept as logs/hour_book_registered_first_run.txt. Test B's years (2010-13) are before 2019 and were not affected; only
the training rows changed.

PREDICTIONS (before the first run)
  H1  B passes (net > 0, t >= 2): 25%.
  H2  B's gross mean is positive: 60%.
  H3  A is not killed: 75%.
  H4  The verdict is CANDIDATE: 20%.

RESULT (2026-12-05 00:07 UTC on the corrected data, logs/hour_book_registered.txt; first run 2026-12-04 23:46 UTC kept as
logs/hour_book_registered_first_run.txt) - VERDICT: DEAD
  B (2010-11 .. 2013-12, never inspected): 463 trades, gross +0.67 bp, net -0.60 bp, t -0.43 -> no pass (first run: -2.01 net, t -1.54).
  A (Exness 2026-10-01 .. 12-03, unseen): parity 1.00 on every feature after the fix (0.77-0.90 before it); 27 trades, net -2.22 bp,
    se 9.42 -> not killed, nothing confirmed.
  The decisive finding came from the parity gate: HistData's daylight-saving bug (histdata_1m.dst_gap). With the corrected data,
  his_hour_drivers' own walk-forward falls from AUC 0.524 to 0.512 and the post-hoc '2021-26 +3.98 bp gross a day' to +0.11 bp
  (t 0.1): the s122 lead was mostly a one-hour look-ahead in ~4 weeks a year. H1 wrong, H2 right, H3 right, H4 wrong.

    python -m backtest.hour_book_registered            (needs the MT5 terminal open for A; it fetches the Exness minutes first)
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import backtest.his_hour_drivers as D  # noqa: E402

LOG = ROOT / "logs" / "hour_book_registered.txt"
RULES = {"features": "his_hour_drivers.features", "grid": "NY 10:30-15:00 every 15 min", "model": "logistic C=0.1 standardised",
         "threshold": "train fitted |p-0.5| q0.80", "trade": "first over threshold per day, 60 min", "cost_bp": 1.27,
         "B": {"train": ["2014-01-01", "2026-09-30"], "test": ["2010-06-01", "2013-12-31"], "pass": "net>0 and t>=2"},
         "A": {"train": ["2010-06-01", "2026-09-30"], "test": ["2026-10-01", "2026-12-04"], "kill": "net < 2.71 - 2 se",
               "parity": "corr >= 0.90 per feature on 2026-01..09"},
         "mt5": {"NQ": "USTECm", "SPX": "US500m", "DAX": "DE30m", "JPY": "USDJPYm", "EUR": "EURUSDm", "AUD": "AUDUSDm",
                 "GOLD": "XAUUSDm"}}
RULES_SHA256 = hashlib.sha256(json.dumps(RULES, sort_keys=True).encode()).hexdigest()
COST = 1.27
NANS = np.timedelta64(60, "s")


def frame(nq: pd.Series, hd: dict) -> tuple[pd.DataFrame, list]:
    M = D.moments(nq)
    F = D.features(M, nq, hd)
    F["day"] = M.day.to_numpy()
    F["T"] = M["T"].to_numpy()
    F = F[np.isfinite(F.y) & (F.y != 0)]
    feats = [c for c in F.columns if c not in ("y", "day", "T")]
    F = F[F[feats].notna().all(axis=1)]
    return F, feats


def fit(F: pd.DataFrame, feats):
    from sklearn.linear_model import LogisticRegression
    X = F[feats]
    mu, sd = X.mean(), X.std()
    m = LogisticRegression(C=0.1, max_iter=500).fit(((X - mu) / sd).to_numpy(), (F.y > 0).to_numpy())
    p_tr = m.predict_proba(((X - mu) / sd).to_numpy())[:, 1]
    thr = float(np.quantile(np.abs(p_tr - 0.5), 0.8))
    return m, mu, sd, thr


def trades(F: pd.DataFrame, feats, m, mu, sd, thr, nq: pd.Series) -> pd.DataFrame:
    p = m.predict_proba(((F[feats] - mu) / sd).to_numpy())[:, 1]
    G = F.assign(p=p)
    G = G[np.abs(G.p - 0.5) >= thr].sort_values("T", kind="stable").groupby("day").head(1)
    side = np.sign(G.p - 0.5).to_numpy()
    T = G["T"].to_numpy()
    late = np.log(D.at(nq, T + np.timedelta64(60, "m") + NANS) / D.at(nq, T + NANS))
    return pd.DataFrame({"day": G.day.to_numpy(), "side": side, "gross": side * G.y.to_numpy() * 1e4, "late": side * late * 1e4})


def summary(t: pd.DataFrame, col="gross"):
    x = t[col].dropna() - COST
    n = len(x)
    se = x.std(ddof=1) / np.sqrt(n) if n > 1 else np.nan
    return n, x.mean() + COST, x.mean(), se, x.mean() / se if se and se > 0 else np.nan


def mt5_series():
    from backtest.mt5_1m import fetch, load
    syms = list(RULES["mt5"].values())
    fetch(syms, "2026-01-01", "2026-12-04")
    out = {}
    for k, s in RULES["mt5"].items():
        b = load(s)
        idx = pd.to_datetime(b.t.to_numpy(), unit="ms").values.astype("datetime64[ns]")
        if k != "NQ":
            idx = idx + NANS                       # same convention as load_hd: indexed at the minute's close
        out[k] = pd.Series(b.c.to_numpy(float), index=idx).sort_index()
        out[k] = out[k][~out[k].index.duplicated()]
    return out


def main():
    L = [f"backtest/hour_book_registered.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; RULES_SHA256 {RULES_SHA256}", ""]
    nq = D.load_nq()
    hd = {k: D.load_hd(v[0]) for k, v in D.HD.items()}
    F, feats = frame(nq, hd)
    # ---------- B
    tr = F[(F.day >= "2014-01-01") & (F.day <= "2026-09-30")]
    te = F[(F.day >= "2010-06-01") & (F.day <= "2013-12-31")]
    m, mu, sd, thr = fit(tr, feats)
    tb = trades(te, feats, m, mu, sd, thr, nq)
    n, g, net, se, t = summary(tb)
    nl, gl, netl, sel, tl = summary(tb, "late")
    passB = net > 0 and t >= 2.0
    yearly = tb.assign(y=tb.day.str[:4]).groupby("y").gross.agg(["count", "mean"])
    L += [f"B. BACK IN TIME: trained on {tr.day.nunique()} days 2014-01..2026-09 ({len(tr)} moments), threshold |p-0.5| >= {thr:.4f}",
          f"   tested on {te.day.nunique()} days {te.day.min()} .. {te.day.max()}: {n} trades (days with a call)",
          f"   gross {g:+.2f} bp, net {net:+.2f} bp a trade, se {se:.2f}, t {t:+.2f}, won {np.mean(tb.gross > 0) * 100:.0f}%",
          f"   1-minute-late fill (not judged): gross {gl:+.2f}, net {netl:+.2f}, t {tl:+.2f}",
          "   by year: " + ", ".join(f"{y} {r['count']:.0f} trades {r['mean']:+.1f} bp gross" for y, r in yearly.iterrows()),
          f"   PASS B (net > 0 and t >= 2): {'YES' if passB else 'NO'}", ""]
    # ---------- A
    trA = F[(F.day >= "2010-06-01") & (F.day <= "2026-09-30")]
    mA, muA, sdA, thrA = fit(trA, feats)
    S = mt5_series()
    nqx = S.pop("NQ")
    FX, featsX = frame(nqx, S)
    assert featsX == feats, (featsX, feats)
    # parity on 2026-01..09: same moments, feature values only
    P = F[(F.day >= "2026-01-01") & (F.day <= "2026-09-30")].set_index("T")[feats]
    Q = FX[(FX.day >= "2026-01-01") & (FX.day <= "2026-09-30")].set_index("T")[feats]
    J = P.join(Q, lsuffix="_tr", rsuffix="_x", how="inner")
    cors = {f: float(np.corrcoef(J[f + "_tr"], J[f + "_x"])[0, 1]) for f in feats}
    parity = min(cors.values()) >= 0.90
    L += [f"A. FORWARD: parity 2026-01..09 on {len(J)} shared moments, feature correlation Exness vs training build: "
          f"min {min(cors.values()):.3f} ({min(cors, key=cors.get)}) -> {'OK' if parity else 'DATA MISMATCH'}",
          "   " + ", ".join(f"{k} {v:.2f}" for k, v in cors.items())]
    teA = FX[(FX.day >= "2026-10-01") & (FX.day <= "2026-12-04")]
    ta = trades(teA, feats, mA, muA, sdA, thrA, nqx)
    n, g, net, se, t = summary(ta)
    nl, gl, netl, sel, tl = summary(ta, "late")
    killA = net < 2.71 - 2 * se
    L += [f"   trained on {trA.day.nunique()} days (threshold {thrA:.4f}); tested on {teA.day.nunique()} Exness days "
          f"{teA.day.min()} .. {teA.day.max()}: {n} trades",
          f"   gross {g:+.2f} bp, net {net:+.2f} bp, se {se:.2f}, t {t:+.2f}, won {np.mean(ta.gross > 0) * 100:.0f}%; "
          f"1-minute late: net {netl:+.2f}",
          f"   KILL line {2.71 - 2 * se:+.2f} bp -> {'KILLED' if killA else 'alive, unconfirmed'}"
          + ("" if parity else " (NOT JUDGED: data mismatch)"), ""]
    verdict = "CANDIDATE" if (passB and parity and not killA) else "DEAD"
    L += [f"VERDICT: {verdict}", "", "PREDICTIONS",
          f"  H1 B passes: {'RIGHT' if passB else 'WRONG'} (registered 25%)",
          f"  H2 B gross positive: {'RIGHT' if summary(tb)[1] > 0 else 'WRONG'}",
          f"  H3 A not killed: {'RIGHT' if not killA else 'WRONG'}",
          f"  H4 verdict CANDIDATE: {'RIGHT' if verdict == 'CANDIDATE' else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
