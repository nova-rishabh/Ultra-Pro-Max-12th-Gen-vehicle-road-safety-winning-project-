#pragma once
#include <Arduino.h>
#include <SPI.h>
#include <initializer_list>
// Raw SX1262 receive-only interface for Waveshare Core1262-HF, using Semtech DS.SX1261-2.
// No PA setup, TX command, LoRaWAN, gateway or forwarding. Verify module revision on bench.
class Receive866 {
 static constexpr uint8_t CS=26, IRQ=33, RST=32, BUSY=27, RXEN=13, TXEN=14;
 bool ready(){
  uint32_t start=millis();
  while(digitalRead(BUSY)){if(millis()-start>40)return false;delay(1);}
  return true;
 }
 bool cmd(std::initializer_list<uint8_t> bytes,uint8_t *out=nullptr,int n=0){
  if(!ready())return false;
  SPI.beginTransaction(SPISettings(2000000,MSBFIRST,SPI_MODE0));
  digitalWrite(CS,LOW);
  for(auto x:bytes)SPI.transfer(x);
  for(int i=0;i<n;++i)out[i]=SPI.transfer(0);
  digitalWrite(CS,HIGH);SPI.endTransaction();
  delayMicroseconds(2);return ready();
 }
 public:
 bool ok=false;
 bool begin(){
  pinMode(IRQ,INPUT);pinMode(BUSY,INPUT);pinMode(RST,OUTPUT);
  pinMode(CS,OUTPUT);digitalWrite(CS,HIGH);
  // These levels follow the Core1262-868M wiki for RX. Check actual RF switch wiring.
  pinMode(RXEN,OUTPUT);digitalWrite(RXEN,LOW);
  pinMode(TXEN,OUTPUT);digitalWrite(TXEN,HIGH);
  SPI.begin(18,19,23,CS);
  digitalWrite(RST,LOW);delay(2);digitalWrite(RST,HIGH);delay(15);
  uint8_t verify[2]={};
  ok=cmd({0x80,0}) &&                         // standby RC
     cmd({0x97,0x02,0x00,0x01,0x40}) &&        // DIO3, 1.8 V TCXO, 5 ms
     cmd({0x89,0x7f}) && cmd({0x98,0xd7,0xdb}) &&  // calibrate 863-870 MHz
     cmd({0x8a,1}) && cmd({0x86,0x36,0x20,0,0}) && // LoRa, 866 MHz
     cmd({0x8f,0,0}) && cmd({0x8b,7,4,1,0}) && // SF7, 125 kHz, CR 4/5, DE off
     cmd({0x8c,0,8,0,255,1,0}) &&              // 8 symbols, explicit, CRC, normal IQ
     cmd({0x0d,0x07,0x40,0x14,0x24}) &&        // private sync, 0x12
     cmd({0x1d,0x07,0x40,0},verify,2)&&verify[0]==0x14&&verify[1]==0x24&&
     cmd({0x08,0,0x62,0,0x62,0,0,0,0}) &&      // DIO1 RX done, header error, CRC error
     cmd({0x02,255,255}) && cmd({0x82,255,255,255});
  if(ok){uint8_t st=0;ok=cmd({0xc0},&st,1)&&((st>>4)&7)==5;}
  return ok;
 }
 int poll(uint8_t *data,int cap){
  if(!ok||!digitalRead(IRQ))return 0;
  uint8_t q[2]={},r[2]={};
  if(!cmd({0x12,0},q,2)||!cmd({0x02,255,255})){ok=false;return -1;}
  if((q[1]&0x60)||!(q[1]&2))return -1;
  if(!cmd({0x13,0},r,2)){ok=false;return -1;}
  if(r[0]>cap||r[0]<14)return -1;
  if(!cmd({0x1e,r[1],0},data,r[0])){ok=false;return -1;}
  return r[0];
 }
};
