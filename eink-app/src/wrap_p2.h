#pragma once
// Two lines share the same text column. Keep punctuation with its clause.
constexpr int textLeft=94, space=384-textLeft;
enum Break:uint8_t { Plain, Word, Close, Open, Gap };
struct Cell{int16_t id;uint8_t left,width;Break kind;};
struct Layout{Cell cells[112];int length=0,split=0;bool clipped=false;};
static Break classify(int id){
  if(id<0)return Gap;
  unsigned c=pgm_read_word(ids14+id);
  if((c>='0'&&c<='9')||(c>='a'&&c<='z')||(c>='A'&&c<='Z'))return Word;
  switch(c){
    case 0x201c:case 0x300a:case 0xff08:case '(':return Open;
    case 0x201d:case 0x300b:case 0xff09:case 0x3002:case 0xff0c:case 0x3001:
    case 0x2026:case 0xff01:case 0xff1f:case 0xff1a:case '.':case ',':case ')':return Close;
  }
  return Plain;
}
static void layout(Layout &a,const char *s){
  int sum=0,first=0;
  while(*s){
    Letter g=next(s);
    if(!g.width)break;
    if(g.id<0 && (!a.length || a.cells[a.length-1].kind==Gap))continue;
    if(first==0 && sum+g.width>space)first=a.length;
    if(a.length==111 || sum+g.width>2*space){a.clipped=true;break;}
    a.cells[a.length++]={int16_t(g.id),uint8_t(g.left),uint8_t(g.width),classify(g.id)};
    sum+=g.width;
  }
  if(!first)return;
  int w=0,best=10000;
  for(int i=1;i<=first;i++){
    w+=a.cells[i-1].width;
    if(sum-w>space)continue;
    auto prev=a.cells[i-1].kind,cur=a.cells[i].kind;
    int cost=abs(2*w-sum)+(w*2<sum?30:0);
    if(cur==Close || prev==Open || (cur==Word && prev==Word))cost+=600;
    if(prev==Close || prev==Gap)cost-=70;
    if(cost<best){a.split=i;best=cost;}
  }
  if(!a.split || a.clipped){
    a.split=first;a.clipped=true;
    int right=0,used=a.length;a.length=first;
    while(a.length<used && right+a.cells[a.length].width<=space-14)
      right+=a.cells[a.length++].width;
    a.cells[a.length++]={int16_t(lookup(0x2026)),0,14,Close};
  }
}
static void paintText(const Cell *p,int count,int x,int top){
  for(int i=0;i<count;i++){
    auto g=p[i];
    if(g.id>=0)for(int y=0;y<14;y++){
      auto row=bits14+28*g.id+2*y;
      unsigned bits=(pgm_read_byte(row)<<8)|pgm_read_byte(row+1);
      for(int j=0;j<g.width && j+g.left<16;j++)
        if(bits&(32768>>(j+g.left)))frame[(top+y)*50+(x+j)/8]&=~(128>>((x+j)%8));
    }
    x+=g.width;
  }
}
static void draw(Item item,bool offline=false){
  memset(frame+250*50,255,50*50);
  Layout tag{};
  layout(tag,item.label);
  int top=offline?254:263;
  paintText(tag.cells,tag.length,50-7*tag.length,top+4);
  for(int y=top;y<top+22;y++){
    int edge=std::min(y-top,top+21-y);
    int trim=edge==0?2:edge==1?1:0;
    for(int x=16+trim;x<84-trim;x++)frame[y*50+x/8]^=128>>(x%8);
  }
  Layout a{};
  if(offline){
    layout(a,"离线走时");
    paintText(a.cells,a.length,22,279);
    a.length=0;
  }
  layout(a,item.text);
  if(!a.length)layout(a,"暂无可显示内容");
  if(!a.split)paintText(a.cells,a.length,textLeft,267);
  else{
    paintText(a.cells,a.split,textLeft,258);
    int k=a.split;
    while(k<a.length && a.cells[k].kind==Gap)k++;
    paintText(a.cells+k,a.length-k,textLeft,277);
  }
}
