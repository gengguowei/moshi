#pragma once
#include "p0_font.h"
template<size_t N>
int glyph(const uint16_t (&ids)[N],unsigned cp){
  int l=0,h=N;
  while(l<h){
    int m=(l+h)/2;
    unsigned k=pgm_read_word(ids+m);
    if(k==cp)return m;
    if(k<cp)l=m+1;else h=m;
  }
  return -1;
}
int footer(const char *title,int n){
  for(int y=268;y<300;y++)memset(frame+y*50,255,50);
  int missing=0;
  auto line=[&](const char *s,int x,int end){
    while(*s){
      unsigned c=(uint8_t)*s++;
      if(c>=128){
        int more=c>=240?3:c>=224?2:1;
        c&=127>>(more+1);
        while(more-- && (*s&192)==128)c=c*64+(*s++&63);
      }
      int id=n==14?glyph(ids14,c):n==13?glyph(ids13,c):glyph(ids16,c);
      if(id<0){++missing;continue;}
      int w=c<128?14:n;
      if(x+w>end)break;
      if(*s && n==14 && x+w+14>end){id=glyph(ids14,0x2026);s="";}
      const uint8_t *bits=(n==14?bits14:n==13?bits13:bits16)+id*2*n;
      for(int j=0;j<n;j++)for(int k=0;k<16;k++)
        if(pgm_read_byte(bits+2*j+k/8)&(128>>(k%8)))
          frame[(282-n/2+j)*50+(x+k)/8]&=~(128>>((x+k)%8));
      x+=w;
    }
  };
  line("微博热搜",48-2*n,80);
  for(int y=272;y<293;y++)for(int i=2;i<10;i++)frame[50*y+i]^=255;
  line(title,88,384);
  return missing;
}
