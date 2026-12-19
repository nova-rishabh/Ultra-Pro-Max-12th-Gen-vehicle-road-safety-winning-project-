// USB-only test fixture. No RF transmission. See README for the LoRa integration point.
#include <Arduino.h>
#include "DeviceAuth.h"
void setup(){
 Serial.begin(115200);
 bool ok=secure::start()&&secure::ownRole==secure::SIGN;
 Serial.println(ok?"SIGN READY / A produces advisory":"NO SIGN KEY");
}
void loop(){
 if(Serial.available()&&Serial.read()=='A'){
  secure::Pose p{};uint8_t b[secure::N];
  if(secure::ownRole==secure::SIGN&&secure::make(b,4,p)){
   Serial.print("SIGN,");
   for(unsigned char x:b)Serial.printf("%02x",unsigned(x));
   Serial.println();
  }else Serial.println("SIGN ERROR");
 }
 delay(3);
}