#define VL_LEGACY_REGRESSION
#include "../VehiLinkBox/Logic.h"
#include <stdio.h>
#include <cassert>
#include <string>
using namespace vl;
int countChecks=0;
#define CHECK(x) do {if(!(x)){printf("FAIL line %d: %s\n",__LINE__,#x);return 1;} ++countChecks;} while(0)
bool feed(Nmea& gps,const char* s,unsigned ms,bool broken=false){
 uint8_t c=0;for(auto p=s;*p;++p)c^=*p;
 char buf[130];snprintf(buf,sizeof buf,"$%s*%02X",s,c^int(broken));return gps.read(buf,ms);
}
int main(){
 Inbox b;uint8_t a[46]{};
 hazard(a,0x12345678,513,1000);
 const uint8_t ref[]={0x34,0x78,0x56,0x34,0x12,1,2,0xe8,3,0,0,50,0,0};
 CHECK(!memcmp(a,ref,14));
 CHECK(!strcmp(b.add(a,14,50,50),"accepted"));CHECK(b.top(51)==3);
 CHECK(!strcmp(b.add(a,14,51,51),"duplicate"));
 a[0]=0x10;a[5]=2;CHECK(!strcmp(b.add(a,14,52,52),"accepted"));CHECK(b.top(53)==1);
 CHECK(b.top(5052)==0);
 a[11]=0;CHECK(!strcmp(b.add(a,14,0,0),"expired"));
 a[11]=50;CHECK(!strcmp(b.add(a,14,0,5000),"expired"));
 CHECK(!strcmp(b.add(a,4,0,0),"invalid"));CHECK(!strcmp(b.add(a,15,0,0),"invalid"));
 a[0]=0x30;CHECK(!strcmp(b.add(a,14,0,0),"invalid"));
 a[0]=0x48;a[13]=2;a[14]=83;a[15]=40;a[11]=100;
 CHECK(!strcmp(b.add(a,16,200,201),"accepted"));CHECK(b.top(202)==4);CHECK(b.top(10200)==0);
 a[0]=0x5c;CHECK(!strcmp(b.add(a,16,200,201),"stats-only"));CHECK(b.top(202)==0);
 hazard(a,41,8,100);CHECK(!strcmp(b.add(a,14,0xfffffffe,2),"accepted"));CHECK(b.top(5000)==0);
 for(int i=1;i<=96;i++){hazard(a,80,i,1);b.add(a,14,1,1);}
 hazard(a,90,99,1);CHECK(!strcmp(b.add(a,14,1,1),"busy"));a[0]=0x10;
 CHECK(!strcmp(b.add(a,14,1,1),"accepted"));CHECK(b.top(2)==1);
 Road roads[]={{0,0,0,.003,40,false,20261201,20270131},{.00005,0,.00005,.003,60,false,20261201,20270131}};
 Nmea gps;Speed speed;
 const char* rmc="GPRMC,010203.00,A,0000.000,N,00000.060,E,025.0,090.0,191226,,,A";
 const char* gga="GPGGA,010203.00,0000.000,N,00000.060,E,1,08,1.2,0,M,0,M,,";
 CHECK(!feed(gps,rmc,1000,true));CHECK(!gps.f.valid);CHECK(!feed(gps,gga,1100));
 CHECK(feed(gps,rmc,1200));CHECK(gps.f.valid&&gps.f.day==20261219);
 CHECK(fabs(gps.f.kph-46.3)<.0001);CHECK(fabs(gps.f.lon-.001)<.00001);
 Fix f=gps.f;
 CHECK(posted(f,1220,roads,0)==0);CHECK(posted(f,1220,roads,1)==40);
 CHECK(posted(f,1220,roads,2)==0);CHECK(posted(f,3400,roads,1)==0);
 speed.update(f,1250,roads,1);CHECK(speed.over&&speed.hits==1);
 f.at=2200;speed.update(f,2200,roads,1);CHECK(speed.over&&speed.hits==2);
 f.kph=40;speed.update(f,2300,roads,1);CHECK(!speed.over&&speed.hits==0);
 f.course=270;CHECK(posted(f,2300,roads,1)==0);
 roads[0].both=true;CHECK(posted(f,2300,roads,1)==40);
 f.course=0;CHECK(posted(f,2300,roads,1)==0);f.course=90;
 f.sats=4;CHECK(posted(f,2300,roads,1)==0);f.sats=7;
 f.hdop=5;CHECK(posted(f,2300,roads,1)==0);f.hdop=1;
 f.lat=.001;CHECK(posted(f,2300,roads,1)==0);f.lat=0;
 f.lon=.0031;CHECK(posted(f,2300,roads,1)==0);f.lon=.001;
 f.day=20270201;CHECK(posted(f,2300,roads,1)==0);
 CHECK(feed(gps,"GPRMC,010204.00,V,,,,,,,191226,,,N",2300)&&!gps.f.valid);
 Nmea mismatch;
 CHECK(!feed(mismatch,gga,100));
 CHECK(feed(mismatch,"GPRMC,010203.00,A,0000.000,N,00001.060,E,025.0,090.0,191226,,,A",101)&&!mismatch.f.valid);
 CHECK(feed(mismatch,"GPRMC,010204.00,A,0000.000,N,00000.060,E,025.0,090.0,310226,,,A",102)&&!mismatch.f.valid);
 CHECK(!feed(mismatch,"GNGGA,010205.00,0000.000,N,00000.060,E,1,05,1.7,0,M,0,M,,",200));
 CHECK(feed(mismatch,"GNRMC,010205.00,A,0000.000,N,00000.060,E,025.0,090.0,191226,,,A",210)&&fresh(mismatch.f,210));
 CHECK(!fresh(mismatch.f,2410));
 printf("%d C++ checks passed on synthetic inputs. No radio hardware exercised.\n",countChecks);
}
