import numpy as np, pandas as pd, MetaTrader5 as mt5
# (video second, CapitalFX bid read from the app's header) - 2026-12-14 recording; app clock = video + 41.0 s after 21:13:00 UTC+5
S = """0.0 26506.50|0.5 26508.50|1.0 26509.00|1.5 26507.50|2.0 26508.00|2.5 26509.25|2.9 26509.00|3.4 26508.25|3.9 26507.75|4.4 26508.25|4.9 26508.25|5.4 26507.50|5.9 26507.25|6.4 26508.75|6.9 26508.25|7.4 26507.75|7.9 26504.75|8.4 26506.50|8.8 26509.00|9.3 26510.75|9.8 26510.50|10.3 26510.75|10.8 26510.50|11.3 26510.00|11.8 26511.25|12.3 26511.25|12.8 26510.75|13.3 26510.00|13.8 26512.25|14.2 26511.75|14.7 26511.25|15.2 26510.25|15.7 26512.00|16.2 26513.25|16.7 26513.00|17.2 26512.75|17.7 26511.50|18.2 26511.25|18.7 26510.50|19.2 26512.00|19.7 26513.50|20.1 26512.25|20.6 26513.25|21.1 26514.25|21.6 26507.00|22.1 26509.25|22.6 26509.00|23.1 26508.50|23.6 26508.50|24.1 26505.75|24.6 26504.00|25.1 26503.50|25.5 26503.50|26.0 26506.75|26.5 26506.25|27.0 26506.75|27.5 26508.50|28.0 26508.25|28.5 26507.75|29.0 26509.00|29.5 26508.75|30.0 26508.50|30.5 26509.00|31.0 26509.25|31.4 26509.00|31.9 26513.25|32.4 26513.00|32.9 26513.50|33.4 26513.25|33.9 26512.75|34.4 26512.00|34.9 26512.25|35.4 26509.00|35.9 26508.75|36.4 26510.25|36.8 26509.25|41.8 26520.00|42.3 26519.50|42.7 26521.00|43.2 26521.25|43.7 26520.00|44.2 26520.00|44.7 26520.25|45.2 26519.00|45.7 26519.00|46.2 26519.50|46.7 26518.00|47.2 26516.50|47.7 26515.50|48.2 26516.00|48.6 26514.75|49.1 26515.50|49.6 26516.25|50.1 26515.00|50.6 26515.00|51.1 26516.25|51.6 26515.75|52.1 26515.25|52.6 26518.25|53.1 26523.50|53.6 26522.50|54.0 26523.50|54.5 26522.75|55.0 26521.50|55.5 26521.25|56.0 26520.50"""
v, b = np.array([[float(x) for x in r.split()] for r in S.split("|")]).T
base = pd.Timestamp("2026-12-14 16:13:00") + pd.Timedelta(seconds=41.0)
ts = np.array([(base + pd.Timedelta(seconds=x)) for x in v])
mt5.initialize()
tk = mt5.copy_ticks_range("USTECm", pd.Timestamp("2026-12-14 16:13:20", tz="UTC").to_pydatetime(), pd.Timestamp("2026-12-14 16:15:10", tz="UTC").to_pydatetime(), mt5.COPY_TICKS_ALL)
mt5.shutdown()
t = (pd.to_datetime(tk["time_msc"], unit="ms") - base).total_seconds().to_numpy()
eb, ea = tk["bid"].astype(float), tk["ask"].astype(float)
print(f"{len(v)} app prices; {len(t)} Exness ticks; Exness spread median {np.median(ea - eb):.2f}")
print("lag L: compare the app's bid at time x with Exness at x + L (negative L = the app shows an OLDER market)")
best = []
for L in np.round(np.arange(-6, 6.01, 0.25), 2):
    k = np.searchsorted(t, v + L, "right") - 1
    d = b - eb[k]
    dc = np.diff(b), np.diff(eb[k])
    best.append((L, d.std(), np.corrcoef(*dc)[0, 1], np.median(d)))
for L, sd, c, m in best:
    if L % 1 == 0 or abs(L) <= 1.5:
        print(f"  L {L:+5.2f} s: sd of (app - Exness) {sd:5.2f}   corr of half-second changes {c:+.2f}   gap {m:+.2f}")
bl = min(best, key=lambda r: r[1])
print(f"BEST L = {bl[0]:+.2f} s (sd {bl[1]:.2f}, gap {bl[3]:+.2f})")
