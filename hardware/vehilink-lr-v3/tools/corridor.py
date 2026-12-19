"""Compile a fail-closed pilot map into a const C++ table. Python 3.11+."""
import csv,datetime as dt,math,sys,tomllib
import xml.etree.ElementTree as ET
from pathlib import Path
root=Path(__file__).resolve().parents[1]
maps=root/'maps'
def distance(x,y):
    return 111195*math.hypot(x[0]-y[0],(x[1]-y[1])*math.cos(math.radians(x[0])))
def project(points,start):
    best=None
    k=math.cos(math.radians(start[0]))
    for i,(a,b) in enumerate(zip(points,points[1:])):
        y,x=b[0]-a[0],(b[1]-a[1])*k
        if not x*x+y*y:continue
        t=max(0,min(1,((start[0]-a[0])*y+(start[1]-a[1])*k*x)/(x*x+y*y)))
        at=(a[0]+t*y,a[1]+t*(b[1]-a[1]))
        row=(distance(at,start),i,at)
        if best is None or row<best:best=row
    if not best or best[0]>20:raise ValueError('Bad start')
    return best[1:]
def lines():
    data=tomllib.loads((maps/'roads.toml').read_text())
    result=[]
    for area,edge in [('village','main'),('village','opp'),('curve','east')]:
        a=data[area];e=a['edges'][edge]
        osm=ET.parse(maps/a['osm'])
        nodes={x.get('id'):(float(x.get('lat')),float(x.get('lon'))) for x in osm.findall('node')}
        way=osm.find("way[@id='%s']"%e['way'])
        points=[nodes[x.get('ref')] for x in way.findall('nd')]
        raw=next((x.get('v') for x in way.findall('tag') if x.get('k')=='maxspeed'),'')
        i,current=project(points,e['start'])
        left=a['length_m'];idx=0
        for b in points[i+1:]:
            d=distance(current,b)
            if d<0.001:continue
            if d>left:b=tuple(x+(y-x)*left/d for x,y in zip(current,b))
            n=math.ceil(distance(current,b)/480)
            for j in range(n):
                t=tuple(x+(y-x)*(j+1)/n for x,y in zip(current,b))
                s=tuple(x+(y-x)*j/n for x,y in zip(current,b))
                if distance(s,t)>=1:
                    idx+=1
                    result.append([area+'-'+edge+'-'+str(idx),*[round(q,7) for q in (*s,*t)],'both' if area=='curve' else 'forward',e['way'],raw])
            left-=min(left,d);current=b
            if left<.01:break
        if left>=1:raise ValueError('Way too short')
    return result
def draft(dst):
    with open(dst,'x',encoding='utf8',newline='') as f:
        w=csv.writer(f);w.writerow('segment lat1 lon1 lat2 lon2 direction osm_way osm_hint_kmh status posted_kmh checked expires evidence reviewer'.split())
        for seg in lines():w.writerow(seg+['unknown','0','','','',''])
def build(src,dst):
    with open(src,encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    original=lines()
    if len(rows)!=len(original):raise ValueError('Keep all segments, including unknown ones.')
    table=[];enabled=0
    for seg,r in zip(original,rows):
        if [r[k] for k in 'segment lat1 lon1 lat2 lon2 direction osm_way osm_hint_kmh'.split()]!=list(map(str,seg)):
            raise ValueError('Geometry mismatch '+seg[0])
        v=int(r['posted_kmh']);lo=hi=0
        if r['status']=='verified':
            if not 10<=v<=130 or not r['evidence'].strip() or not r['reviewer'].strip():raise ValueError('Evidence and reviewer required for '+seg[0])
            a,b=map(dt.date.fromisoformat,(r['checked'],r['expires']))
            if not 0<=(b-a).days<=90:raise ValueError('Review validity exceeds 90 days')
            lo=int(a.strftime('%Y%m%d'));hi=int(b.strftime('%Y%m%d'));enabled+=1
        elif r['status']!='unknown' or v: raise ValueError('Unverified speed '+seg[0])
        table.append('  {'+', '.join(map(str,seg[1:5]))+', %d, %s, %d, %d},'%(v,str(seg[5]=='both').lower(),lo,hi))
    Path(dst).write_text('#pragma once\n#include "Logic.h"\n// (c) OpenStreetMap contributors, ODbL. See maps/NOTICE.md\nstatic const vl::Road roads[]={\n'+'\n'.join(table)+'\n};\nstatic constexpr int roadCount=sizeof(roads)/sizeof(roads[0]);\nstatic constexpr int reviewedCount=%d;\n'%enabled,encoding='utf8')
    print('corridor segments',len(table),'verified',enabled,'unknown',len(table)-enabled)
def demo(dst):
    cells=[]
    for seg in lines():
        if seg[0].startswith("village-"):
            cells.append("  {"+", ".join(map(str,seg[1:5]))+", 40, false, 20261219, 20261219},")
    Path(dst).write_text('#pragma once\n#include "Logic.h"\n// Simulator only. Never pass this table to the live GPS matcher.\nstatic const vl::Road demoRoads[]={\n'+'\n'.join(cells)+'\n};\nconstexpr int demoCount=sizeof(demoRoads)/sizeof(demoRoads[0]);\n',encoding='utf8')
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='demo':demo(sys.argv[2])
    elif len(sys.argv)==3 and sys.argv[1]=='draft':draft(sys.argv[2])
    elif len(sys.argv)==4 and sys.argv[1]=='build':build(*sys.argv[2:])
    else:sys.exit('Use draft maps/review.csv or build maps/review.csv VehiLinkBox/Roads.h')
