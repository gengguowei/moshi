#pragma once
#include "weibo.h"
namespace ticker {
// RTC words 64..72 hold SleepState. Use a separate checksum so 1.1.4 can roll back.
static_assert(sizeof(SleepState)<=16*4 && sizeof(Cache)<=48*4,"RTC overlap");
void loadHot(){
  if(!ESP.rtcUserMemoryRead(80,(uint32_t*)&hot,sizeof hot) ||
     hot.check!=crc32(&hot,offsetof(Cache,check)) || hot.title[159])hot={};
}
void updateHot(uint32_t utc){
  if(fresh(utc) && utc-hot.fetched<3540)return;
  char title[160]={};
  if(!fetchFirst(title,sizeof title)){Serial.println("HOT unavailable");return;}
  hot.fetched=utc;
  strcpy(hot.title,title);
  hot.check=crc32(&hot,offsetof(Cache,check));
  Serial.printf("HOT cache=%d\n",ESP.rtcUserMemoryWrite(80,(uint32_t*)&hot,sizeof hot));
}
}
