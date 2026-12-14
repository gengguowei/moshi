#pragma once
#include "weibo.h"
#include "p0_ui.h"
void runP0(){
  delay(900); Serial.printf("P0 boot configured=%d\n",active>=0);
  static char title[160]={};
  bool synced=active>=0 && syncClock(false);
  if(!synced && active>=0){delay(1000);synced=syncClock(false);}
  bool ok=synced && fetchFirst(title,sizeof title);
  heapSample("after");
  WiFi.mode(WIFI_OFF);
  allocateFrame();
  sample();
  ui::draw(0,nowUTC(),false,false);
  for(int n:{13,16,14}){
    const char *s=n==14 && ok?title:"春风又绿江南岸·明月何时照我还";
    Serial.printf("P0 n=%d missing=%d text=%s\n",n,footer(s,n),s);
    if(!panel::refresh(false))break;
    delay(1800);
  }
  Serial.printf("P0 DONE fetch=%d\n",ok);
  Serial.flush();
  ESP.deepSleep(0);
}
