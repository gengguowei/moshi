#include <Arduino.h>
#include <ESP8266WiFi.h>
#include <coredecls.h>
#include <time.h>
#include "board.h"
#include "store.h"
#include "ui.h"
#include "portal.h"
#ifdef MOSHI_P3
#include "hot_online.h"
#else
#ifdef MOSHI_P1
#include "hot_cache.h"
#endif
#endif

#ifdef MOSHI_P4
#include "cadence.h"
#endif
static bool gotTime=false;
uint32_t nowUTC(){return state.wake?state.wake+millis()/1000:0;}
bool syncClock(bool connected){
  WiFi.mode(WIFI_STA);
  if(!connected && !connectTo(cfg)){Serial.println("STA failed");return false;}
  gotTime=false;
  settimeofday_cb([](bool fromSNTP){if(fromSNTP)gotTime=true;});
  configTime("CST-8","ntp.aliyun.com","ntp.tencent.com","pool.ntp.org");
  uint32_t start=millis();
  while(!gotTime && millis()-start<12500)delay(40);
  time_t stamp=time(nullptr);
  if(!gotTime||stamp<1704067200){Serial.println("NTP failed");return false;}
  state.sync=stamp;state.wake=stamp-millis()/1000;
  Serial.printf("NTP OK UTC=%u\n",state.sync);
  return true;
}
void sleepFor(uint32_t ms){
  if(state.wake)state.wake+=(millis()+ms+500)/1000;
  saveState();
  Serial.printf("SLEEP ms=%u page=%u next=%u\n",ms,state.page,state.wake);
  Serial.flush();
  ESP.deepSleep(uint64_t(ms)*1000,WAKE_RF_DEFAULT);
  while(true)delay(1000);
}
bool pressed(){return !digitalRead(5)||!digitalRead(0);}
// 0 no gesture, 1 next, 2 previous, 3 setup. Never drive DC against a held key.
int gesture(uint32_t timeout){
  uint32_t start=millis();
  while(millis()-start<timeout){
    if(pressed()){
      delay(35);if(!pressed())continue;
      int dir=digitalRead(5)?2:1;
      uint32_t t=millis();
      while(pressed()&&millis()-t<8000)delay(10);
      if(pressed())return 0;
      delay(50);return millis()-t>=1800?3:dir;
    }
    if(Serial.available()){
      int c=toupper(Serial.read());
      if(c=='W')return 3;
      if(c=='N')return 1;
      if(c=='B')return 2;
    }
    delay(10);
  }
  return 0;
}
bool paint(bool partial,bool hint=false){

  uint32_t t=nowUTC();
  if(partial && state.lastClockMode!=clockMode(((t+28800)%86400)/60))partial=false;
  if(!partial && state.page==0 && t)state.lastClockMode=clockMode(((t+28800)%86400)/60);
  if(!partial)sample();
  ui::draw(state.page,t,state.retry!=0,hint);
#ifdef MOSHI_P1
  if(!partial && !state.page)Serial.printf("TICKER slot=%u hint=%d fresh=%d\n",(t/600)%6,hint,ticker::fresh(t));
#ifdef MOSHI_P2
  if(!partial && !state.page){
    time_t local=t+28800;tm lt{};gmtime_r(&local,&lt);
    auto item=ticker::choose(t,lt,state.retry!=0,hint);
    ticker::Layout layout{};
    ticker::layout(layout,item.text);
    Serial.printf("TICKER %s lines=%d clipped=%d\n",item.label,layout.split?2:1,layout.clipped);
  }
#endif
#endif
  Serial.printf("PAGE %u UTC=%u retry=%u\n",state.page,t,state.retry);
  bool ok=panel::refresh(partial);
  state.partials=ok?(partial?state.partials+1:0):99;
  state.day=t?(t+28800)/86400:0;
  return ok;
}
#ifdef MOSHI_P0
#include "p0.h"
#endif
void setup(){
  Serial.begin(115200);delay(120);initBoard();
  WiFi.persistent(false);WiFi.mode(WIFI_OFF);
  loadConfig();
#ifdef MOSHI_P0
  if(!pressed()){runP0();return;}
  allocateFrame();
#endif
  bool valid=restore();
  bool timer=valid&&ESP.getResetInfoPtr()->reason==REASON_DEEP_SLEEP_AWAKE;
#ifdef MOSHI_P1
#ifdef MOSHI_P5
  Serial.printf("\nMOSHI 1.2.0-P5 timer=%d configured=%d page=%u\n",timer,active>=0,state.page);
  if(!timer){
    ticker::pack::Header h{};
    bool ok=ticker::pack::read(0,&h,sizeof h) && ticker::pack::valid(h);
    for(unsigned b=0;ok && b<4;b++)ok=ticker::pack::lookupRow(b,0)!=nullptr;
    Serial.printf("MSHI %08X sample=%d\n",unsigned(h.id),ok);
  }
#elif defined(MOSHI_P4)
  Serial.printf("\nMOSHI 1.2.0-P4 timer=%d configured=%d page=%u\n",timer,active>=0,state.page);
#elif defined(MOSHI_P3)
  Serial.printf("\nMOSHI 1.2.0-P3 timer=%d configured=%d page=%u\n",timer,active>=0,state.page);
#elif defined(MOSHI_P2)
  Serial.printf("\nMOSHI 1.2.0-P2 timer=%d configured=%d page=%u\n",timer,active>=0,state.page);
#else
  Serial.printf("\nMOSHI 1.2.0-P1 timer=%d configured=%d page=%u\n",timer,active>=0,state.page);
#endif
  ticker::loadHot();
#ifdef MOSHI_P3
  if(timer && state.wake)Serial.printf("HOT restored=%d usable=%d\n",ticker::fresh(nowUTC()),ticker::displayHot(nowUTC()));
#endif
  if(active<0)allocateFrame();
#else
  Serial.printf("\nMOSHI 1.1.4 timer=%d configured=%d page=%u\n",timer,active>=0,state.page);
#endif
  bool online=false,portalShown=false;
  if(active<0){
    portalShown=true;online=portal();
    if(!online){
      WiFi.mode(WIFI_OFF);ui::bitmap(0,0,400,300,sleepFace);panel::refresh(false);
      state=SleepState{};saveState();Serial.println("SLEEP until RESET");Serial.flush();ESP.deepSleep(0);return;
    }
    state=SleepState{};
  }
  int key=portalShown?0:gesture(timer?500:1800);
  bool interaction=!timer||key;
  if(key==3){
#ifdef MOSHI_P1
    if(!frame)allocateFrame();
#endif
    portalShown=true;online=portal();state.partials=99;
  }else if(key)state.page=(state.page+key)%3;
#ifdef MOSHI_P4
  bool due=cadence::due(state,timer,online||key==3||(key&&state.retry));
#else
  bool due=online||!timer||!state.wake||!state.sync||nowUTC()-state.sync>=3600;
  if(timer&&!key&&!online&&state.retry>1){--state.retry;due=false;}
  else if(state.retry)due=true;
#endif
  if(due){
#ifdef MOSHI_P3
    // Only a cold, unconfigured-clock start gets a second association attempt.
    if(!timer && !online && !state.wake && !portalShown && !key){
      WiFi.mode(WIFI_STA);
      online=connectTo(cfg);
      if(!online){Serial.println("STA cold retry");delay(900);}
    }
#endif
    bool success=syncClock(online);
#ifdef MOSHI_P3
    if(success && !state.page && (!key || key==3)){
      free(frame);frame=nullptr;
      ticker::updateHot(nowUTC());
    }
#elif defined(MOSHI_P1)
    if(success && !frame && !state.page && !key) ticker::updateHot(nowUTC());
#endif
#ifdef MOSHI_P4
    cadence::record(state,success);
#else
    state.retry=success?0:state.page==0&&state.wake?10:2;
#endif
  }
  WiFi.mode(WIFI_OFF);
#ifdef MOSHI_P1
  if(!frame)allocateFrame();
#endif
  uint32_t t=nowUTC();
  bool partial=timer&&!interaction&&!due&&state.page==0&&t&&state.partials<9&&state.day==(t+28800)/86400;
  bool skip=timer&&!interaction&&!due&&state.page==1&&t&&state.day==(t+28800)/86400&&state.partials!=99;
#ifdef MOSHI_P1
  bool showHint=interaction && !state.page && !key && !portalShown && t && !state.retry;
  if(!skip)paint(partial,showHint);
#else
  if(!skip)paint(partial);
#endif
  if(interaction){
    while((key=gesture(12000))){
#ifdef MOSHI_P1
      showHint=false;
#endif
      if(key==3){
        bool joined=portal();
#ifdef MOSHI_P4
        if(joined)cadence::record(state,syncClock(true));
#else
        if(joined)state.retry=syncClock(true)?0:2;
#endif
        WiFi.mode(WIFI_OFF);
      }else state.page=(state.page+key)%3;
      delay(250);
      paint(false);
    }
#ifdef MOSHI_P1
    if(showHint)paint(false);
#endif
  }
#ifdef MOSHI_P4
  uint32_t interval=cadence::interval(state);
  Serial.printf("SYNC failures=%u nextMinute=%u interval=%u\n",state.retry,
    state.wake?cadence::target(state):0,interval);
#else
  uint32_t interval=!state.wake?300:state.page==0?60:state.page==1?1800:300;
#endif
  uint32_t ms=interval*1000;
  if(state.wake){
    ms-=(state.wake%interval*1000+millis())%ms;
    if(ms<1200)ms+=interval*1000;
  }
  sleepFor(ms);
}
void loop(){delay(1000);}
