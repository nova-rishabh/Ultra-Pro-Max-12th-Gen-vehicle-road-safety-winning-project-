"""Closed bench only. Capture one serial file per device, score against planned transmissions.
Example: python tools/field.py record try1 COM7 COM8 COM9 --rounds 20 --senders all --mode M
Replay:  python tools/field.py score try1
"""
import argparse,contextlib,json,time,threading,concurrent.futures
from pathlib import Path
MODES={'M':'MIX','L':'LR250','N':'STD1M'}
def info(line):
    if not line.startswith('STATUS,'):return {}
    return dict(f.split('=',1) for f in line.split(',')[1:] if '=' in f)
def measure(files,ids,mode,rounds,senders):
    if len(set(ids))!=len(files) or len(ids)!=len(files) or len(files)<2 or not (1<=senders<=len(files)) or rounds<1:
        raise ValueError('Need distinct devices and a valid plan')
    events={}; queued=set(); hits=[set() for _ in files]
    diagnostics=[];issued=[0]*len(files)
    for i,log in enumerate(files):
        for line in log.splitlines():
            row=line.strip().split(',')
            if row[0]=='EVENT' and len(row)==6:
                key=tuple(row[2:4])
                if row[2]!=ids[i] or row[4]!=MODES[mode] or i>=senders or key in events or issued[i]>=rounds:
                    raise ValueError('Unexpected sender, mode, duplicate or extra event')
                events[key]=i;issued[i]+=1
            elif row[0]=='COPY' and len(row)==7 and row[2]==ids[i] and row[6]=='queued':
                queued.add(tuple(row[2:4]))
            elif row[0]=='RX' and len(row)>=7 and row[5:7]==['accepted','NOW']:
                hits[i].add(tuple(row[2:4]))
            elif row[0] in ('WARN','ERR','BOOT') or (row[0]=='COPY' and row[-1]!='queued'):
                diagnostics.append([i+1,line])
            elif row[0]=='STATUS':
                d=info(line)
                if any(d.get(k)!=v for k,v in [('overflow','0'),('txFault','0'),('rateOK','1'),('id',ids[i]),('key','1'),('profile',MODES[mode])]):
                    diagnostics.append([i+1,line])
    planned=senders*rounds
    possible=planned*(len(files)-1)
    each=[sum(k in hits[j] for k,i in events.items() if i!=j) for j in range(len(files))]
    complete=sum(all(k in hits[j] for j in range(len(files)) if i!=j) for k,i in events.items())
    return dict(planned_events=planned,issued_events=len(events),queued_events=len(queued&events.keys()),
                accepted_pairs=sum(each),planned_pairs=possible,accepted_pct=round(sum(each)*100/possible,2),
                all_other_listeners_pct=round(complete*100/planned,2),
                accepted_per_device=each,expected_per_device=[planned-rounds*(i<senders) for i in range(len(files))],
                diagnostics=diagnostics)
def score(folder):
    d=json.loads((folder/'plan.json').read_text())
    logs=[(folder/f'box{i+1}.txt').read_text(encoding='ascii') for i in range(len(d['ids']))]
    r=measure(logs,**d)
    print(json.dumps(r,indent=2))
    return r
def record(a):
    import serial
    n=len(a.ports)
    if n<2 or n>127 or len(set(s.upper() for s in a.ports))!=n or not 1<=a.rounds<=100:
        raise ValueError('Use 2 to 127 distinct ports and 1 to 100 rounds')
    senders=n if a.senders=='all' else 1
    a.folder.mkdir(parents=True,exist_ok=False)
    with contextlib.ExitStack() as stack:
        ports=[stack.enter_context(serial.Serial(p,115200,timeout=.05,write_timeout=.35)) for p in a.ports]
        time.sleep(4)
        for p in ports:
            p.reset_input_buffer()
            p.write(a.mode.encode()+b'?')
        time.sleep(1)
        states=[]
        for p in ports:
            lines=p.read(p.in_waiting).decode('ascii','ignore').splitlines()
            d=next((info(line) for line in reversed(lines) if info(line)),{})
            if not d.get('id') or not d.get('group') or any(d.get(k)!=v for k,v in [
                ('key','1'),('now','1'),('rateOK','1'),('profile',MODES[a.mode]),('txFault','0'),('demo','0')]):
                raise RuntimeError('Check boot, key, mode and firmware on '+p.port)
            states.append(d)
        ids=[d['id'] for d in states]
        if len(set(ids))!=n or len(set(d['group'] for d in states))!=1:
            raise ValueError('Use unique boxes enrolled together')
        plan=dict(ids=ids,mode=a.mode,rounds=a.rounds,senders=senders)
        (a.folder/'plan.json').write_text(json.dumps(plan,indent=2))
        logs=[stack.enter_context((a.folder/f'box{i+1}.txt').open('x',encoding='ascii')) for i in range(n)]
        done=threading.Event()
        def collect(i):
            while not done.is_set() or ports[i].in_waiting:
                b=ports[i].read(max(1,ports[i].in_waiting))
                if b:logs[i].write(b.decode('ascii','ignore'));logs[i].flush()
        def fire(i,b):
            b.wait(timeout=3)
            if ports[i].write(b'H')!=1:raise IOError('Serial write failed')
        with concurrent.futures.ThreadPoolExecutor(n+senders) as pool:
            readers=[pool.submit(collect,i) for i in range(n)]
            try:
                for k in range(a.rounds):
                    b=threading.Barrier(senders)
                    jobs=[pool.submit(fire,i,b) for i in range(senders)]
                    for j in jobs:j.result()
                    time.sleep(1.5)
                time.sleep(4)
                for p in ports:p.write(b'?')
                time.sleep(.8)
            finally:done.set()
            for j in readers:j.result()
    score(a.folder)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(required=True)
    s=sub.add_parser('score');s.add_argument('folder',type=Path);s.set_defaults(run=lambda a:score(a.folder))
    r=sub.add_parser('record');r.add_argument('folder',type=Path);r.add_argument('ports',nargs='+')
    r.add_argument('--mode',choices=MODES,default='M');r.add_argument('--rounds',type=int,default=10)
    r.add_argument('--senders',choices=['first','all'],default='first');r.set_defaults(run=record)
    a=parser.parse_args();a.run(a)
