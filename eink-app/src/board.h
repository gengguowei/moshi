#pragma once
#include <Arduino.h>
#include <Wire.h>
#include <user_interface.h>
#include "eink_stock.h"
#include "clock_layout.h"
namespace hw = eink_stock;
#if defined(MOSHI_P0) || defined(MOSHI_P1)
// The 15 KB screen buffer and TLS handshake never need to coexist.
static uint8_t *frame=nullptr;
static void allocateFrame(){
  frame=(uint8_t*)malloc(hw::bytes_per_plane);
  if(!frame){Serial.println("frame allocation failed");ESP.deepSleep(60000000);while(true)delay(100);}
}
#else
static uint8_t frame[hw::bytes_per_plane];
#endif
static bool sensorOK;
static float tempC,humidity,volts;
uint8_t crc8(const uint8_t *p){
  uint8_t c=0xff;
  for(int i=0;i<2;i++){
    c^=p[i];
    for(int k=0;k<8;k++) c=(c&0x80)?(c<<1)^0x31:c<<1;
  }
  return c;
}
void releaseBus(){
  digitalWrite(hw::cs,HIGH);
  pinMode(hw::dc,INPUT_PULLUP);
  pinMode(hw::sck,INPUT);
  pinMode(hw::mosi,INPUT);
  // ESP8266 Wire pulls low by enabling output, without changing the latch.
  // Clear the SPI sleep command's final 1 only after both outputs are disabled.
  digitalWrite(hw::sda,LOW);
  digitalWrite(hw::scl,LOW);
}
bool measure(){
  Wire.begin(hw::sda,hw::scl);
  Wire.setClock(100000);
  Wire.setClockStretchLimit(25000);
  // Single shot only, not periodic mode. Stop a previous periodic session on warm reset.
  for(uint16_t cmd : {0x3093,0x2400}){
    Wire.beginTransmission(hw::sensor_addr);
    Wire.write(uint8_t(cmd>>8)); Wire.write(uint8_t(cmd));
    uint8_t status=Wire.endTransmission();
    if(cmd==0x2400 && status){Serial.printf("SHT I2C error %u at 0x44\n",status);return false;}
    delay(cmd==0x2400?25:3);
  }
  if(Wire.requestFrom(uint8_t(hw::sensor_addr),uint8_t(6))!=6){Serial.println("SHT short read");return false;}
  uint8_t d[6];for(auto &x:d)x=Wire.read();
  if(crc8(d)!=d[2] || crc8(d+3)!=d[5]){ Serial.println("SHT CRC error");return false; }
  tempC=-45+175.0f*((d[0]<<8)|d[1])/65535;
  humidity=100.0f*((d[3]<<8)|d[4])/65535;
  Serial.printf("SHT CRC OK: %.1f C  %.1f %%RH\n",tempC,humidity);
  return true;
}
void sample(){
  releaseBus();
  pinMode(hw::sense_enable,OUTPUT);digitalWrite(hw::sense_enable,HIGH);delay(2);
  // Capture the stock 2 ms ADC window before switching the bus over to I2C.
  uint32_t sum=0;
  for(int n=0;n<20;n++)sum+=analogRead(A0);
  delay(25);
  sensorOK=measure();
  releaseBus();
  digitalWrite(hw::sense_enable,LOW);pinMode(hw::sense_enable,INPUT);
  volts=sum*5.537f/(1024*20);
  Serial.printf("ADC avg=%.1f  ",sum/20.0f);
  if(volts<2 || volts>4.6)Serial.println("battery reading unavailable");
  else Serial.printf("battery estimate=%.2f V (uncalibrated)\n",volts);
}
namespace panel {
void shift(uint8_t v){
  for(uint8_t m=128;m;m>>=1){
    digitalWrite(hw::mosi,(v&m)?HIGH:LOW);
    digitalWrite(hw::sck,HIGH);digitalWrite(hw::sck,LOW);
  }
}
void send(uint8_t cmd,const uint8_t *p=nullptr,size_t n=0){
  digitalWrite(hw::dc,LOW); digitalWrite(hw::cs,LOW);shift(cmd);
  digitalWrite(hw::cs,HIGH); digitalWrite(hw::dc,HIGH);
  if(n){delayMicroseconds(3);digitalWrite(hw::cs,LOW);while(n--)shift(*p++);digitalWrite(hw::cs,HIGH);}
}
void one(uint8_t cmd,uint8_t v){send(cmd,&v,1);}
bool waitIdle(uint32_t timeout,bool expectPulse){
  uint32_t start=millis();bool seen=false;
  do {
    if(digitalRead(hw::busy))seen=true;
    else if(!expectPulse||seen){Serial.printf("EPD idle after %lu ms\n",millis()-start);return true;}
    delay(1);
  }while(millis()-start<(seen?timeout:250));
  Serial.println(seen?"EPD BUSY stuck high":"EPD no BUSY pulse");return false;
}
void writeWindow(bool part){
  // Entry mode 01: X byte address increases, Y decreases.
  // USB at bottom left: reverse row order only. Logical y equals controller Y.
  uint16_t top=part?clockLayout::lastRow:299, bottom=part?clockLayout::firstRow:0;
  uint8_t x[]={0,49};
  uint8_t y[]={uint8_t(top),uint8_t(top>>8),uint8_t(bottom),uint8_t(bottom>>8)};
  send(0x44,x,2);send(0x45,y,4);one(0x4e,x[0]);send(0x4f,y,2);
  send(0x24);
  digitalWrite(hw::cs,LOW);
  for(int row=299-top;row<=299-bottom;row++){
    for(int col=x[0];col<=x[1];++col)shift(frame[(299-row)*50+col]);
    if(!(row%16))yield();
  }
  digitalWrite(hw::cs,HIGH);
}
bool drive(bool part){
  pinMode(hw::sck,OUTPUT);digitalWrite(hw::sck,LOW);pinMode(hw::mosi,OUTPUT);
  // GPIO0 is also a switch to ground. Release high rather than driving against it.
  pinMode(hw::dc,OUTPUT_OPEN_DRAIN);digitalWrite(hw::dc,HIGH);
  digitalWrite(hw::rst,LOW);delay(5);digitalWrite(hw::rst,HIGH);delay(15);
  if(!waitIdle(4000,false)||!digitalRead(hw::dc))return false;
  for(const auto &r: hw::init)send(r[0],r+2,r[1]);
  if(part)one(0x21,0);
  const uint8_t *lut=part?hw::partial_lut:hw::full_lut;
  send(lut[0],lut+1,70);
  writeWindow(part);
  if(!digitalRead(hw::dc)){Serial.println("EPD DC held low");return false;}
  send(0x20);
  if(!waitIdle(5500,true))return false;
  // Stock 0x40202d45..0x40202d69 rewinds RAM and repeats the frame after
  // activation. Both banks must agree before the next differential refresh.
  writeWindow(part);
  one(0x10,1);
  return true;
}

bool refresh(bool partial){
  uint32_t start=millis();
  while(!digitalRead(hw::dc) || !digitalRead(hw::next_key)){
    if(millis()-start>3000) return false;
    delay(10);
  }
  bool ok=drive(partial);
  releaseBus();
  Serial.printf("PANEL %s %s\n",partial?"partial":"full",ok?"OK":"FAIL");
  return ok;
}
}
void initBoard(){
  pinMode(hw::cs,OUTPUT);digitalWrite(hw::cs,HIGH);
  pinMode(hw::rst,OUTPUT);digitalWrite(hw::rst,HIGH);
  pinMode(hw::busy,INPUT);pinMode(hw::next_key,INPUT_PULLUP);
  releaseBus();
}
