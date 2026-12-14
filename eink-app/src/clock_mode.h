#pragma once
// -1 selects HH:MM; the right endpoint belongs to the next state.
constexpr int clockMode(int m){
  return m>=670 && m<675 ? 0 : m>=705 && m<720 ? 1 :
         m>=1035 && m<1050 ? 2 : m>=1050 && m<1065 ? 3 : -1;
}
static_assert(clockMode(669)==-1 && clockMode(670)==0 && clockMode(674)==0 && clockMode(675)==-1 &&
              clockMode(704)==-1 && clockMode(705)==1 && clockMode(719)==1 && clockMode(720)==-1 &&
              clockMode(1034)==-1 && clockMode(1035)==2 && clockMode(1049)==2 && clockMode(1050)==3 &&
              clockMode(1064)==3 && clockMode(1065)==-1 && clockMode(0)==-1 && clockMode(1439)==-1,"clock windows");
