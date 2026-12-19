#pragma once
#include <stdint.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

namespace vl {
// Shared encoding helpers. Legacy M1 is compiled only by the host regression suite.
constexpr int MAXLEN=46;
inline uint16_t u16(const uint8_t *p){return p[0]|(uint16_t(p[1])<<8);}
inline uint32_t u32(const uint8_t *p){return u16(p)|(uint32_t(u16(p+2))<<16);}
inline void put(uint8_t *p,uint32_t v,int n){for(int i=0;i<n;++i) p[i]=uint8_t(v>>(8*i));}
inline uint8_t priority(int t){return t==1?0:t==2||t==3?1:t==4?2:3;}
#ifdef VL_LEGACY_REGRESSION
inline void hazard(uint8_t *p,uint32_t id,uint16_t seq,uint32_t ms){
 p[0]=0x34; put(p+1,id,4);put(p+5,seq,2);put(p+7,ms,4);put(p+11,50,2);p[13]=0;
}
struct Notice { uint32_t id,at; uint16_t seq,life; uint8_t type; };
struct Inbox {
 Notice a[96]={};
 void clean(uint32_t now){for(auto &v:a) if(v.type && now-v.at>=v.life)v.type=0;}
 const char* add(const uint8_t *p,int n,uint32_t at,uint32_t now){
  if(n<14||n>MAXLEN||n!=14+p[13])return "invalid";
  uint8_t t=p[0]>>4;
  if(t<1||t>5||(p[0]&15)!=(priority(t)<<2))return "invalid";
  uint16_t ds=u16(p+11);
  if(!ds||now-at>=100U*ds)return "expired";
  if(ds>100)return "ttl-rejected";
  if(t==5)return "stats-only";
  // M1 sender clocks are independent. TTL starts at local reception. Never forward.
  clean(now);
  uint32_t id=u32(p+1);uint16_t seq=u16(p+5);
  Notice *freeSlot=nullptr,*worst=nullptr;
  for(auto &v:a){
   if(!v.type){freeSlot=&v;continue;}
   if(v.id==id&&v.seq==seq)return "duplicate";
   if(!worst||priority(v.type)>priority(worst->type))worst=&v;
  }
  if(!freeSlot){
   if(priority(t)>=priority(worst->type))return "busy";
   freeSlot=worst;
  }
  *freeSlot={id,at,seq,uint16_t(ds*100),t};return "accepted";
 }
 uint8_t top(uint32_t now){
  clean(now);uint8_t t=0;
  for(auto &v:a)if(v.type&&(!t||priority(v.type)<priority(t)))t=v.type;
  return t;
 }
};

#endif
struct Fix { double lat,lon,kph,course,hdop; int sats; uint32_t day,at; bool valid; };
struct Road {double lat1,lon1,lat2,lon2; int limit; bool both; uint32_t start,end; };
inline bool fresh(const Fix& f,uint32_t now){return f.valid&&now-f.at<2200U&&f.sats>=5&&f.hdop>0&&f.hdop<=2.5&&f.kph>=0&&f.kph<=250;}
// Short line segments only. Deliberately reject competing limits and unknown roads.
inline int posted(const Fix& f,uint32_t now,const Road *road,int count){
 if(!fresh(f,now)||f.kph<8||f.course<0||f.course>=360)return 0;
 constexpr double rad=0.017453292519943295;
 double scale=111195*cos(f.lat*rad);int limit=0;
 for(int i=0;i<count;++i){
  const auto &r=road[i];
  double x=(f.lon-r.lon1)*scale,y=(f.lat-r.lat1)*111195;
  double dx=(r.lon2-r.lon1)*scale,dy=(r.lat2-r.lat1)*111195;
  double l2=dx*dx+dy*dy;
  if(l2<1)continue;
  double t=(x*dx+y*dy)/l2;
  if(t<0||t>1)continue;
  double ex=x-t*dx,ey=y-t*dy;
  if(ex*ex+ey*ey>12*12)continue;
  double along=(dx*sin(f.course*rad)+dy*cos(f.course*rad))/sqrt(l2);
  if((r.both?fabs(along):along)<0.866025403784)continue;
  if(!r.limit||f.day<r.start||f.day>r.end||(limit&&limit!=r.limit))return 0;
  limit=r.limit;
 }
 return limit;
}
struct Speed {
 int limit=0,hits=0;bool over=false;
 uint32_t last=0;
 void clear(){limit=0;hits=0;over=false;}
 void update(const Fix& f,uint32_t now,const Road* roads,int count){
  int v=posted(f,now,roads,count);
  if(!v){clear();return;}
  if(limit!=v||now-last>=2200U)clear();
  limit=v;last=now;
  over=f.kph>v;
  hits=over?(hits<2?hits+1:2):0;
 }
};

inline int hexval(char c){return c>='0'&&c<='9'?c-'0':c>='A'&&c<='F'?c-'A'+10:c>='a'&&c<='f'?c-'a'+10:-1;}
inline bool num(const char *s,double &v){
 if(!*s)return false;
 char *end=nullptr;v=strtod(s,&end);return end!=s&&!*end&&isfinite(v);
}
inline bool coord(const char *s,const char *d,bool lat,double& out){
 double z;
 if(!num(s,z)||z<0||!d[0]||d[1]||!strchr(lat?"NS":"EW",d[0]))return false;
 double deg=floor(z/100),m=z-deg*100;
 if(m>=60)return false;
 out=deg+m/60;if(out>(lat?90:180))return false;
 if(*d=='S'||*d=='W')out=-out;
 return true;
}
inline int digits(const char *s,int n){
 int x=0; for(int i=0;i<n;++i){if(s[i]<'0'||s[i]>'9')return -1;x=10*x+s[i]-'0';}return x;
}
// Checksum-protected paired GGA + RMC from one receiver. Input is mutated.
struct Nmea{
 Fix f{},rm{}; int gtime=-1,rtime=-1,used=-1,sat=0;double dilution=0,glat=0,glon=0;uint32_t ga=0;
 bool bad(){gtime=rtime=-1;f.valid=false;return true;}
 bool read(char *line,uint32_t ms){
  if(*line!='$')return false;
  char *star=strchr(line,'*'); if(!star||strlen(star)!=3)return false;
  uint8_t sum=0;for(char *i=line+1;i<star;++i)sum^=*i;
  if(hexval(star[1])!=(sum>>4)||hexval(star[2])!=(sum&15))return false;
  *star=0;char *v[24]={line+1};int n=1;
  for(char *i=line+1;*i&&n<24;++i)if(*i==','){*i=0;v[n++]=i+1;}
  if(n<2||strlen(v[0])!=5)return false;
  bool g=!strcmp(v[0]+2,"GGA"),r=!strcmp(v[0]+2,"RMC");
  if(!g&&!r)return false;
  int tm=digits(v[1],6); if(tm<0||tm/10000>=24||tm/100%100>=60||tm%100>=60)return bad();
  if(g){
   double q,s;
   if(n<9||!coord(v[2],v[3],true,glat)||!coord(v[4],v[5],false,glon)||!num(v[6],q)||(q!=1&&q!=2)||!num(v[7],s)||s<0||s>99||!num(v[8],dilution))return bad();
   sat=int(s);ga=ms;gtime=tm;
  }else{
   double kn;
   if(n<10||strcmp(v[2],"A")||!coord(v[3],v[4],true,rm.lat)||!coord(v[5],v[6],false,rm.lon)||
      !num(v[7],kn)||kn<0||strlen(v[9])!=6||digits(v[9],6)<0)return bad();
   if(!num(v[8],rm.course))rm.course=-1;
   int d=digits(v[9],2),m=digits(v[9]+2,2),y=digits(v[9]+4,2);
   const int monthLength[]={0,31,28,31,30,31,30,31,31,30,31,30,31};
   if(d<1||m<1||m>12||d>monthLength[m]+(m==2&&y%4==0))return bad();
   rm.day=(2000+y)*10000+m*100+d;rm.at=ms;rm.kph=1.852*kn;rtime=tm;
  }
  if(gtime!=rtime||tm==used||ms-ga>=1200U||ms-rm.at>=1200U)return false;
  // Compare the two representations of the same instant before map matching.
  if(fabs(glat-rm.lat)>0.00005||fabs(glon-rm.lon)>0.00005)return bad();
  f=rm;f.sats=sat;f.hdop=dilution;f.valid=true;used=tm;gtime=rtime=-1;
  return true;
 }
};
}
