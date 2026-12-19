#include "../VehiLinkBox/Secure.h"
#include "../VehiLinkBox/Roads.h"
#include "../VehiLinkBox/DemoRoads.h"
#include <openssl/evp.h>
#include <openssl/ec.h>
#include <openssl/params.h>
#include <openssl/core_names.h>
#include <array>
#include <string>
#include <cassert>
#include <thread>
#include <iostream>
#include <map>
#include <vector>
using namespace secure;
using Frame=std::array<uint8_t,N>;
bool checkSig(const uint8_t *pub,const uint8_t *msg){
 char curve[]="prime256v1";
 OSSL_PARAM pars[]={
  OSSL_PARAM_construct_utf8_string(OSSL_PKEY_PARAM_GROUP_NAME,curve,0),
  OSSL_PARAM_construct_octet_string(OSSL_PKEY_PARAM_PUB_KEY,const_cast<uint8_t*>(pub),65),
  OSSL_PARAM_construct_end()
 };
 EVP_PKEY_CTX *ctx=EVP_PKEY_CTX_new_from_name(nullptr,"EC",nullptr);
 EVP_PKEY *key=nullptr;
 assert(ctx&&EVP_PKEY_fromdata_init(ctx)==1&&EVP_PKEY_fromdata(ctx,&key,EVP_PKEY_PUBLIC_KEY,pars)==1);
 ECDSA_SIG* sig=ECDSA_SIG_new();
 assert(sig&&ECDSA_SIG_set0(sig,BN_bin2bn(msg+32,32,nullptr),BN_bin2bn(msg+64,32,nullptr))==1);
 unsigned char *der=nullptr;int len=i2d_ECDSA_SIG(sig,&der);assert(len>0);
 EVP_MD_CTX *md=EVP_MD_CTX_new();
 assert(md&&EVP_DigestVerifyInit(md,nullptr,EVP_sha256(),nullptr,key)==1);
 bool ok=EVP_DigestVerify(md,der,len,msg,32)==1;
 EVP_MD_CTX_free(md);OPENSSL_free(der);ECDSA_SIG_free(sig);EVP_PKEY_free(key);EVP_PKEY_CTX_free(ctx);return ok;
}
struct Store{
 std::map<uint32_t,uint32_t> v;bool fail=false;
 bool read(uint32_t i,uint32_t& n){n=v[i];return !fail;}
 bool write(uint32_t i,uint32_t n){if(fail)return false;v[i]=n;return true;}
};
void hex(uint8_t* b,size_t n){
 std::string s;std::cin>>s;assert(s.size()==2*n);
 for(size_t i=0;i<n;i++)b[i]=(uint8_t)std::stoul(s.substr(i*2,2),nullptr,16);
}
int main(){
 uint32_t group;std::cin>>group;
 Peer p[21]{};
 for(auto &j:p){unsigned role;std::cin>>j.id>>role;j.role=role;hex(j.key,65);}
 Frame f[29]{};for(auto &b:f)hex(b.data(),N);
 Pose me{1797681600,31,76,0,true};
 Frame generated{};frame(generated.data(),group,p[0].id,1,3,{me.utc,31.001,76,0,true},true);
 assert(!memcmp(generated.data(),f[0].data(),BODY));
 Store db;Gate rx{};assert(rx.begin(db,p,21));
 auto inject=[&](Frame b,int ms=100,bool lora=false,size_t n=N){
  return std::string(rx.ingest(db,checkSig,p,21,group,p[1].id,b.data(),n,lora,ms,ms,me));
 };
 bool loud=false;
 auto bad=f[0];bad[24]^=1;assert(inject(bad)=="signature");
 bad=f[0];bad[77]^=4;assert(inject(bad)=="signature");
 bad=f[0];bad[12]^=1;assert(inject(bad)=="unknown"||inject(bad)=="signature"||inject(bad)=="invalid"||inject(bad)=="role");
 bad=f[0];bad[8]^=1;assert(inject(bad)=="invalid");
 assert(inject(f[0],100,false,14)=="invalid");
 assert(inject(f[0],100,true)=="role");assert(inject(f[28])=="role");
 assert(inject(f[0])=="accepted");assert(rx.top(100,me,loud)==3&&loud);
 assert(rx.top(200,{},loud)==5&&!loud);assert(rx.top(5100,me,loud)==0&&!loud);
 assert(inject(f[0])=="replay");assert(inject(f[21],200)=="rate");
 Gate after{};assert(after.begin(db,p,21));rx=after;
 assert(inject(f[0])=="replay");assert(inject(f[22])=="expired");assert(inject(f[23])=="expired");
 db.fail=true;assert(inject(f[21])=="storage");db.fail=false;
 assert(inject(f[21],1000)=="accepted");
 assert(inject(f[20],1100,true)=="accepted");
 assert(rx.top(6100,me,loud)==0&&!loud);
 for(int i=24;i<=27;++i){
  assert(inject(f[i],(i-22)*6000)=="accepted");assert(rx.top((i-22)*6000,me,loud)==5&&!loud);
 }
 assert(inject(f[1])=="invalid");
 Store d2;Gate off{};assert(off.begin(d2,p,21));
 assert(!strcmp(off.ingest(d2,checkSig,p,21,group,p[1].id,f[0].data(),N,false,10,20,{}),"accepted"));
 assert(off.top(21,{},loud)==5&&!loud);
 assert(!strcmp(off.ingest(d2,checkSig,p,21,group,p[1].id,f[20].data(),N,true,30,31,{}),"accepted"));
 assert(off.top(40,{},loud)==4&&!loud);
 std::cout<<"PASS: P-256 signatures, signed bytes, roles, replay after receiver restart, rate cap, stale/future UTC, storage failure, no fix and geometry.\n";
 const auto &d=demoRoads[0];vl::Fix fix{(d.lat1+d.lat2)/2,(d.lon1+d.lon2)/2,52,78,1,9,20261219,1000,true};
 assert(vl::posted(fix,1000,demoRoads,demoCount)==40);
 assert(!reviewedCount&&vl::posted(fix,1000,roads,roadCount)==0);
 vl::Speed speed;speed.update(fix,1000,demoRoads,demoCount);assert(speed.hits==1);
 fix.at=2000;speed.update(fix,2000,demoRoads,demoCount);assert(speed.hits==2);
 speed.update(fix,4200,demoRoads,demoCount);assert(!speed.over&&!speed.limit);
 std::cout<<"PASS: NH-503 demo warning at 52 / 40, disabled live limit, no alert after stale fix.\n";
 unsigned accepted[20]={},duplicates[20]={};
 std::vector<std::thread> threads;
 for(int j=0;j<20;j++)threads.emplace_back([&,j]{
  Store log;Gate g{};assert(g.begin(log,p,21));
  for(int copy=0;copy<3;copy++)for(int k=0;k<20;k++)if(k!=j){
   const char *r=g.ingest(log,checkSig,p,21,group,p[j].id,f[k].data(),N,false,100+copy*100,100+copy*100,me);
   if(copy==0){assert(!strcmp(r,"accepted"));accepted[j]++;}
   else{assert(!strcmp(r,"replay"));duplicates[j]++;}
  }
  bool a;assert(g.top(450,me,a)==3&&a);assert(g.top(5150,me,a)==0);
 });
 for(auto &t:threads)t.join();
 unsigned sum=0,dup=0;for(int j=0;j<20;j++){sum+=accepted[j];dup+=duplicates[j];}
 assert(sum==380&&dup==760);
 std::cout<<"PASS: 20 concurrent virtual senders and 20 receiver states. 380/380 unique directed deliveries accepted, 760 redundant copies rejected. Ideal fan-out. No RF or latency measured.\n";
}