#pragma once
// Snapshot timestamps are UTC seconds; separate successful fetches and attempts.
namespace ticker {
constexpr uint32_t hotMagic=0x57423301;
struct Cache {
  uint32_t magic=hotMagic, fetched=0, updated=0, attempted=0;
  char title[160]={};
  uint32_t check=0;
};
static Cache hot{};
constexpr uint32_t ttl=7200;
static bool fresh(uint32_t utc){
  return hot.title[0] && hot.updated && utc>=hot.updated && utc-hot.updated<ttl;
}
static bool requestDue(uint32_t utc){
  if(utc>=hot.attempted && utc-hot.attempted<600)return false;
  return !fresh(utc) || utc<hot.fetched || utc-hot.fetched>=3540;
}
// A title may stay on the panel until the next scheduled full refresh.
static bool displayHot(uint32_t utc){
  return fresh(utc) && utc-hot.updated<=ttl-600;
}
}
