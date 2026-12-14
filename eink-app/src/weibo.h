#pragma once
#include <WiFiClientSecure.h>

#include <ArduinoJson.h>
#include "p0_ca.h"


void heapSample(const char *stage){
  Serial.printf("HOT %s ms=%lu heap=%u largest=%u\n",stage,millis(),ESP.getFreeHeap(),ESP.getMaxFreeBlockSize());
}
bool __attribute__((noinline)) parseTitle(Stream &body,char *title,size_t cap){
  StaticJsonDocument<96> filter;
  filter["index"]=true;
  filter["title"]=true;
  StaticJsonDocument<384> doc;
  auto err=deserializeJson(doc,body,DeserializationOption::Filter(filter));
  heapSample("json");
  const char *s=doc["title"];
  if(err || doc["index"]!=1 || !s || !*s || strlen(s)>=cap)return false;
  strcpy(title,s);
  return true;
}
bool __attribute__((noinline)) fetchFirst(char *title,size_t cap){
  heapSample("before");
  BearSSL::X509List roots(rootCA);
  BearSSL::WiFiClientSecure tls;
  tls.setTrustAnchors(&roots);
  tls.setBufferSizes(16384,512);
  tls.setTimeout(8000);
  heapSample("connecting");
  if(!tls.connect("uapis.cn",443)){
    Serial.printf("HOT tls error=%d\n",tls.getLastSSLError());
    return false;
  }
  heapSample("connected");
  tls.print(F("GET /api/v1/misc/hotboard?type=weibo HTTP/1.0\r\nHost: uapis.cn\r\nConnection: close\r\n\r\n"));
  String status=tls.readStringUntil('\n');
  Serial.printf("HOT status=%s\n",status.c_str());
  if(!status.startsWith("HTTP/1.") || status.substring(9,12)!="200")return false;
  if(!tls.find("\r\n\r\n") || !tls.find("\"list\"") || !tls.find("["))return false;
  return parseTitle(tls,title,cap);
}
