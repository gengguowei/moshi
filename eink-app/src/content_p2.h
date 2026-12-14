#pragma once
// Included inside ticker. Each selection reads one record, never the entire bank.
#ifdef MOSHI_P5
#include "content_flash.h"
#else
template<size_t N> static const char *record(const uint16_t (&index)[N],const uint8_t *data,uint32_t pos){
  static char buf[128];
  const uint8_t *p=data+pgm_read_word(index+pos%N);
  for(size_t i=0;i<sizeof buf-1;i++)if(!(buf[i]=pgm_read_byte(p+i)))break;
  return buf;
}
namespace pack {
static const char *get(unsigned bank,uint32_t pos){
  using namespace library;
  switch(bank){
    case 0:return record(wordsIndex,words,pos);
    case 1:return record(idiomsIndex,idioms,pos);
    case 2:return record(historyIndex,history,pos);
    default:return record(factsIndex,facts,pos);
  }
}
}
#endif
static const char *festival(const Month &m,int n,int index){
  if(m.month==12 && index+1<int(sizeof months/sizeof *months)
      && pgm_read_word(&months[index+1].day)==m.day+n)return "除夕";
  switch(m.month*100+n){
    case 101:return "春节"; case 115:return "元宵节";
    case 202:return "龙抬头";case 505:return "端午节";
    case 707:return "七夕";case 815:return "中秋节";
    case 909:return "重阳节";case 1208:return "腊八节";
  }
  return nullptr;
}
static const char *almanac(uint32_t day,const tm &local){
  const char *base=lunar(day);
  if(!base)return nullptr;
  static char result[96];
  strcpy(result,base);
  int l=0;
  while(l+1<int(sizeof months/sizeof *months) && pgm_read_word(&months[l+1].day)<=day)++l;
  Month m;memcpy_P(&m,months+l,sizeof m);
  if(auto f=festival(m,day-m.day+1,l)){strcat(result," · ");strcat(result,f);}
  int first=(local.tm_year-124)*24+local.tm_mon*2;
  for(int i=first;i<first+2;i++){
    if(pgm_read_byte(library::termDays+i)==local.tm_mday){
      strcat(result," · ");
      memcpy_P(result+strlen(result),library::termNames[i%24],7);
    }
  }
  return result;
}
static Item content(uint32_t utc,const tm &local,uint32_t day,uint32_t hour){
  using namespace library;
  switch(local.tm_min/10){
    case 0:if(auto s=almanac(day,local))return {"今日农历",s};break;
    case 1:return {"每日单词",pack::get(0,day)};
    case 2:return {"每日成语",pack::get(1,day)};
    case 3:{
      constexpr int start[]={0,31,60,91,121,152,182,213,244,274,305,335};
      return {"那年今日",pack::get(2,start[local.tm_mon]+local.tm_mday-1)};
    }
#ifdef MOSHI_P3
    case 4:if(displayHot(utc))return {"微博热搜",hot.title};break;
#else
    case 4:if(fresh(utc))return {"微博热搜",hot.title};break;
#endif
  }
  return {"冷知识",pack::get(3,hour+(local.tm_min==0?100:local.tm_min<50?250:0))};
}
