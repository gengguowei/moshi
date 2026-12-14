#pragma once
// Outside the app and factory SPIFFS. Never erase an unrecognized sector.
struct Config {
  uint32_t magic=0x454b3131, generation=0;
  char ssid[33]={}, password[65]={};
  uint8_t padding[2]={};
  uint32_t check=0;
};
constexpr uint32_t slots[]={0xfc000,0xfd000};
int active=-1;
Config cfg;
bool loadSlot(int i,Config &v){
  return ESP.flashRead(slots[i],(uint32_t*)&v,sizeof v)&&v.magic==0x454b3131&&
    v.check==crc32(&v,offsetof(Config,check))&&v.ssid[0]&&!v.ssid[32]&&!v.password[64];
}
void loadConfig(){
  for(int i=0;i<2;i++){
    Config v;
    if(loadSlot(i,v)&&(active<0||v.generation>cfg.generation)){active=i;cfg=v;}
  }
}
bool saveConfig(Config v){
  if(active>=0&&!strcmp(v.ssid,cfg.ssid)&&!strcmp(v.password,cfg.password))return true;
  int next=active==0?1:0;
  if(ESP.getSketchSize()>slots[0]||ESP.getFlashChipRealSize()!=4194304)return false;
  uint32_t words[32];
  for(int k=0;k<4096;k+=sizeof words){
    if(!ESP.flashRead(slots[next]+k,words,sizeof words))return false;
    if(k==0&&words[0]==v.magic)break;
    for(auto x:words)if(x!=0xffffffff)return false;
  }
  v.generation=cfg.generation+1;
  v.check=crc32(&v,offsetof(Config,check));
  Config verify;
  if(!ESP.flashEraseSector(slots[next]/4096)||!ESP.flashWrite(slots[next],(uint32_t*)&v,sizeof v)
    ||!loadSlot(next,verify)||memcmp(&v,&verify,sizeof v))return false;
  active=next;cfg=v;return true;
}
struct SleepState {
#ifdef MOSHI_P4
  // P4 retry counts consecutive failures, not remaining wake cycles.
  uint32_t magic=0x45494e34, wake=0, sync=0, retry=0, page=0, partials=0, day=0;
  int32_t lastClockMode=-1;
  uint32_t retryMinute=0,check=0;
#else
  uint32_t magic=0x45494e33, wake=0, sync=0, retry=0, page=0, partials=0, day=0; int32_t lastClockMode=-1; uint32_t check=0;
#endif
} state;
bool restore(){
  SleepState v;
  if(!ESP.rtcUserMemoryRead(64,(uint32_t*)&v,sizeof v)||v.magic!=state.magic||v.page>2||
     v.check!=crc32(&v,offsetof(SleepState,check)))return false;
  state=v;return true;
}
void saveState(){
  state.check=crc32(&state,offsetof(SleepState,check));
  if(!ESP.rtcUserMemoryWrite(64,(uint32_t*)&state,sizeof state))Serial.println("RTC write failed");
}
