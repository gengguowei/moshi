#pragma once
#include "p0_font.h"
#ifdef MOSHI_P3
#include "hot_state.h"
#endif
#ifdef MOSHI_P2
#include <algorithm>
#include "p2_data.h"
#endif
namespace ticker {
struct Item {const char *label,*text;};
#ifndef MOSHI_P3
struct Cache {uint32_t fetched; char title[160]; uint32_t check;};
static Cache hot{};
static bool fresh(uint32_t utc){
  return hot.title[0] && utc>=hot.fetched && utc-hot.fetched<7200;
}
#endif
struct Month {uint16_t day; uint8_t month,year;};
static const Month months[] PROGMEM={
#include "lunar_months.inc"
};
static const char *lunar(uint32_t day){
  static char out[64];
  static const char *const names[]={"正","二","三","四","五","六","七","八","九","十","冬","腊"};
  static const char *const dates[]={"初一","初二","初三","初四","初五","初六","初七","初八","初九","初十",
    "十一","十二","十三","十四","十五","十六","十七","十八","十九","二十","廿一","廿二","廿三","廿四","廿五","廿六","廿七","廿八","廿九","三十"};
  if(day<19723 || day>=25933)return nullptr; // 2024..2040
  int l=0,h=sizeof months/sizeof *months;
  while(l+1<h){
    int i=(l+h)/2;
    if(pgm_read_word(&months[i].day)<=day)l=i;else h=i;
  }
  Month m;memcpy_P(&m,months+l,sizeof m);
  if(day-m.day>=30)return nullptr;
  int year=2000+m.year-4;
  snprintf(out,sizeof out,"%.3s%.3s年 · %s%s月%s · %.3s年",
    "甲乙丙丁戊己庚辛壬癸"+year%10*3,"子丑寅卯辰巳午未申酉戌亥"+year%12*3,
    m.month&16?"闰":"",names[(m.month&15)-1],dates[day-m.day],"鼠牛虎兔龙蛇马羊猴鸡狗猪"+year%12*3);
  return out;
}
#ifdef MOSHI_P2
#include "content_p2.h"
#else
template<size_t N> const char *pick(const char *const (&a)[N],uint32_t k){return a[k%N];}
#endif
static Item choose(uint32_t utc,const tm &local,bool stale,bool controls){
  if(!utc)return {"等待校时","请检查网络 · 长按中键配网"};
#ifndef MOSHI_P3
  if(stale)return {"离线走时","校时失败 · 稍后自动重试"};
#endif
  if(controls)return {"按键操作","短按换页 · 长按中键 2 秒配网"};
  const uint32_t day=(utc+28800)/86400,hour=(utc+28800)/3600;
#ifdef MOSHI_P2
  return content(utc,local,day,hour);
#else
  static const char *const words[]={"glimpse · 瞥见","breeze · 微风","dawn · 黎明","mellow · 柔和的","wander · 漫步","spark · 火花","embrace · 拥抱"};
  static const char *const idioms[]={"循序渐进 · 按步骤逐渐深入","水滴石穿 · 坚持不懈终有所成","厚积薄发 · 充分积累后适度施展","见微知著 · 从细节看出发展趋势","温故知新 · 复习旧知获得新见解","开卷有益 · 读书总有收获","锲而不舍 · 坚持到底不放弃"};
  static const char *const facts[]={"章鱼有三颗心脏","月球上也有月震","光从太阳到地球约需八分多钟","海豚睡觉时可以只让半边大脑休息","竹子属于禾本科植物","金星自转一周比公转一周更久","海马由雄性孕育后代","声音无法在真空中传播","北极熊的皮肤是黑色的","彩虹其实可以是一个完整的圆","蜂鸟可以向后飞行","企鹅也生活在赤道附近","一只蝴蝶可以用脚品尝味道"};
  switch(local.tm_min/10){
    case 0:if(auto s=lunar(day))return {"今日农历",s};break;
    case 1:return {"每日单词",pick(words,day)};
    case 2:return {"每日成语",pick(idioms,day)};
    case 3:{
      struct Event{int date;const char *text;};
      static const Event events[]={{1214,"1911年12月14日 · 阿蒙森一行抵达南极点"},{1217,"1903年12月17日 · 莱特兄弟首次动力飞行"},{1224,"1968年12月24日 · 阿波罗八号进入月球轨道"},{410,"2019年4月10日 · 首张黑洞照片公布"},{412,"1961年4月12日 · 加加林进入太空"},{1004,"1957年10月4日 · 首颗人造地球卫星升空"}};
      for(auto e:events)if(e.date==(local.tm_mon+1)*100+local.tm_mday)return {"那年今日",e.text};
      return {"历史一刻",events[day%(sizeof events/sizeof *events)].text};
    }
    case 4:if(fresh(utc))return {"微博热搜",hot.title};break;
  }
  return {"冷知识",pick(facts,hour*2+(local.tm_min>=50))};
#endif
}
}
namespace ticker {
struct Letter {int id,left,width;};
static int lookup(unsigned cp){
  int l=0,h=sizeof ids14/sizeof *ids14;
  while(l<h){
    int i=(l+h)/2;
    unsigned x=pgm_read_word(ids14+i);
    if(x==cp)return i;
    if(x<cp)l=i+1;else h=i;
  }
  return -1;
}
static Letter next(const char *&s){
  while(*s){
    unsigned cp=(uint8_t)*s++;
    if(cp>=128){
      if(cp<194 || cp>244)continue;
      int count=cp>=240?3:cp>=224?2:1;
      cp&=127>>(count+1);
      while(count && (*s&192)==128){cp=cp*64+(*s++&63);--count;}
      if(count)continue;
    }
    if(cp==' ')return {-1,0,4};
    int id=lookup(cp);
    if(id<0)continue;
    if(cp>=0x3000)return {id,0,14};
    unsigned mask=0;
    for(int j=0;j<28;j+=2){
      auto p=bits14+28*id+j;
      mask|=(pgm_read_byte(p)<<8)|pgm_read_byte(p+1);
    }
    if(!mask)continue;
    int left=0,right=15;
    while(!(mask&(32768>>left)))++left;
    while(!(mask&(32768>>right)))--right;
    return {id,left,right-left+3};
  }
  return {-1,0,0};
}
#ifdef MOSHI_P2
#include "wrap_p2.h"
#else
static int line(const char *s,int start,int limit){
  Letter glyphs[48];int len=0,w=0;
  while(*s){
    Letter g=next(s);
    if(!g.width)break;
    if(w+g.width>limit-start || len==47){
      while(len && w+14>limit-start)w-=glyphs[--len].width;
      glyphs[len++]={lookup(0x2026),0,14};
      w+=14;break;
    }
    glyphs[len++]=g;w+=g.width;
  }
  for(int i=0;i<len;i++){
    Letter g=glyphs[i];
    if(g.id>=0)for(int y=0;y<14;y++){
      auto p=bits14+28*g.id+2*y;
      unsigned bits=(pgm_read_byte(p)<<8)|pgm_read_byte(p+1);
      for(int x=0;x<g.width && x+g.left<16;x++)
        if(bits&(32768>>(x+g.left)))frame[(275+y)*50+(start+x)/8]&=~(128>>((start+x)%8));
    }
    start+=g.width;
  }
  return w;
}
static void draw(Item item){
  memset(frame+268*50,255,32*50);
  bool shortTag=!strcmp(item.label,"冷知识");
  line(item.label,shortTag?29:22,84);
  for(int y=271;y<=292;y++){
    int trim=(y==271||y==292)?2:(y==272||y==291)?1:0;
    for(int x=16+trim;x<84-trim;x++)frame[y*50+x/8]^=128>>(x%8);
  }
  if(!line(item.text,94,384))line("暂无可显示内容",94,384);
}
#endif
}
