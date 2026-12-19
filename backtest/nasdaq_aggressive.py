"""AN AGGRESSIVE NASDAQ BOOK, PRICED BEFORE IT IS BUILT - the edges that survived, stacked, at 3x / 5x / 8x / 10x (2026-12-05)

The user (2026-12-05): "still finding it hard to believe after all the tests we are unable to make an aggressive forex bot ourself".
Leverage does not create an edge, it multiplies one. The NASDAQ edges still standing after the HistData clock fix:
  NOISE   NASDAQ 'noise area' momentum, intraday, flat by the close, on CME NQ futures (nq_noise.py: +2.27 bp a day, Sharpe ~0.75);
          the VXN gate (trade only when VXN is above its 1-year median; found after looking, nq_noise.py V3 / V4) as a variant;
  FED     long NASDAQ from 24 h before each FOMC statement to 5 min before (pre_fomc_vendor.py: NQ +0.186%, t 2.39; mostly 2020/2022);
  DIP     buy NASDAQ at the close when RSI(2) < 10, out at the first close above the 5-day average, at most 10 days (ndx_capit.py's
          candidate; ^NDX daily closes; charged 1.27bp a round trip and 2.2bp a night of swap - an Exness USTEC long's non-swap-free cost).
Each book's daily return at 1x, then an account that holds NOISE and FED at k x equity and DIP at min(k, d) x equity, compounding daily,
from $300. Reported over 2010-2026 and the holdout (last 40% of sessions): typical / bad / worst $300 after 12 months, CAGR, biggest fall,
worst month, months up, and the share of days the account sat more than 90% under its peak (RUIN, in this repo's sense).
NOT modelled: the 0.05-lot minimum in old prices, margin calls inside a day (the worst day is printed), slippage beyond the cost.

REGISTERED BEFORE THE FIRST RUN (2026-12-05)
  A1  NOISE (gated) + FED at x5, DIP at 1.5x: CAGR +25..+45% and a biggest fall of 40-60% over 2010-2026. (55%)
  A2  At x10 the biggest fall exceeds 80% (the account is effectively ruined at least once). (75%)
  A3  Adding FED and DIP raises the typical year over NOISE alone at the same leverage, on both spans. (60%)
  A4  The best risk-adjusted leverage (highest CAGR whose fall stays under 60%) is x5 or below. (70%)

RESULT (2026-12-05 00:45 UTC, logs/nasdaq_aggressive.txt). Parity: 'x5 NOISE gated' reproduces nq_noise.py V4 exactly ($353 / $313 /
  $220, +23.5%, fall 44%). Books at 1x: NOISE +2.27 bp/day, gated +2.15, FED +0.61 (131 statements), DIP +3.07 (in a trade 21% of days).
  2010-2026, gated NOISE + FED at k, DIP at 1.5x, $300 after 12 months (typical / bad / worst), CAGR, biggest fall, worst month / day:
    x3  $386 / $344 / $245   +32%  fall 33%  -13.5% / -15.3%   68% of months up
    x5  $422 / $350 / $215   +46%  fall 48%  -19.0% / -16.2%   66%
    x8  $463 / $349 / $171   +63%  fall 66%  -27.4% / -24.9%   63%
    x10 $485 / $347 / $145   +71%  fall 76%  -33.6% / -31.1%   62%
  Holdout 2020-04 on (a strong NASDAQ period - flattering): x5 $505 typical, +73%, fall 29%. FED and DIP raise the typical year at
  every leverage on both spans (A3 right); no ruin days at any leverage (90% under the peak); x10's worst DAY is -31%.
  A1 WRONG (x5 CAGR +45.6%, a hair over 45), A2 WRONG (x10 fall 76%, not over 80), A3, A4 right.
  Caveats: the VXN gate and the FED leg were found after looking; FED is mostly 2020 / 2022; DIP charges 2.2bp a night of swap (a
  swap-free account would add to it); all three are long NASDAQ, so this is partly NASDAQ beta at leverage; fills at the decision price;
  the 0.05-lot minimum forces ~x5 on $300 today.

    python -m backtest.nasdaq_aggressive
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backtest.fx_anomalies import yf_daily  # noqa: E402
from backtest.fx_intraday_pub import INSTR, SLIP, TUNE, noise  # noqa: E402
from backtest.nasdaq_regimes import regimes  # noqa: E402
from backtest.noise_book import report  # noqa: E402
import backtest.nq_noise as NN  # noqa: E402
import backtest.pre_fomc_vendor as PF  # noqa: E402
import backtest.his_hour_drivers as D  # noqa: E402

LOG = ROOT / "logs" / "nasdaq_aggressive.txt"
COST = 1.27e-4
SWAP = 2.2e-4
DIP_CAP = 1.5
LEVS = (3, 5, 8, 10)


def rsi(c: pd.Series, n=2) -> pd.Series:
    d = c.diff()
    up, dn = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean(), (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def dip_daily() -> pd.Series:
    """Daily return at 1x of the RSI(2) < 10 dip-buy on ^NDX closes (entry at the signal close, mark-to-market each close)."""
    c = yf_daily("^NDX").Close
    c = c[c.index >= "2009-06-01"]
    r2, sma5 = rsi(c), c.rolling(5).mean()
    pos = np.zeros(len(c))
    held, days = False, 0
    for i in range(1, len(c)):
        if held:
            pos[i] = 1.0
            days += 1
            if c.iloc[i] > sma5.iloc[i] or days >= 10:
                held = False
        elif r2.iloc[i] < 10:
            held, days = True, 0
    ret = c.pct_change().fillna(0.0).to_numpy()
    daily = pos * ret - pos * SWAP
    entries = np.diff(np.r_[0.0, pos]) > 0
    daily = daily - np.r_[entries[1:], False] * COST           # the round-trip cost on the entry day (position starts the day after)
    return pd.Series(daily, index=pd.DatetimeIndex(c.index).normalize())


def account(parts: dict, levs: dict, start=300.0) -> pd.Series:
    r = sum(parts[k] * levs[k] for k in parts)
    eq = start * np.cumprod(np.maximum(1 + r.to_numpy(), 0.0))
    return pd.Series(eq, index=r.index)


def main():
    d = NN.load_nq()
    A, dates, prev, roll = NN.build_sessions(d)
    cost = (INSTR["NASDAQ"][4] + SLIP) / 1e4
    g, _, nt = noise(A, prev)
    idx = pd.DatetimeIndex(dates).normalize()
    base = pd.Series(g - cost * nt, index=idx)
    flags = regimes(dates, A, yf_daily("^VIX").Close, yf_daily("^VIX3M").Close, yf_daily("^VXN").Close)
    f2 = pd.Series(flags["P2 VXN > 1y median"].to_numpy(dtype=float), index=idx)
    ok = f2.notna()
    base, f2 = base[ok], f2[ok]
    gated = base.where(f2 == 1.0, 0.0)
    st = PF.statements()
    nq = D.load_nq()
    nq.index = nq.index + np.timedelta64(60, "s")
    fed = PF.legs(nq, st)
    fed = pd.Series(fed.r.to_numpy() / 100, index=pd.to_datetime(fed.st).dt.tz_localize("UTC").dt.tz_convert("America/New_York")
                    .dt.tz_localize(None).dt.normalize()).groupby(level=0).sum().reindex(base.index).fillna(0.0)
    dip = dip_daily()
    dip = dip.groupby(dip.index).sum().reindex(base.index).fillna(0.0)
    hold = base.index[int(len(base) * TUNE)]
    hdr = (f"   {'book':<40}{'typical':>7}{'bad':>8}{'worst':>8}{'CAGR':>8}{'fall':>7}{'worst mo':>9}{'worst day':>9}{'mo up':>7}"
           f"{'Sharpe':>7}{'ruin days':>10}")
    L = [f"backtest/nasdaq_aggressive.py, {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC; CME NQ sessions {base.index[0]:%Y-%m}.."
         f"{base.index[-1]:%Y-%m} ({len(base)}); $300 start; holdout from {hold:%Y-%m}",
         f"   books at 1x: NOISE {base.mean() * 1e4:+.2f} bp/day, NOISE gated {gated.mean() * 1e4:+.2f}, FED {fed.sum() / len(base) * 1e4:+.2f} "
         f"bp/day ({(fed != 0).sum()} statements), DIP {dip.mean() * 1e4:+.2f} bp/day ({(dip != 0).mean() * 100:.0f}% of days in a trade)", ""]
    res = {}
    for span, m in (("2010-2026", base.index >= base.index[0]), (f"holdout ({hold:%Y-%m} on)", base.index >= hold)):
        L += [span, hdr]
        for k in LEVS:
            for lab, parts, lv in ((f"x{k} NOISE", {"n": base}, {"n": k}),
                                   (f"x{k} NOISE gated", {"n": gated}, {"n": k}),
                                   (f"x{k} NOISE gated + FED", {"n": gated, "f": fed}, {"n": k, "f": k}),
                                   (f"x{k} gated + FED + DIP x{min(k, DIP_CAP):g}", {"n": gated, "f": fed, "d": dip},
                                    {"n": k, "f": k, "d": min(k, DIP_CAP)})):
                eq = account({a: b[m] for a, b in parts.items()}, lv)
                s, typ, sh, dd = report(lab, eq)
                ruin = float(((1 - eq / eq.cummax()) > 0.9).mean())
                res[(span, lab)] = (typ, sh, dd, (eq.iloc[-1] / 300) ** (365.25 / max((eq.index[-1] - eq.index[0]).days, 1)) - 1)
                L.append(s + f"{ruin * 100:>9.1f}%")
            L.append("")
    full = "2010-2026"
    t5 = res[(full, "x5 gated + FED + DIP x1.5")]
    a1 = 0.25 <= t5[3] <= 0.45 and 0.40 <= t5[2] <= 0.60
    a2 = res[(full, "x10 gated + FED + DIP x1.5")][2] > 0.80
    a3 = all(res[(sp, f"x{k} gated + FED + DIP x{min(k, DIP_CAP):g}")][0] > res[(sp, f"x{k} NOISE gated")][0]
             for sp in (full, f"holdout ({hold:%Y-%m} on)") for k in LEVS)
    ok_l = [k for k in LEVS if res[(full, f"x{k} gated + FED + DIP x{min(k, DIP_CAP):g}")][2] < 0.60]
    best = max(ok_l, key=lambda k: res[(full, f"x{k} gated + FED + DIP x{min(k, DIP_CAP):g}")][3]) if ok_l else None
    a4 = best is not None and best <= 5
    L += ["PREDICTIONS",
          f"  A1 x5 combined CAGR 25-45%, fall 40-60% ({t5[3] * 100:+.1f}%, {t5[2] * 100:.0f}%) -> {'RIGHT' if a1 else 'WRONG'}",
          f"  A2 x10 combined fall > 80% ({res[(full, 'x10 gated + FED + DIP x1.5')][2] * 100:.0f}%) -> {'RIGHT' if a2 else 'WRONG'}",
          f"  A3 FED + DIP raise the typical year at every leverage on both spans -> {'RIGHT' if a3 else 'WRONG'}",
          f"  A4 best leverage with fall < 60% is x5 or below (x{best}) -> {'RIGHT' if a4 else 'WRONG'}"]
    txt = "\n".join(L)
    LOG.write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
