#include <cstdint>
#include <cstdio>
#include <cstring>
#include <ctime>
#define MOSHI_P1
#define MOSHI_P2
#define MOSHI_P3
#define MOSHI_P4
#define PROGMEM
#define memcpy_P memcpy
#define pgm_read_byte(p) (*(p))
#define pgm_read_word(p) (*(p))
void gmtime_r(time_t *t,tm *v){gmtime_s(v,t);}
uint8_t frame[15000];
float tempC=23.4f,humidity=46.2f,volts=3.98f;
bool sensorOK=true;
#include "ui.h"

extern "C" __declspec(dllexport) int render(uint32_t epoch, const char *label,
    const char *text, uint8_t *pixels){
  ticker::Layout layout{};
  ticker::layout(layout,text);
  if(layout.clipped || !layout.length)return 0;
  if(pixels){
    ui::draw(0,epoch,false,false);
    ticker::draw({label,text});
    memcpy(pixels,frame,sizeof frame);
  }
  return layout.split ? 2 : 1;
}
