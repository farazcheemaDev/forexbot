"""DOES HE TRADE LIVE REMARKS? His 70 clicks against live speech / TV-interview windows (2026-12-16)

THE USER (2026-12-16): "brainstorm ... yes, I want no mistakes". The brainstorm's lead: his edge has the shape of reacting to NEW
information that hits every market at once (the move starts with his click across NQ, ES, the Dow and the mega-caps, s106; it lasts 1-2
minutes; he flips often; on 14 Dec his 9 trades came 14-33 minutes after a Fed official went live on CNBC at 8:30). A live listener
would click inside LIVE windows - speeches, interviews, panels - and most of his clicks would sit in them.
ALREADY DONE (s28, his_calendar.py): 46 statement clicks vs ForexFactory speeches (Jan-Sep): 7 had a USD speech start in the hour before
(4.9 expected at the same clock time on other days; 1.43x, p 0.31). This extends it to all 70 clicks.
EVENTS  Jan-Sep: ForexFactory (strategy_analysis/data/ff_calendar.csv; USD 'Speaks' / 'Testifies' / 'Press Conference', incl. the
        President's unscheduled remarks). Oct-Dec: ForexFactory refused automated and browser access (a Cloudflare check, not bypassed),
        so the TD Economics weekly calendars (Bloomberg-sourced, they list TV appearances such as 'Fed's Musalem Appears on CNBC') for
        the six weeks that hold his Oct-Dec clicks; times are New York local.
WINDOW  a live event STARTED in the 60 minutes before the click (primary, as s28); also 90 minutes.
CONTROL each click against the same New York clock time on every other weekday of the same source period; expected = the sum of the
        per-click control rates; Poisson-binomial z.
DECISION RULE (registered before the run): live remarks can explain his side only if at least HALF of his clicks sit in a live window
        AND the rate is at least 2x the clock control. Below that they can explain at most a minority of his trades.
REGISTERED (2026-12-16)  L1 under a third of his clicks sit in a live window (75%)   L2 the ratio to the clock control under 2 (70%)
RESULT (2026-12-16, logs/his_live_events.txt) - DECISION RULE NOT MET; L1 RIGHT, L2 WRONG by click. By click 17 of 70 (24%) in a live
  window vs 7.4 expected at the same clock time (11%), 2.28x, p < 0.001 - but 9 of the 17 are ONE sitting (14 Dec, Musalem on CNBC).
  Counted by SITTING (38; clicks within 30 min = one sitting, the honest unit): 7 of 38 touch a live window (18%) vs 4.6 expected
  (12%), 1.54x, p 0.22 - no significant excess. 31 of 38 sittings had no live event in the hour before. Live remarks can explain at most
  a minority of his trades. Caveat: Oct-Dec events come only from the TD/Bloomberg weekly list (scheduled Fed / TV appearances; it may
  miss unscheduled remarks); every Oct-Dec click fell in a week it covers.
"""
from __future__ import annotations

import glob
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "his_live_events.txt"
TD_DIR = Path("C:/Users/HP/AppData/Local/Temp/claude/fef2cc426e076a16/7477a05b-323b-46ec-bb60-607f958bd129/scratchpad")
TD_WEEKS = ["2026-10-02", "2026-10-09", "2026-10-30", "2026-11-06", "2026-12-04", "2026-12-11"]
LIVE_RX = r"Fed's|Speaks|Speak |Testif|Remarks|Powell|Warsh|Bessent|Trump|Fireside|Moderated|Keynote|Panel|Appears|Discussion|Conversation"


def td_events():
    rows = []
    for w in TD_WEEKS:
        t = (TD_DIR / f"td_{w}.htm").read_text(encoding="utf-8")
        i = t.find("United States")
        j = t.find("Canada", i)
        seg = re.sub(r"\s+", " ", t[i:j if j > 0 else None])
        for r in re.findall(r"<tr.*?</tr>", seg):
            c = [re.sub(r"<[^>]+>", "", x).replace("&nbsp;", " ").replace("&amp;", "&").strip() for x in re.findall(r"<td.*?</td>", r)]
            if len(c) < 4 or not re.match(r"^[A-Z][a-z]{2} \d{1,2}$", c[0]) or not re.match(r"^\d{1,2}:\d{2}$", c[1]):
                continue
            if re.search(LIVE_RX, c[3]) and "Beige" not in c[3]:
                rows.append(dict(ny=pd.Timestamp(f"{c[0]} 2026 {c[1]}"), name=c[3], week=w))
    E = pd.DataFrame(rows).drop_duplicates(["ny", "name"])
    return E


def ff_events():
    c = pd.read_csv(ROOT / "strategy_analysis" / "data" / "ff_calendar.csv", parse_dates=["utc"], keep_default_na=False)
    c = c[(c.currency == "USD") & c.name.str.contains(r"Speaks|Testifies|Press Conference", regex=True)]
    ny = c.utc.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
    return pd.DataFrame(dict(ny=ny, name=c.name))


def live_at(ev_ny, t, win):
    d = (t - ev_ny).dt.total_seconds() / 60
    return bool(((d >= 0) & (d <= win)).any())


def main():
    from scipy.stats import norm
    from backtest.his_decompose import trades
    out = []
    pr = lambda *a: (print(*a, flush=True), out.append(" ".join(str(x) for x in a)))
    X = trades()
    X["utc"] = pd.to_datetime(X.utc)
    X = X[X.utc >= "2026-01-01"].sort_values("utc").reset_index(drop=True)
    X["ny"] = X.utc.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
    FF, TD = ff_events(), td_events()
    td_days = sorted({(pd.Timestamp(w) + pd.Timedelta(days=k)).normalize() for w in TD_WEEKS for k in range(3, 8)})
    ff_days = list(pd.bdate_range("2026-01-02", "2026-09-30"))
    pr(f"backtest/his_live_events.py - {len(X)} clicks; live events: ForexFactory Jan-Sep {len(FF)} USD speeches; TD Oct-Dec weeks "
       f"{len(TD)} US speaker / TV events")
    for win in (60, 90):
        obs, exp, var, rows = 0, 0.0, 0.0, []
        for x in X.itertuples():
            day = x.ny.normalize()
            if day <= pd.Timestamp("2026-09-30"):
                E, days = FF, ff_days
            elif day in td_days:
                E, days = TD, td_days
            else:
                continue
            hit = live_at(E.ny, pd.Series([x.ny]).iloc[0], win)
            clock = x.ny - day
            rate = np.mean([live_at(E.ny, d + clock, win) for d in days if d != day])
            obs += hit
            exp += rate
            var += rate * (1 - rate)
            names = E[((x.ny - E.ny).dt.total_seconds() / 60).between(0, win)].name.tolist()
            rows.append((x.ny, x.s, hit, rate, names))
        n = len(rows)
        z = (obs - exp) / np.sqrt(var)
        pr(f"\n  WINDOW: a live event started in the {win} min before the click - {obs} of {n} clicks ({obs / n:.0%}); expected at the same "
           f"clock time on other days {exp:.1f} ({exp / n:.0%}); ratio {obs / exp:.2f}, z {z:+.2f}, p {2 * (1 - norm.cdf(abs(z))):.3f}")
        if win == 60:
            pr("  clicks inside a live window:")
            for t, s, hit, rate, names in rows:
                if hit:
                    pr(f"     {t:%Y-%m-%d %H:%M} NY {'BUY ' if s > 0 else 'SELL'}  after: {'; '.join(names)[:110]}")
            o60, e60, n60 = obs, exp, n
    pr("\n  DECISION RULE: >= half of his clicks in a live window AND >= 2x the clock control")
    pr(f"   -> {'MET' if o60 / n60 >= 0.5 and o60 / e60 >= 2 else 'NOT MET'} ({o60 / n60:.0%} of clicks, {o60 / e60:.2f}x)")
    pr("\n  PREDICTIONS")
    pr(f"   L1 under a third in a live window -> {'RIGHT' if o60 / n60 < 1 / 3 else 'WRONG'} ({o60 / n60:.0%})")
    pr(f"   L2 ratio under 2 -> {'RIGHT' if o60 / e60 < 2 else 'WRONG'} ({o60 / e60:.2f})")
    LOG.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
