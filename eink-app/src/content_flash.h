#pragma once
// Included inside ticker. All SPI reads use aligned offsets, lengths and buffers.
namespace pack {
constexpr uint32_t base=0xd4000, capacity=0xfc000-base;
constexpr uint16_t counts[]={1000,500,366,500};
constexpr uint32_t total=2366, dataStart=32+8*total;
struct Header {
  char magic[4];
  uint32_t version,size,id;
  uint16_t banks[4];
  uint32_t payloadCRC,headerCRC;
};
static_assert(sizeof(Header)==32,"MSHI v1 header");
static uint32_t checksum(const void *input,size_t n){
  auto p=static_cast<const uint8_t*>(input);
  uint32_t crc=0xffffffff;
  while(n--){
    crc^=*p++;
    for(int j=0;j<8;j++)crc=(crc>>1)^((crc&1)?0xedb88320u:0);
  }
  return ~crc;
}
static bool read(uint32_t off,void *out,uint32_t n){
  return off<=capacity && n<=capacity-off && ESP.flashRead(base+off,(uint32_t*)out,n);
}
static bool valid(const Header &h){
  return !memcmp(h.magic,"MSHI",4) && h.version==1 && h.size>dataStart &&
    h.size<=capacity && !(h.size&3) && !memcmp(h.banks,counts,sizeof counts) &&
    checksum(&h,28)==h.headerCRC;
}
static const char *lookupRow(unsigned bank,uint32_t pos){
  Header h;
  if(bank>=4 || !read(0,&h,sizeof h) || !valid(h))return nullptr;
  uint32_t row=pos%counts[bank];
  for(unsigned i=0;i<bank;i++)row+=counts[i];
  uint32_t entry[2];
  if(!read(32+row*8,entry,8))return nullptr;
  uint32_t offset=entry[0]&0xffffff, len=entry[0]>>24;
  if(!len || len>127 || offset<dataStart || offset+len>h.size)return nullptr;
  // Include the content ID, slot and descriptor so stale sectors cannot mix.
  static struct {uint32_t id,index,descriptor;char text[132];} record;
  record.id=h.id;record.index=row;record.descriptor=entry[0];
  uint32_t skip=offset&3;
  if(!read(offset-skip,record.text,(skip+len+3)&~3u))return nullptr;
  memmove(record.text,record.text+skip,len);
  record.text[len]=0;
  if(memchr(record.text,0,len) || checksum(&record,12+len)!=entry[1])return nullptr;
  return record.text;
}
static const char *get(unsigned bank,uint32_t pos){
  const char *value=lookupRow(bank,pos);
  return value?value:"暂无可显示内容";
}
}
