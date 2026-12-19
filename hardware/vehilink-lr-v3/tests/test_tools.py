"""Check the live map, demo isolation and physical bench scorer with artificial logs."""
from pathlib import Path
import csv,contextlib,io,sys,tempfile,json
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
import corridor,field
def check_map(tmp):
    src=tmp/'test.csv';dst=tmp/'test.h'
    corridor.draft(src)
    read=lambda p:p.read_text(encoding='utf8')
    assert read(src)==read(root/'maps/review.csv')
    with contextlib.redirect_stdout(io.StringIO()):
        corridor.build(src,dst)
        assert read(dst)==read(root/'VehiLinkBox/Roads.h')
        corridor.demo(dst)
        assert read(dst)==read(root/'VehiLinkBox/DemoRoads.h')
        assert read(dst).count('40, false, 20261219')==42
        rows=list(csv.DictReader(read(src).splitlines()))
        assert len(rows)==68 and not any(int(r['posted_kmh']) for r in rows)
        def attempt(**changes):
            with open(src,'w',encoding='utf8',newline='') as f:
                w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader()
                w.writerow({**rows[0],**changes});w.writerows(rows[1:])
            try:corridor.build(src,dst)
            except ValueError:return False
            return True
        assert not attempt(posted_kmh='40')
        assert not attempt(direction='both')
        valid=dict(status='verified',posted_kmh='35',checked='2026-12-15',expires='2027-01-15',evidence='FAKE TEST ONLY',reviewer='test')
        for k,v in [('evidence',' '),('reviewer',''),('expires','2027-06-01'),('checked','2027-04-01'),('posted_kmh','0')]:
            assert not attempt(**{**valid,k:v})
        assert attempt(**valid) and 'reviewedCount=1;' in read(dst)
    print('PASS: reproducible headers, 68 disabled segments, 42 demo segments, evidence, direction, reviewer, speed and expiry gates.')
def check_field(tmp):
    ids=['001a','002b','003c']
    logs=[]
    for i,uid in enumerate(ids):
        s=f'EVENT,0,{uid},1,MIX,50\nCOPY,1,{uid},1,0,LR250,queued\n'
        for j,target in enumerate(ids):
            if j!=i and (i,j)!=(0,1):
                s+=f'RX,10,{target},1,1,accepted,NOW,-46\n'*2
            s+=f'RX,30,{target},1,1,accepted,LORA,0\nRX,40,{target},1,1,replay,NOW,-42\n'
        logs.append(s)
    plan=dict(ids=ids,mode='M',rounds=1,senders=3)
    for i,s in enumerate(logs):(tmp/f'box{i+1}.txt').write_text(s)
    (tmp/'plan.json').write_text(json.dumps(plan))
    with contextlib.redirect_stdout(io.StringIO()):r=field.score(tmp)
    assert r['accepted_pairs']==5 and r['planned_pairs']==6 and r['all_other_listeners_pct']==66.67
    r=field.measure(logs,ids,'M',2,3)
    assert r['accepted_pairs']==5 and r['planned_pairs']==12 and r['all_other_listeners_pct']==33.33
    r=field.measure([logs[0], '',f'RX,10,{ids[0]},1,1,accepted,NOW,-46\n'],ids,'M',1,1)
    assert r['accepted_pct']==50 and r['all_other_listeners_pct']==0
    assert field.info('STATUS,key=1,id=abc,profile=MIX')['key']=='1'
    print('PASS: synthetic serial scoring, silent receiver, simultaneous senders, duplicate suppression, missed triggers and exclusion of LoRa.')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        check_map(Path(tmp));check_field(Path(tmp))
