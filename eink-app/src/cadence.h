#pragma once
#include "clock_mode.h"
// Timekeeping keeps the exact SNTP stamp. Scheduling uses the wake's minute,
// not the varying seconds spent joining Wi-Fi, sampling, or drawing.
namespace cadence {
constexpr uint32_t backoff(uint32_t failures,bool known){
  const uint32_t step=failures<=1?1:failures==2?2:failures==3?4:6;
  return step*(known?10:5);
}
inline uint32_t target(const SleepState &s){
  return s.retry?s.retryMinute:s.sync/60+60;
}
inline bool due(const SleepState &s,bool timer,bool manual){
  if(!timer || manual || !s.wake || !s.sync)return true;
  uint32_t minute=s.wake/60;
  if(minute<target(s))return false;
  if(s.retry || s.page || s.partials>=9 || minute-target(s)>=9)return true;
  // A mode change or clock correction may shift the panel cycle. Piggyback
  // on the next full refresh instead of forcing another one a minute later.
  return s.day!=(s.wake+28800)/86400 ||
         s.lastClockMode!=clockMode(((s.wake+28800)%86400)/60);
}
inline void record(SleepState &s,bool ok){
  if(ok){
    s.retry=0;
    s.retryMinute=0;
    return;
  }
  if(s.retry<4)++s.retry;
  // The calendar already retries hourly. Do not make it wake more often.
  uint32_t wait=s.page==1?60:backoff(s.retry,true);
  s.retryMinute=s.wake?s.wake/60+wait:0;
}
inline uint32_t interval(const SleepState &s){
  if(!s.wake)return 60*backoff(s.retry,false);
  return s.page==0?60:s.page==1?1800:300;
}
}
