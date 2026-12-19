"""Signature fixtures for the C++ test. Keys exist only in memory."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import sys,struct,subprocess,tempfile,os
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.hazmat.primitives import hashes
home=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(home/'tools'))
from provision import ids,public
def run(exe):
    group,roster=ids(20);ids_=list(roster)
    def create(i=0,counter=1,kind=3,utc=1797681600,lat=31.001,lon=76,heading=0,share=True):
        uid=ids_[i]
        prefix=struct.pack('<4sBBHIIIIii',b'VL3!',kind,int(share),heading,group,uid,counter,utc,round(lat*1e5),round(lon*1e5))
        key=roster[uid][0]
        a,b=utils.decode_dss_signature(key.sign(prefix,ec.ECDSA(hashes.SHA256())))
        return prefix+a.to_bytes(32,'big')+b.to_bytes(32,'big')
    start=Barrier(20)
    def one(i):
        start.wait(timeout=15)
        return create(i)
    with ThreadPoolExecutor(max_workers=20) as pool:
        samples=list(pool.map(one,range(20)))
    extras=[create(20,1,4,0,0,0,0,False), create(0,2,3),create(0,3,3,1797681500),
            create(0,4,3,1797681700),create(0,5,3,1797681600,30.999),
            create(0,6,3,1797681600,31.001,76,180),create(0,7,3,1797681600,31.01),
            create(0,8,3,0,0,0,0,False),create(0,9,4)]
    rows=[str(group)]+[f'{i} {r} {public(k).hex()}' for i,(k,r) in roster.items()]+[b.hex() for b in samples+extras]
    result=subprocess.run([str(exe)],input='\n'.join(rows)+'\n',text=True,capture_output=True)
    print(result.stdout,end='')
    if result.returncode:raise RuntimeError(result.stderr)
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/('verify.exe' if os.name=='nt' else 'verify')
        subprocess.run(['g++','-std=c++17','-O2','-Wall','-Wextra',str(home/'tests/verify.cpp'),'-pthread','-lcrypto','-o',str(exe)],check=True)
        run(exe)
