"""FOLLOW-UP TO THE BLIND TEST (s188): the user - "that does mean something, look deeply" (my confident calls matched him 8 of 13)
and "there must be some indication for him" (where my chart read disagreed, he was right). (2026-12-14)
LOOK (scratch breakdown of the 80 blind calls, recorded in s189): my calls followed the 15 / 60-minute move 78-80% of the time, so 'where I
  disagreed with him' is by construction 'where he went against the 15 / 60-minute move' (his side with m15 24%, m60 29% there) - a
  tautology, not a clue. My 8 confident matches were the pictures where everything pointed one way (30 s, 15 min, 60 min, 4h).
THE HYPOTHESIS that came out of it: 'when all four timeframes agree, he goes with them'. Tested here on clicks NOT in the blind test.
RESULT (2026-12-14): it does not hold. All four aligned: the blind 40 - with it 7 of 9 (78%); his OTHER 21 clicks - 2 of 6 (33%); all
  60 - 9 of 15 (60%, p 0.61). 3+ of 4 aligned: 61% -> 40% -> 53%. As a rule at the skipped moments of his sittings: 53.7% / 52.6% of
  races. The 8 of 13 was the pictures, not him.
"""
import sys; sys.path.insert(0,"D:/forexbot")
import numpy as np, pandas as pd, MetaTrader5 as mt5
from scipy.stats import binomtest
from backtest.his_blind_test import data_at
from backtest.his_decompose import trades
blind = set(pd.read_csv("D:/forexbot/strategy_analysis/data/blind/key.csv").query("kind=='his'").utc.astype(str))
X=trades(); X["utc"]=pd.to_datetime(X.utc); X=X[(X.utc>="2026-01-01")&(X.utc<"2026-12-11")].sort_values("utc").reset_index(drop=True)
X["inblind"]=X.utc.astype(str).isin(blind)
def read(u):
    d=data_at(mt5,u)
    if d is None: return None
    h4,m1,sec,g,rb=d; c=m1.close.to_numpy(); hc=h4.close.to_numpy()
    if len(c)<55 or len(hc)<7: return None
    sg=np.sign
    r=dict(s30=sg(g[-1]-g[-31]), m15=sg(c[-1]-c[-16]), m60=sg(c[-1]-c[0]), h4tr=sg(hc[-1]-hc[-7]), rb=rb)
    v=[r["s30"],r["m15"],r["m60"],r["h4tr"]]
    r["full"]=v[0] if (0 not in v and len(set(v))==1) else 0
    r["three"]=np.sign(sum(v)) if abs(sum(v))>=2 else 0   # at least 3 of 4 agree
    return r
mt5.initialize()
H=[]
for x in X.itertuples():
    r=read(x.utc)
    if r: H.append(dict(utc=x.utc,s=x.s,inblind=x.inblind,**r))
H=pd.DataFrame(H)
# skipped moments: every 60 s within 20 min of his clicks, >= 60 s away
allu=X.utc.to_numpy(); K=[]
seen=set()
for u in X.utc:
    for k in range(-20,21):
        c=(u+pd.Timedelta(minutes=k)).floor("min")+pd.Timedelta(seconds=int(u.second))
        if c in seen or np.min(np.abs((allu-np.datetime64(c))/np.timedelta64(1,"s")))<60: continue
        seen.add(c); r=read(c)
        if r: K.append(dict(utc=c,**r))
mt5.shutdown()
K=pd.DataFrame(K)
for nm,col in (("ALL FOUR aligned (30 s, 15 min, 60 min, 4h)","full"),("3+ of 4 aligned","three")):
    print(f"\n== {nm}")
    for lab,h in (("the 40 in the blind test",H[H.inblind]),("his OTHER clicks (never seen)",H[~H.inblind]),("all his clicks",H)):
        a=h[h[col]!=0]; w=int((a.s==a[col]).sum())
        print(f"  {lab:<30}: aligned at {len(a)} of {len(h)} clicks; he went WITH it {w}/{len(a)} = {w/max(len(a),1):.0%}  p {binomtest(w,len(a)).pvalue if len(a) else 1:.2f}")
    a=K[(K[col]!=0)&K.rb.notna()]; win=np.where(a[col]>0,a.rb,1-a.rb)
    print(f"  as a RULE at {len(a)} skipped moments of his sittings (follow the alignment): race won {win.mean():.1%}")
    b=K[(K[col]==0)&K.rb.notna()]
    print(f"  (moments not aligned: {len(b)})")
