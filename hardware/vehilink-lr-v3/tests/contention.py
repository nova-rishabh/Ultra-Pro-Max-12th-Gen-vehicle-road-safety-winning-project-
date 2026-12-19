"""Counterfactual contention experiment, not a measurement or 802.11 implementation.
Run with Python 3.11+. Results are synthetic and seed-reproducible.
"""
import csv,random,statistics,sys
def trial(rng,n,span,profile):
    sched=[]
    for sender in range(n):
        t=rng.uniform(0,span)
        rates={'mixed':(250,1000,250),'original':(250,1000,250),'LR':(250,),'std':(1000,)}[profile]
        t0=t
        for i,rate in enumerate(rates):
            # 96-byte VL3 plus assumed 43-byte unencrypted framing and 0.30 ms preamble
            airtime=.30+(96+43)*8/rate
            sched.append((t,t+airtime,sender))
            if i<2 and profile=='original':t+=airtime+(45 if i==0 else 80)+rng.randint(0,50)
            if i<2 and profile=='mixed':t=t0+(rng.randint(35,185) if i==0 else rng.randint(215,415))
    # Anyone hearing two overlapping copies loses both. All listeners in one domain.
    # No CSMA, hidden-node topology, capture, fading, authentication CPU cost or RF distance.
    sched.sort()
    reached=set();busy_until=-1
    for j,(a,b,k) in enumerate(sched):
        if a>=busy_until and (j+1==len(sched) or b<=sched[j+1][0]):reached.add(k)
        busy_until=max(busy_until,b)
    return len(reached)
def run(seed=9473,reps=1000):
    out=csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(['cars','event_spread_ms','profile','trials','mean_events_with_clean_copy_pct','rounds_all_events_clean_pct','seed'])
    for n in (5,20,50,100):
        for span in (5,1000):
            for mode in ('std','LR','original','mixed'):
                rng=random.Random(seed)
                m=[trial(rng,n,span,mode) for i in range(reps)]
                out.writerow([n,span,mode,reps,round(100*statistics.mean(m)/n,2),round(100*m.count(n)/reps,2),seed])
if __name__=='__main__':run()
