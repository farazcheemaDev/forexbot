import sys; sys.path.insert(0, r"D:\forexbot")
import numpy as np, pandas as pd
from backtest.his_clock_check import to_utc
A = r"D:\forexbot\strategy_analysis\data\push_atlas"
x = pd.read_csv(r"D:\forexbot\strategy_analysis\statement_trades.csv", parse_dates=["open_time"])
x = x[x.symbol.str.startswith("NASDAQ")]
rows = pd.DataFrame({"utc": to_utc(x.open_time, 4.0, 5.0), "side": x.side, "px": x.open_price.astype(float), "src": "stmt"})
for f, src in (("his_statement_2026-10_trades.csv", "oct"), ("his_statement_2026-12_account2_trades.csv", "acct2"), ("his_statement_2026-12-09_trades.csv", "dec9")):
    n = pd.read_csv(r"D:\forexbot\strategy_analysis\\" + f); n = n[n.symbol.str.startswith("NASDAQ")]
    rows = pd.concat([rows, pd.DataFrame({"utc": pd.to_datetime(n.open_time, format="%d-%m-%Y %H:%M:%S") - pd.Timedelta(hours=5),
                                          "side": n.side, "px": n.open_px.astype(float), "src": src})])
nt = pd.read_csv(r"D:\forexbot\logs\his_new_trades.csv"); nt = nt[nt.date == "2026-12-14"]
rows = pd.concat([rows, pd.DataFrame({"utc": pd.to_datetime(nt.date + " " + nt.open) - pd.Timedelta(hours=5), "side": nt.side, "px": nt.open_px, "src": "dec14"})])
rows = rows[rows.utc >= "2026-01-01"].drop_duplicates(["utc", "side", "px"]).reset_index(drop=True)
ny = rows.utc.dt.tz_localize("UTC").dt.tz_convert("America/New_York")
rows["day"] = ny.dt.date.astype(str); rows["sec"] = (ny - ny.dt.normalize()).dt.total_seconds() - 4 * 3600
out = []
for r in rows.itertuples():
    try: z = np.load(f"{A}\\{r.day}.npz")
    except FileNotFoundError: continue
    k = int(r.sec)
    if not (0 <= k < len(z["nq_mid"])) or np.isnan(z["nq_mid"][k]): continue
    s = 1 if r.side == "BUY" else -1
    out.append(dict(day=r.day, sec=k, s=s, src=r.src, basis=r.px - z["nq_mid"][k], espr=z["nq_spr"][k],
                    **{f"b{d:+d}": r.px - z["nq_mid"][min(max(k + d, 0), len(z["nq_mid"]) - 1)] for d in (-10, -5, -3, -1, 1, 3, 5, 10)}))
D = pd.DataFrame(out)
D["res"] = D.basis - D.groupby("day").basis.transform("median")
multi = D.groupby("day").s.transform(lambda v: (v > 0).any() and (v < 0).any())
q = D[multi]
print(f"trades {len(D)}, on days with both buys and sells {len(q)} ({q.day.nunique()} days)")
print(f"day-centred basis: BUYS {q.res[q.s>0].mean():+.2f} (n {sum(q.s>0)})  SELLS {q.res[q.s<0].mean():+.2f} (n {sum(q.s<0)})")
print(f"buy minus sell = {q.res[q.s>0].mean()-q.res[q.s<0].mean():+.2f} pts; a fill at ask/bid on his broker's ~4.3-pt spread would give about +4.3")
# paired within day
dd = q.groupby(["day", "s"]).basis.mean().unstack()
diff = (dd[1] - dd[-1]).dropna()
print(f"per-day buy-minus-sell basis: mean {diff.mean():+.2f}, median {diff.median():+.2f}, n days {len(diff)}, t {diff.mean()/diff.std()*np.sqrt(len(diff)):+.2f}")
print(diff.round(2).to_string())
print("Exness spread at his clicks median", D.espr.median())
