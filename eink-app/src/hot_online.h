#pragma once
#include <WiFiClientSecure.h>
#include <Schedule.h>
#include <lwip/tcp.h>
#include <include/ClientContext.h>
#include "p0_ca.h"
#include "hot_feed.h"
namespace ticker {
static_assert(sizeof(SleepState)<=16*4 && sizeof(Cache)<=48*4,"RTC overlap");
static constexpr uint32_t slot=80;
static void loadHot(){
  if(!ESP.rtcUserMemoryRead(slot,(uint32_t*)&hot,sizeof hot) ||
     hot.magic!=hotMagic || hot.title[159] || hot.check!=crc32(&hot,offsetof(Cache,check)))hot={};
}
static bool saveHot(){
  hot.check=crc32(&hot,offsetof(Cache,check));
  return ESP.rtcUserMemoryWrite(slot,(uint32_t*)&hot,sizeof hot);
}
// The pinned ESP8266 core resets the handshake timeout internally. Guard the
// actual TCP context at cooperative yields, without touching the TLS engine.
class TimedTLS:public BearSSL::WiFiClientSecureCtx {
  inline static TimedTLS *activeClient=nullptr;
  static bool tick(){
    if(!activeClient)return false;
    if(activeClient->left())return true;
    if(activeClient->_client)activeClient->_client->abort();
    return false;
  }
public:
  Budget budget{millis()};
  uint32_t left()const{return budget.remaining(millis());}
  Result open(const char *host){
    IPAddress ip;
    if(!WiFi.hostByName(host,ip,2200))return Result::dns;
    if(!left())return Result::timeout;
    setTimeout(std::min<uint32_t>(left(),3000));
    if(!WiFiClient::connect(ip,443))return Result::tcp;
    activeClient=this;
    if(!schedule_recurrent_function_us(tick,25000))return Result::memory;
    if(!left() || !_connectSSL(host))return Result::tls;
    setTimeout(std::min<uint32_t>(left(),1000));
    return Result::ok;
  }
  ~TimedTLS() override {
    activeClient=nullptr;
    if(_client)_client->abort();
  }
};
// HTTP/1.0, identity encoding. No unbounded Stream::find or readStringUntil.
struct Input {
  TimedTLS &tls;
  int remaining=4096;
  int read(){
    if(remaining<=0)return -1;
    while(tls.left()){
      int c=tls.read();
      if(c>=0){--remaining;return c;}
      if(!tls.connected())break;
      delay(1);
    }
    return -1;
  }
};
static Result getFeed(TimedTLS &tls,uint32_t utc,Cache &candidate){
  Result r=tls.open("uapis.cn");
  if(r!=Result::ok || !tls.left())return r;
  static const char request[] PROGMEM=
    "GET /api/v1/misc/hotboard?type=weibo HTTP/1.0\r\nHost: uapis.cn\r\n"
    "Accept: application/json\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n";
  if(tls.write_P(request,sizeof request-1)!=sizeof request-1)return Result::http;
  Input body{tls};
  if(!headers(body))return Result::http;
  if(ESP.getMaxFreeBlockSize()<6200 || ESP.getFreeHeap()<9000)return Result::memory;
  return decode(body,utc+(millis()-tls.budget.start)/1000,candidate);
}
static Result fetchHot(uint32_t utc,Cache &candidate){
  if(ESP.getFreeHeap()<41000 || ESP.getMaxFreeBlockSize()<34000)return Result::memory;
  BearSSL::X509List roots(rootCA);
  TimedTLS tls;
  tls.setTrustAnchors(&roots);
  tls.setBufferSizes(16384,512);
  Result r=getFeed(tls,utc,candidate);
  return tls.left()?r:Result::timeout;
}
static void updateHot(uint32_t utc){
  if(!requestDue(utc)){Serial.println("HOT cached or cooling down");return;}
  uint32_t start=millis();
  hot.attempted=utc;
  Cache candidate{};
  Result r=fetchHot(utc,candidate);
  if(r==Result::ok)hot=candidate;
  bool saved=saveHot();
  uint32_t ms=millis()-start,now=utc+ms/1000;
  Serial.printf("HOT result=%s ms=%u rtc=%d age=%ld usable=%d heap=%u\n",reason(r),ms,saved,
    fresh(now)?long(now-hot.updated):-1L,displayHot(now),ESP.getFreeHeap());
}
}
