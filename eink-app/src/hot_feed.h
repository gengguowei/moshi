#pragma once
#include <ArduinoJson.h>
namespace ticker {
constexpr uint32_t requestMs=10000;
struct Budget {
  uint32_t start;
  uint32_t remaining(uint32_t now) const {
    uint32_t used=now-start;
    return used<requestMs?requestMs-used:0;
  }
};
template<class Input> bool headers(Input &body){
    char line[96];int bytes=-1;
    for(int n=0;n<64;n++){
      size_t used=0;
      for(;;){
        int c=body.read();if(c<=0)return false;
        if(c=='\n')break;
        if(c!='\r' && used<sizeof line-1)line[used++]=char(c);
      }
      line[used]=0;
      if(!n){
        if(strncmp(line,"HTTP/1.1 200 ",13)&&strncmp(line,"HTTP/1.0 200 ",13))return false;
      }else if(!used){
        body.remaining=bytes<0?32768:bytes;
        return body.remaining>0;
      }else if(!strncasecmp(line,"Content-Length:",15)){
        char *end=nullptr;
        long value=strtol(line+15,&end,10);
        if(*end || value<=0 || value>32768 || bytes>=0)return false;
        bytes=int(value);
      }else if(!strncasecmp(line,"Transfer-Encoding:",18))return false;
    }
    return false;
  }
static uint32_t stampUTC(const char *s){
  // UAPI emits ISO 8601 UTC, with or without milliseconds.
  if(!s)return 0;
  size_t n=strlen(s);
  if((n!=20 && n!=24) || s[n-1]!='Z')return 0;
  const char *pattern="0000-00-00T00:00:00.000";
  for(size_t i=0;i<n-1;i++)
    if(pattern[i]=='0' ? (s[i]<'0'||s[i]>'9') : s[i]!=pattern[i])return 0;
  auto pair=[s](int i){return 10*(s[i]-'0')+s[i+1]-'0';};
  int y=pair(0)*100+pair(2),m=pair(5),d=pair(8),h=pair(11),mm=pair(14),ss=pair(17);
  if(y<2024||y>2099||m<1||m>12||d<1||h>=24||mm>=60||ss>=60)return 0;
  int days[]={31,28+(y%4==0),31,30,31,30,31,31,30,31,30,31};
  if(d>days[m-1])return 0;
  uint32_t count=(y-1970)*365+(y-1969)/4+d-1;
  for(int j=1;j<m;j++)count+=days[j-1];
  return ((count*24+h)*60+mm)*60+ss;
}
static bool normalize(const char *s,char (&out)[160]){
  size_t len=0;bool gap=false,meaning=false;
  while(*s){
    auto begin=s;
    unsigned cp=(uint8_t)*s++;
    if(cp>=128){
      if(cp<194 || cp>244)return false;
      int n=cp>=240?3:cp>=224?2:1;
      cp&=127>>(n+1);
      for(int i=0;i<n;i++){
        if((*s&192)!=128)return false;
        cp=(cp<<6)|(*s++&63);
      }
      if((n==2&&cp<2048)||(n==3&&cp<65536)||cp>0x10ffff||(cp>=0xd800&&cp<=0xdfff))return false;
    }
    if(cp<=32 || cp==0xa0 || cp==0x3000){gap=len>0;continue;}
    if(lookup(cp)<0){
      if(cp>=0x3400 && cp<=0x9fff)return false; // never silently delete a name
      continue;
    }
    if((cp>='0'&&cp<='9')||(cp>='a'&&cp<='z')||(cp>='A'&&cp<='Z')||(cp>=0x4e00&&cp<=0x9fff))meaning=true;
    size_t bytes=s-begin;
    if(len+gap+bytes>=sizeof out)return false;
    if(gap)out[len++]=' ';
    gap=false;memcpy(out+len,begin,bytes);len+=bytes;
  }
  out[len]=0;
  return meaning;
}
enum class Result {ok, dns, tcp, tls, timeout, http, json, wrongFeed, invalid, stale, older, memory};
static const char *reason(Result r){
  static const char *names[]={"ok","dns","tcp","tls","timeout","http","json","wrong-feed","invalid","stale","older","memory"};
  return names[unsigned(r)];
}
template<class Reader>
Result decode(Reader &reader,uint32_t now,Cache &candidate){
  StaticJsonDocument<256> filter;
  filter["type"]=true;filter["update_time"]=true;
  filter["list"][0]["index"]=true;filter["list"][0]["title"]=true;
  DynamicJsonDocument doc(5120);
  if(!doc.capacity())return Result::memory;
  auto err=deserializeJson(doc,reader,DeserializationOption::Filter(filter),DeserializationOption::NestingLimit(6));
  if(err)return Result::json;
  if(doc["type"]!="weibo" || !doc["list"].is<JsonArray>())return Result::wrongFeed;
  JsonVariant row=doc["list"][0];
  if(!row["index"].is<int>()||row["index"].as<int>()!=1)return Result::invalid;
  JsonString date=doc["update_time"].as<JsonString>(),title=row["title"].as<JsonString>();
  if(!date || !title || date.size()!=strlen(date.c_str()) || title.size()!=strlen(title.c_str()))return Result::invalid;
  uint32_t stamp=stampUTC(date.c_str());
  if(!stamp || (stamp>now && stamp-now>90) || (stamp<=now && now-stamp>=ttl))return Result::stale;
  if(stamp>now)stamp=now;
  if(fresh(now) && stamp<hot.updated)return Result::older;
  if(!normalize(title.c_str(),candidate.title))return Result::invalid;
  candidate.fetched=now;candidate.updated=stamp;candidate.attempted=now;
  return Result::ok;
}
}
