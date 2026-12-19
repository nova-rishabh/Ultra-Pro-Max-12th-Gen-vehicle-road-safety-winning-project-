"""Offline physical-bench provisioning. Never copy the output to Git or public folders."""
from pathlib import Path
import argparse,secrets,shutil,json,os
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec
def ids(n):
    group=secrets.randbelow(2**32-1)+1
    nodes={}
    for i in range(n+1):
        k=ec.generate_private_key(ec.SECP256R1())
        uid=secrets.randbelow(2**32-1)+1
        while uid in nodes:uid=secrets.randbelow(2**32-1)+1
        nodes[uid]=(k,2 if i==n else 1)
    return group,nodes
def public(k):
    return k.public_key().public_bytes(ser.Encoding.X962,ser.PublicFormat.UncompressedPoint)
def array(b):return '{'+','.join(str(x) for x in b)+'}'
def header(group,nodes,uid,share):
    k,role=nodes[uid]
    peers=',\n'.join('  {%du,%d,%s}'%(i,r,array(public(key))) for i,(key,r) in nodes.items())
    return '''#pragma once
#include "Secure.h"
// Private test credential. Keep this entire folder and its binaries local.
namespace secure {
constexpr uint32_t ownId=%du,groupId=%du;
constexpr uint8_t ownRole=%d;
constexpr bool sharePosition=%s;
static const uint8_t ownSecret[32]=%s;
static const Peer peers[]={
%s
};
constexpr size_t peerCount=sizeof(peers)/sizeof(peers[0]);
}
'''%(uid,group,role,'true' if share else 'false',array(k.private_numbers().private_value.to_bytes(32,'big')),peers)
def generate(dest,n,share):
    dest=dest.resolve()
    if not 2<=n<=127:raise ValueError('2 to 127 cars plus one sign')
    src=Path(__file__).resolve().parents[1]
    if src==dest or src in dest.parents:raise ValueError('Use a private local folder outside this kit')
    dest.mkdir(mode=0o700,parents=True,exist_ok=False)
    (dest/'.gitignore').write_text('*\n')
    g,nodes=ids(n);registry={}
    for i,uid in enumerate(nodes):
        sign=nodes[uid][1]==2
        name='RoadsideDemo' if sign else 'VehiLinkBox'
        parent=dest/('sign' if sign else 'car-%03d'%(i+1))
        d=parent/name
        d.mkdir(parents=True)
        for f in (src/'VehiLinkBox').iterdir():
            if f.name=='Identity.h' or f.suffix not in ('.h','.ino'):continue
            if sign and f.name not in ('Logic.h','DeviceAuth.h','Secure.h'):continue
            shutil.copyfile(f,d/f.name)
        if sign:shutil.copyfile(src/'tools/RoadsideDemo.ino',d/'RoadsideDemo.ino')
        h=d/'Identity.h'
        h.write_text(header(g,nodes,uid,share and not sign),encoding='ascii')
        os.chmod(h,0o600)
        registry[parent.name]=f'{uid:08x}'
    (dest/'registry.json').write_text(json.dumps(registry,indent=2))
    print('Created isolated test sketches for',n,'cars and one USB sign fixture. Never share the generated folders.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('destination',type=Path);p.add_argument('--cars',type=int,default=3)
    p.add_argument('--include-position',action='store_true',help='Broadcast approximate position and heading with manual events when a good fix is available')
    a=p.parse_args();generate(a.destination,a.cars,a.include_position)
