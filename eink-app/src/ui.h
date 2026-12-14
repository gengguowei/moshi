#pragma once
#include "art.h"
#include "clock_art.h"
#include "clock_mode.h"
#include "clock_layout.h"
#ifdef MOSHI_P1
#include "ticker.h"
#endif
namespace ui {
// MSB-first 1-bit images in program memory. x and width are byte aligned.
void bitmap(int x,int y,int w,int h,const uint8_t *pixels){
  if(x<0||y<0||x+w>400||y+h>300||(x&7)||(w&7))return;
  for(int j=0;j<h;j++)memcpy_P(frame+(y+j)*50+x/8,pixels+j*w/8,w/8);
}
void ink(int x,int y,int w,int h,const uint8_t *atlas,int id){
  const uint8_t *p=atlas+id*w*h/8;
  for(int j=0;j<h;j++)for(int k=0;k<w;k+=8){
    uint8_t bits=pgm_read_byte(p++);
    for(int z=0;z<8;z++){
      unsigned col=x+k+z;
      if(col<400 && unsigned(y+j)<300 && !(bits&(128>>z)))frame[(y+j)*50+col/8]&=~(128>>(col%8));
    }
  }
}
void num(int x,int y,const char *s,const uint8_t *font=normal,int step=16){
  int w=font==large?72:font==medium?32:16,h=font==large?120:font==medium?58:30;
  const char *chars="0123456789.-:/";
  for(;*s;s++,x+=step){
    auto pos=strchr(chars,*s);
    if(pos)ink(x,y,w,h,font,pos-chars);
  }
}
void setupPage(const char *suffix,const char *pass){
  bitmap(0,0,400,300,setupFace);
  num(151,99,suffix);num(92,143,pass);
}
void clockText(int x,int y,const char *s,bool date=false){
  const char *chars=date?"0123456789.":"0123456789.-~C% V"; // ~ indexes degree glyph
  for(;*s;s++){
    const char *p=strchr(chars,*s);if(!p)continue;
    int id=p-chars;
    ink(x,y,date?16:24,30,date?clockDate:clockMetric,id);
    x+=date?clockDateSteps[id]:clockMetricSteps[id];
  }
}
void values(bool room){
  char s[16];
  for(int k=0;k<3;k++){
    float v=k==0?tempC:k==1?humidity:volts;
    if(k==2?(v<2||v>4.6):!sensorOK)strcpy(s,"--");
    else snprintf(s,sizeof s,k==2?"%.2f":"%.1f",v);
    if(!room){strncat(s,k==0?"~C":k==1?"%":" V",sizeof(s)-strlen(s)-1);clockText(k==0?51:k==1?182:310,238,s);}
    else if(k==2)num(106,256,s);
    else num(k?212:15,172,s,medium,31);
  }
}
void month(const tm& t){
  bitmap(0,0,400,300,calendarFace);
  char buf[16];strftime(buf,sizeof buf,"%Y/%m",&t);num(272,8,buf);
  int first=(t.tm_wday+35-t.tm_mday)%7;
  int days[]={31,28,31,30,31,30,31,31,30,31,30,31};
  int year=t.tm_year+1900;
  if(year%4==0 && (year%100!=0||year%400==0))days[1]++;
  for(int day=1;day<=days[t.tm_mon];day++){
    int i=first+day-1,x=22+i%7*54,y=87+i/7*35;
    snprintf(buf,sizeof buf,"%d",day);num(x+(day<10?8:0),y,buf);
    if(day==t.tm_mday)for(int j=y;j<y+30;j++)for(int k=x-5;k<x+37;k++)frame[j*50+k/8]^=128>>(k%8);
  }
}
void draw(int page,uint32_t epoch,bool stale,bool controls){
  time_t local=epoch+28800;tm t{};gmtime_r(&local,&t);
  char s[20];
  if(page==2){
    bitmap(0,0,400,300,roomFace);values(true);
  }else if(page==1 && epoch)month(t);
  else{
    bitmap(0,0,400,300,clockPlate);
    if(epoch){
      strftime(s,sizeof s,"%Y.%m.%d",&t);clockText(18,3,s,true);
      ink(303,4,72,30,clockWeek,t.tm_wday);
      int mode=clockMode(t.tm_hour*60+t.tm_min);
#ifdef MOSHI_P2
      if(mode>=0)bitmap(80,42,240,171,library::pandas+mode*30*171);
#else
      if(mode>=0)bitmap(80,42,240,189,clockMemes+mode*(240/8)*189);
#endif
      else{
        strftime(s,sizeof s,"%H:%M",&t);
        const int x[]={27,104,163,222,299};
        static_assert(sizeof(cutDigits)==11*clockLayout::digitWidth*clockLayout::digitHeight/8,
                      "Clock glyph dimensions changed");
        for(int i=0;i<5;i++)ink(x[i],clockLayout::digitY,clockLayout::digitWidth,
                                clockLayout::digitHeight,cutDigits,i==2?10:s[i]-'0');
      }
    }else bitmap(0,48,400,128,noTime);
    values(false);
#ifdef MOSHI_P2
    // Lift the divider and metrics as one strip; preserve the digit size.
    memmove(frame+218*50,frame+236*50,32*50);
#endif
#ifdef MOSHI_P3
    ticker::draw(ticker::choose(epoch,t,stale,controls),epoch && stale);
#elif defined(MOSHI_P1)
    ticker::draw(ticker::choose(epoch,t,stale,controls));
#else
    ink(28,267,96,30,clockStatus,!epoch?2:stale?1:0);
#endif
  }
#ifndef MOSHI_P1
  if(controls)bitmap(0,260,400,40,hint);
#endif
}
}
