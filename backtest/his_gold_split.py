import sys, datetime as dt, numpy as np, pandas as pd
sys.path.insert(0, r"D:\forexbot")
from backtest.his_clock_check import to_utc
import MetaTrader5 as mt5
R = r"D:\forexbot\strategy_analysis\\"
x = pd.read_csv(R+"statement_trades.csv", parse_dates=["open_time"])
x = x[x.symbol.str.startswith(("GOLD","SILVER"))]
rows = pd.DataFrame({"sym": x.symbol.str.split().str[0], "side": x.side, "entry": to_utc(x.open_time, 4.0, 5.0)})
for f in ["his_statement_2026-10_trades.csv", "his_statement_2026-12_account2_trades.csv"]:
    n = pd.read_csv(R+f); n = n[n.symbol.str.startswith(("GOLD","SILVER"))]
    t = pd.to_datetime(n.open_time, format="%d-%m-%Y %H:%M:%S")
    rows = pd.concat([rows, pd.DataFrame({"sym": n.symbol.str.split().str[0], "side": n.side, "entry": t - pd.Timedelta(hours=5)})])
rows = rows[rows.entry >= "2026-01-01"].drop_duplicates().reset_index(drop=True)
assert mt5.initialize()
MAP = {"GOLD": "XAUUSDm", "SILVER": "XAGUSDm"}
def ticks(sym, a, b):
    tk = mt5.copy_ticks_range(MAP[sym], dt.datetime.fromtimestamp(a, dt.timezone.utc), dt.datetime.fromtimestamp(b, dt.timezone.utc), mt5.COPY_TICKS_ALL)
    d = pd.DataFrame(tk); d = d[(d.bid > 0) & (d.ask > 0)]
    return d.time_msc.to_numpy()/1000.0, ((d.bid+d.ask)/2).to_numpy()
def race(ts, m, t0, s, X, H=600):
    i = np.searchsorted(ts, t0, "right") - 1
    if i < 0: return np.nan
    p0 = m[i]; j = np.searchsorted(ts, t0 + H)
    u = (m[i+1:j] - p0) * s
    up = np.where(u >= X)[0]; dn = np.where(u <= -X)[0]
    if not len(up) and not len(dn): return np.nan
    return float((up[0] if len(up) else 1e9) < (dn[0] if len(dn) else 1e9))
out = []
for k, r in rows.iterrows():
    e = r.entry.timestamp(); s = 1 if r.side == "BUY" else -1
    ts, m = ticks(r.sym, e - 1500, e + 1500)
    # scale race by local volatility: X = median |90 s move| in the +-25 min window (NASDAQ +-7 ~ 1.0x its own)
    g = np.arange(e - 1200, e + 1200 - 90, 15.0)
    mv = np.abs(np.interp(g + 90, ts, m) - np.interp(g, ts, m)); X = np.median(mv) * 1.0
    his = race(ts, m, e + 2, s, X)
    ctl = [race(ts, m, c, s, X) for c in g if abs(c - e) > 60]
    out.append((r.entry.date(), r.sym, r.side, round(X, 3), his, np.nanmean(ctl)))
mt5.shutdown()
o = pd.DataFrame(out, columns=["day", "sym", "side", "X", "his", "ctl"])
print(o.to_string())
o["burst"] = o.day.astype(str) == "2026-02-02"
print(o.groupby("burst")[["his", "ctl"]].agg(["mean", "count"]))
