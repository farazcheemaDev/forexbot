import sys, cv2, numpy as np, pandas as pd, MetaTrader5 as mt5
exec(open(__file__.replace("vid_lag2.py", "vid_lag.py")).read().split("base = ")[0])  # S, v, b
V = cv2.VideoCapture("C:/Users/HP/Downloads/WhatsApp Video 2026-12-14 at 9.14.59 PM.mp4"); fps = V.get(cv2.CAP_PROP_FPS)
pos = []
while True:
    ok, f = V.read()
    if not ok: break
    pos.append(V.get(cv2.CAP_PROP_POS_MSEC) / 1000)
pos = np.array(pos)
grid = np.arange(0, len(pos), int(fps / 2))
idx = np.array([grid[np.argmin(np.abs(grid / fps - x))] for x in v])
assert np.max(np.abs(idx / fps - v)) < 0.06, "sample index mismatch"
tp = pos[idx]                                     # actual video time of each price sample
# clean clock ticks (video time, app clock seconds after 21:13:00)
A = [(0.633, 42), (1.683, 43), (2.7, 44), (3.7, 45), (4.733, 46), (5.733, 47), (6.783, 48), (7.783, 49), (8.817, 50), (9.833, 51),
     (10.833, 52), (11.885, 53), (12.902, 54), (13.885, 55),
     (41.437, 82), (42.47, 83), (43.52, 84), (44.503, 85), (45.537, 86), (46.537, 87), (47.57, 88), (48.603, 89), (49.587, 90),
     (52.67, 94), (53.687, 95), (54.687, 96), (55.722, 97)]
segs = [(0.0, 14.3, A[:14]), (41.0, 50.0, A[14:23]), (52.2, 56.2, A[23:])]
clk = np.full(len(tp), np.nan)
for lo, hi, an in segs:
    at, ac = np.array(an).T
    m = (tp >= lo) & (tp <= hi)
    # clock = linear fit within the segment (ticks are ~1 s apart; app clock shows the floor)
    k, c0 = np.polyfit(at, ac, 1)
    clk[m] = k * tp[m] + c0
ok = np.isfinite(clk)
print(f"{ok.sum()} price samples with an exact clock (of {len(v)})")
base = pd.Timestamp("2026-12-14 16:13:00")
mt5.initialize()
tk = mt5.copy_ticks_range("USTECm", pd.Timestamp("2026-12-14 16:13:20", tz="UTC").to_pydatetime(), pd.Timestamp("2026-12-14 16:15:10", tz="UTC").to_pydatetime(), mt5.COPY_TICKS_ALL)
mt5.shutdown()
t = (pd.to_datetime(tk["time_msc"], unit="ms") - base).total_seconds().to_numpy()
eb = tk["bid"].astype(float)
x, bb = clk[ok], b[ok]
res = []
for L in np.round(np.arange(-4, 4.01, 0.1), 2):
    k = np.searchsorted(t, x + L, "right") - 1
    d = bb - eb[k]
    res.append((L, d.std(), np.median(d)))
R = pd.DataFrame(res, columns=["L", "sd", "gap"])
for r in R.itertuples():
    if abs(r.L * 10) % 5 == 0: print(f"  L {r.L:+4.1f} s: sd (app - Exness) {r.sd:4.2f}  gap {r.gap:+.2f}")
bl = R.loc[R.sd.idxmin()]
print(f"BEST L = {bl.L:+.1f} s, sd {bl.sd:.2f}  (L > 0: the app matches Exness LATER = the app is AHEAD of Exness)")
