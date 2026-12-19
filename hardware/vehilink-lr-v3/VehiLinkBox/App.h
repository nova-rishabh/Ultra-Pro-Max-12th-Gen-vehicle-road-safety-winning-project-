#pragma once
// VehiLink LR bench candidate. Classic ESP32 Dev Module, Arduino ESP32 4.0.0. Authenticated VL3 frames only.
#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <esp_random.h>
#include <Wire.h>
#include <SPI.h>
#include <Adafruit_SSD1306.h>
#include "Logic.h"
#include "Roads.h"
#include "DemoRoads.h"
#include "Receive866.h"
#include "DeviceAuth.h"
namespace box {
constexpr uint8_t BUTTON=4,BUZZ=25,CHANNEL=1;
constexpr uint8_t ANY[]={255,255,255,255,255,255};
struct Packet {uint32_t at;int16_t rssi;uint8_t n,data[secure::N];};
QueueHandle_t queueRx=nullptr;
volatile uint32_t lost=0;
uint32_t id=0,started=0,lastDraw=0,beepAt=0,pressed=0,quietAt=0;
uint32_t seq=0;
bool hasScreen=false,hasNow=false,lr=false,beeping=false,wasDown=false,handled=false;
bool speeding=false,everBeep=false;
uint8_t lastType=0;
char line[110];int used=0;

vl::Nmea gps;
vl::Speed speed;
Receive866 radio;
Adafruit_SSD1306 screen(128,64,&Wire,-1);

void buzz(bool on){digitalWrite(BUZZ,on?HIGH:LOW);}
void onRx(const esp_now_recv_info_t *info,const uint8_t *data,int len){
 if(!queueRx||!data||len!=int(secure::N))return;
 Packet pkt{};pkt.at=millis();
 pkt.rssi=info&&info->rx_ctrl?info->rx_ctrl->rssi:0;
 pkt.n=len;memcpy(pkt.data,data,len);
 if(xQueueSend(queueRx,&pkt,0)!=pdTRUE)lost=lost+1;
}
// One in-flight ESP-NOW send at a time. Switch PHY only after the previous
// callback. Broadcast completion is not evidence of receipt at any other box.
enum class Profile:uint8_t { Mixed,LongOnly,Standard };
Profile profile=Profile::Mixed;
const char* profileName(){
 return profile==Profile::Mixed?"MIX":profile==Profile::LongOnly?"LR250":"STD1M";
}
struct Completion {int code;int rate;};
QueueHandle_t completed=nullptr;
void onTx(const esp_now_send_info_t* info,esp_now_send_status_t status){
 Completion c{int(status),info?int(info->rate):-1};
 if(completed)xQueueSend(completed,&c,0);
}
bool startNow(){
 if(!queueRx||!completed||!WiFi.mode(WIFI_STA))return false;
 WiFi.setAutoReconnect(false);WiFi.disconnect(false,false);
 if(esp_wifi_set_protocol(WIFI_IF_STA,WIFI_PROTOCOL_11B|WIFI_PROTOCOL_11G|WIFI_PROTOCOL_11N|WIFI_PROTOCOL_LR)!=ESP_OK ||
   esp_wifi_set_channel(CHANNEL,WIFI_SECOND_CHAN_NONE)!=ESP_OK ||
   esp_wifi_set_ps(WIFI_PS_NONE)!=ESP_OK || esp_now_init()!=ESP_OK)return false;
 esp_now_peer_info_t p{};memcpy(p.peer_addr,ANY,6);p.channel=CHANNEL;p.ifidx=WIFI_IF_STA;
 return esp_now_add_peer(&p)==ESP_OK && esp_now_register_recv_cb(onRx)==ESP_OK &&
        esp_now_register_send_cb(onTx)==ESP_OK;
}
bool rateOk=false,txFault=false,rateWarning=false;
bool setRate(bool useLR){
 esp_now_rate_config_t cfg{};
 cfg.phymode=useLR?WIFI_PHY_MODE_LR:WIFI_PHY_MODE_11B;
 cfg.rate=useLR?WIFI_PHY_RATE_LORA_250K:WIFI_PHY_RATE_1M_L;
 rateOk=hasNow&&esp_now_set_peer_rate_config(ANY,&cfg)==ESP_OK;
 if(rateOk)lr=useLR;
 else {rateWarning=true;Serial.printf("ERR,rate rejected,%s\n",useLR?"LR250":"STD1M");}
 return rateOk;
}
struct Burst {
 bool active=false,waiting=false,logged=false;
 unsigned step=0,count=0;
 uint8_t bytes[secure::N]={};
 uint32_t created=0,due=0,sent=0;
} burst;
uint32_t lastIssue=0;
bool issued=false;
void selectProfile(Profile p){
 if(burst.active||txFault){Serial.println("ERR,profile unavailable");return;}
 profile=p;rateWarning=false;
 if(setRate(p!=Profile::Standard))Serial.printf("MODE,%s\n",profileName());
 else if(p==Profile::Mixed && setRate(false))Serial.println("MODE,DEGRADED");
}
void sendOne(){
 uint32_t now=millis();
 if(!hasNow||txFault||burst.active||(issued&&now-lastIssue<900)){
  Serial.println("ERR,busy or throttled");return;
 }
 if(!secure::ready||secure::ownRole!=secure::CAR||
   !secure::make(burst.bytes,3,secure::locate(gps.f,gps.used,now))){
  Serial.println("ERR,check identity or storage");return;
 }
 now=millis();seq=secure::nextCounter;issued=true;lastIssue=now;
 Serial.printf("EVENT,%lu,%08lx,%u,%s,50\n",(unsigned long)now,(unsigned long)id,unsigned(seq),profileName());
 burst.active=true;burst.created=burst.due=now;burst.step=0;
 burst.count=profile==Profile::Mixed?3:1;burst.logged=false;
}
void advance(uint32_t now){
 burst.waiting=false;
 if(++burst.step>=burst.count||now-burst.created>=450){
  if(!burst.logged)Serial.printf("TX,%lu,%08lx,%u,1,error\n",(unsigned long)now,(unsigned long)id,unsigned(seq));
  burst.active=false;
  // Restore the requested idle PHY for the next event.
  if(!txFault&&profile==Profile::Mixed&&(!rateOk||!lr))setRate(true);
  return;
 }
 // Keep the first LR attempt immediate. Separate the two retry windows
 // from each other for bursts from multiple cars. Never overlap callbacks.
 burst.due=burst.created+(burst.step==1?35u+(esp_random()%151u):215u+(esp_random()%201u));
 if(int32_t(burst.due-now)<8)burst.due=now+8;
}
void serviceTx(){
 if(!burst.active)return;
 const uint32_t now=millis();
 if(burst.waiting){
  Completion v{};
  if(xQueueReceive(completed,&v,0)==pdTRUE){
   int expected=lr?int(WIFI_PHY_RATE_LORA_250K):int(WIFI_PHY_RATE_1M_L);
   Serial.printf("DONE,%lu,%08lx,%u,%u,%d,%d,%d\n",(unsigned long)now,(unsigned long)id,unsigned(seq),burst.step,v.code,expected,v.rate);
   if(v.rate!=expected){rateWarning=true;Serial.println("WARN,check actual PHY");}
   advance(now);
  }else if(now-burst.sent>700){
   // A late callback must never be mistaken for completion of another frame.
   txFault=true;burst.active=false;burst.waiting=false;
   Serial.println("ERR,TX callback timeout,RX stays active,restart to restore TX");
  }
  return;
 }
 if(now-burst.created>=450){advance(now);return;}
 if(int32_t(now-burst.due)<0)return;
 bool wantLR=profile==Profile::LongOnly||(profile==Profile::Mixed&&burst.step!=1);
 const bool configured=setRate(wantLR);
 const bool queued=configured&&esp_now_send(ANY,burst.bytes,sizeof burst.bytes)==ESP_OK;
 Serial.printf("COPY,%lu,%08lx,%u,%u,%s,%s\n",(unsigned long)now,(unsigned long)id,unsigned(seq),burst.step,
               wantLR?"LR250":"STD1M",queued?"queued":configured?"send-error":"config-error");
 if(!queued){advance(now);return;}
 burst.sent=now;burst.waiting=true;
 if(!burst.logged){
  burst.logged=true;
  Serial.printf("TX,%lu,%08lx,%u,1,queued\n",(unsigned long)now,(unsigned long)id,unsigned(seq));
 }
}
void accept(const char *link,const uint8_t *p,int n,uint32_t at,int signal){
 if(n!=int(secure::N)){Serial.println("DROP,unsigned or wrong length");return;}
 uint32_t now=millis();
 const char* v=secure::receive(p,n,!strcmp(link,"LORA"),at,now,secure::locate(gps.f,gps.used,now));
 Serial.printf("RX,%lu,%08lx,%u,%u,%s,%s,%d\n",(unsigned long)at,
  (unsigned long)vl::u32(p+12),unsigned(vl::u32(p+16)),vl::priority(p[4]),v,link,signal);
}
void readGps(){
 for(int i=0;i<512&&Serial2.available();++i){
  char c=char(Serial2.read());
  if(c=='$')used=0;
  if(c=='\n'){
   line[used]=0;used=0;uint32_t t=millis();
   if(gps.read(line,t))speed.update(gps.f,t,roads,roadCount);
  }else if(c!='\r'&&used<int(sizeof(line))-1)line[used++]=c;
 }
}
bool demo=false;
uint32_t demoAt=0,demoStep=0;

vl::Fix demoFix{};
vl::Speed demoSpeed{};
void ui(uint32_t now){
 if(!vl::fresh(gps.f,now)){speed.clear();gps.f.valid=false;}
 if(demo&&now-demoAt>=10000U){
  demo=false;speeding=false;Serial.println("DEMO,end");
 }
 if(demo&&(now-demoAt)/1000!=demoStep){
  demoStep=(now-demoAt)/1000;
  // Ten one-second samples on the first NH-503 segment. This is a logic test, not a trajectory.
  const auto &d=demoRoads[0];
  demoFix={(d.lat1+d.lat2)/2,(d.lon1+d.lon2)/2,demoStep<2?36.:demoStep<7?52.:38.,78,1,9,20261219,now,true};
  demoSpeed.update(demoFix,now,demoRoads,demoCount);
  Serial.printf("DEMO,NH503,%u,%d,%d\n",unsigned(demoFix.kph),demoSpeed.limit,demoSpeed.over);
 }
 const auto &current=demo?demoFix:gps.f;
 const auto &shown=demo?demoSpeed:speed;
 bool fix=vl::fresh(current,now);
 bool relevant=false;
 uint8_t t=demo?0:secure::gate.top(now,secure::locate(gps.f,gps.used,now),relevant);
 bool urgent=relevant&&t&&t<=3;
 bool chirp=(urgent&&lastType!=t)||(fix&&shown.hits==2&&!speeding);
 if(chirp&&(!everBeep||now-quietAt>=2500||t==1)){
  buzz(true);beeping=everBeep=true;beepAt=quietAt=now;
 }
 if(beeping&&now-beepAt>=130){buzz(false);beeping=false;}
 lastType=t;speeding=fix&&shown.hits>=2;
 if(!hasScreen||now-lastDraw<160)return;
 lastDraw=now;
 screen.clearDisplay();screen.setTextSize(1);screen.setCursor(0,0);
 if(demo)screen.print("DEMO / TEST DATA");
 else{
  screen.print(!secure::ready?"KEY?":!hasNow?"NOW?":txFault?"TX!":(!rateOk||rateWarning)?"RATE?":profile==Profile::Mixed?"MIX":lr?"LR":"STD");
  screen.print(radio.ok?" LORA":" RF?");screen.print(fix?" GPS":" NO FIX");
 }
 screen.setTextSize(2);screen.setCursor(0,16);
 if(urgent)screen.print(t==1?"BEND ALERT":t==2?"FOG ALERT":"HAZARD");
 else if(fix&&shown.over)screen.print("SLOW DOWN");
 else if(t==4)screen.print("CHECK SIGN");
 else if(t==5)screen.print("REPORT ?");
 else if(!fix)screen.print("GPS WAIT");
 else if(!shown.limit)screen.print("LIMIT --");
 else screen.print("VEHILINK");
 screen.setCursor(0,42);
 if(fix){
  screen.print(int(shown.over?ceil(current.kph):round(current.kph)));
  screen.print(" / ");
  if(shown.limit)screen.print(shown.limit);else screen.print("--");
 }else screen.print("-- / --");
 screen.setCursor(94,57);screen.setTextSize(1);screen.print("km/h");screen.display();
}
void begin(){
 Serial.begin(115200);pinMode(BUZZ,OUTPUT);buzz(false);pinMode(BUTTON,INPUT_PULLUP);
 Serial2.setRxBufferSize(1024);Serial2.begin(9600,SERIAL_8N1,16,17);
 Wire.begin(21,22);Wire.beginTransmission(0x3c);
 hasScreen=Wire.endTransmission()==0&&screen.begin(SSD1306_SWITCHCAPVCC,0x3c,true,false);
 if(hasScreen){screen.setTextColor(SSD1306_WHITE);screen.setTextWrap(false);}
 radio.begin();
 queueRx=xQueueCreate(64,sizeof(Packet));completed=xQueueCreate(3,sizeof(Completion));
 id=secure::ownId;secure::start();hasNow=startNow();started=millis();
 Serial.printf("BOOT,%lu,%08lx,oled=%d,now=%d,lora=%d,roads=%d\n",(unsigned long)started,
               (unsigned long)id,hasScreen,hasNow,radio.ok,roadCount);
 Serial.printf("AUTH,%d,peers=%u,reviewed=%d\n",secure::ready,unsigned(secure::peerCount),reviewedCount);
 if(hasNow)selectProfile(Profile::Mixed);
}
void tick(){
 readGps();
 uint8_t data[secure::N];int n=radio.poll(data,sizeof data);
 if(n>0)accept("LORA",data,n,millis(),0);
 if(n<0)Serial.println("ERR,LoRa frame or SPI");
 Packet p;
 for(int i=0;i<2&&queueRx&&xQueueReceive(queueRx,&p,0)==pdTRUE;++i)
  accept("NOW",p.data,p.n,p.at,p.rssi);
 uint32_t now=millis();
 bool down=digitalRead(BUTTON)==LOW;
 if(down&&!wasDown){pressed=now;handled=false;}
 if(down&&!handled&&now-pressed>=75&&now-started>=500){
  if(!demo)sendOne();
  handled=true;
 }
 wasDown=down;
 if(Serial.available()){
  char c=Serial.read();
  if(c=='T'&&!burst.active){
   demo=!demo;demoAt=millis();demoStep=100;demoSpeed.clear();speeding=false;
   Serial.println(demo?"DEMO,start":"DEMO,stop");
  }else if(c=='M')selectProfile(Profile::Mixed);
  else if(c=='L')selectProfile(Profile::LongOnly);
  else if(c=='N')selectProfile(Profile::Standard);
  else if(!demo&&c=='H')sendOne();
  else if(c=='?')Serial.printf("STATUS,now=%d,lr=%d,lora=%d,oled=%d,roads=%d,overflow=%lu,profile=%s,txFault=%d,rateOK=%d,fix=%d,sats=%d,id=%08lx,group=%08lx,key=%d,demo=%d\n",
    hasNow,lr,radio.ok,hasScreen,roadCount,(unsigned long)lost,profileName(),
    txFault,rateOk&&!rateWarning,vl::fresh(gps.f,millis()),gps.f.sats,(unsigned long)id,(unsigned long)secure::groupId,int(secure::ready),int(demo));
 }
 serviceTx();ui(millis());delay(2);
}
} // namespace box