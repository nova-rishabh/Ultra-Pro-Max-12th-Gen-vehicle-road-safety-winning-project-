#pragma once
#include "Logic.h"
#include <stdio.h>
namespace secure {
constexpr size_t N=96, BODY=32, MAX_PEERS=128;
enum Role:uint8_t {CAR=1,SIGN=2};
struct Peer {uint32_t id;uint8_t role;uint8_t key[65];};
struct Pose {uint32_t utc=0;double lat=0,lon=0,course=0;bool positioned=false;};
inline uint32_t utc(const vl::Fix& f,int time,uint32_t now){
 if(time<0||!vl::fresh(f,now))return 0;
 unsigned year=f.day/10000,mon=(f.day/100)%100,day=f.day%100;
 if(year<2024||year>2099||mon<1||mon>12||day<1||day>31)return 0;
 const unsigned cum[]={0,31,59,90,120,151,181,212,243,273,304,334};
 uint32_t days=0;
 for(unsigned y=1970;y<year;y++)days+=365+(y%4==0);
 days+=cum[mon-1]+(year%4==0&&mon>2)+day-1;
 return days*86400u+uint32_t(time/10000)*3600+(time/100%100)*60+time%100+(now-f.at)/1000;
}
inline Pose locate(const vl::Fix& f,int time,uint32_t now){
 Pose p{};p.utc=utc(f,time,now);
 if(p.utc&&f.kph>=8&&f.course>=0&&f.course<360){
  p.lat=f.lat;p.lon=f.lon;p.course=f.course;p.positioned=true;
 }
 return p;
}
// VL3 uses a fixed canonical byte layout. Integers are little endian.
// Domain/version, kind, flags, heading, group, id, counter, UTC,
// signed lat/lon in E-5 degrees. Signature over first 32 bytes.
// Lifetime is fixed by protocol (5s), not writable by a sender.
inline void frame(uint8_t* p,uint32_t group,uint32_t id,uint32_t seq,uint8_t kind,const Pose& pose,bool share){
 memset(p,0,N);memcpy(p,"VL3!",4);p[4]=kind;
 vl::put(p+8,group,4);vl::put(p+12,id,4);vl::put(p+16,seq,4);vl::put(p+20,pose.utc,4);
 if(share&&pose.positioned&&pose.utc){
  p[5]=1;vl::put(p+6,uint32_t(lround(pose.course))%360,2);
  vl::put(p+24,uint32_t(int32_t(lround(pose.lat*1e5))),4);
  vl::put(p+28,uint32_t(int32_t(lround(pose.lon*1e5))),4);
 }
}
inline bool ahead(const uint8_t* p,const Pose& self){
 if(!self.positioned||!self.utc||!vl::u32(p+20)||p[5]!=1)return false;
 constexpr double r=0.017453292519943295;
 const double d=fabs(self.course-vl::u16(p+6));
 if(d>45&&d<315)return false;
 double north=(int32_t(vl::u32(p+24))/1e5-self.lat)*111195;
 double east=(int32_t(vl::u32(p+28))/1e5-self.lon)*111195*cos(self.lat*r);
 double dist=hypot(north,east);
 double along=east*sin(self.course*r)+north*cos(self.course*r);
 return dist>=10&&dist<=500&&along>=0.70710678*dist;
}
struct Held {
 uint32_t at=0,life=0;uint8_t data[BODY]={};bool timed=false;
 bool active(uint32_t now)const{return life&&now-at<life;}
 bool relevant(const Pose& self,uint32_t now)const{
  uint32_t stamp=vl::u32(data+20);
  return active(now)&&timed&&self.utc&&stamp&&stamp<=self.utc+1&&self.utc<stamp+5&&ahead(data,self);
 }
};
struct Gate {
 uint32_t high[MAX_PEERS]={},last[MAX_PEERS]={};
 bool used[MAX_PEERS]={};
 Held held[12]={};
 bool started=false;
 template<typename Db>
 bool begin(Db& db,const Peer* peers,size_t count){
  started=false;
  if(!count||count>MAX_PEERS)return false;
  for(size_t j=0;j<count;j++){
   if(!peers[j].id||!db.read(peers[j].id,high[j]))return false;
   for(size_t i=0;i<j;i++)if(peers[j].id==peers[i].id)return false;
  }
  return started=true;
 }
 // Low-number kinds have priority. Only a signed, timely and relevant hazard can cause a radio beep.
 uint8_t top(uint32_t now,const Pose& self,bool& audible)const{
  audible=false;uint8_t best=0;
  for(auto &h:held)if(h.active(now)){
   uint8_t k=h.data[4];
   bool ok=h.relevant(self,now);
   if(!ok&&k!=4)k=5; // Generic, no personal implication
   if(!best||k<best){best=k;audible=ok&&k<=3;}
  }
  return best;
 }
 template<typename Db,typename Verify>
 const char* ingest(Db& db,Verify verify,const Peer* peers,size_t count,uint32_t group,uint32_t local,
                    const uint8_t* p,size_t n,bool lora,uint32_t at,uint32_t now,const Pose& self){
  if(!started||!count||count>MAX_PEERS||n!=N||!p||memcmp(p,"VL3!",4)||!group||vl::u32(p+8)!=group)return "invalid";
  const uint32_t id=vl::u32(p+12),ctr=vl::u32(p+16),ts=vl::u32(p+20);
  const uint8_t k=p[4];
  if(!id||id==local||!ctr||k<1||k>4||p[5]>1||vl::u16(p+6)>=360)return "invalid";
  if((p[5]&&(!ts||fabs(double(int32_t(vl::u32(p+24))))>9000000||fabs(double(int32_t(vl::u32(p+28))))>18000000))||
    (!p[5]&&(vl::u16(p+6)||vl::u32(p+24)||vl::u32(p+28))))return "invalid";
  size_t j=0;while(j<count&&peers[j].id!=id)++j;
  if(j==count)return "unknown";
  if((lora&&(peers[j].role!=SIGN||k!=4))||(!lora&&(peers[j].role!=CAR||k==4)))return "role";
  if(ctr<=high[j])return "replay";
  if(now-at>=5000)return "expired";
  if(ts&&self.utc&&(ts>self.utc+1||self.utc>=ts+5))return "expired";
  if(used[j]&&now-last[j]<750)return "rate";
  if(!verify(peers[j].key,p))return "signature";
  if(!db.write(id,ctr))return "storage";
  high[j]=ctr;used[j]=true;last[j]=now;
  Held h{};memcpy(h.data,p,BODY);h.at=at;h.timed=ts&&self.utc;
  uint32_t byClock=h.timed&&self.utc>ts?5000-(self.utc-ts)*1000:5000;
  h.life=(byClock<5000-(now-at)?byClock:5000-(now-at))+(now-at);
  int slot=-1;int worst=-1;
  for(int i=0;i<12;i++){
   if(!held[i].active(now)){slot=i;break;}
   int rank=held[i].relevant(self,now)?held[i].data[4]:5;
   if(rank>worst){worst=rank;slot=i;}
  }
  int rank=h.relevant(self,now)?k:5;
  if(held[slot].active(now)&&rank>worst)return "busy";
  held[slot]=h;return "accepted";
 }
};
} // secure
