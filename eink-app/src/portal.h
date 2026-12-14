#pragma once
#include <ESP8266WebServer.h>
#include <DNSServer.h>
const char form[] PROGMEM=R"HTML(<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>墨时 · 连接 Wi-Fi</title>
<style>*{box-sizing:border-box}body{margin:0 auto;padding:36px 24px;max-width:460px;background:#f7f6f1;color:#172923;font:16px/1.65 system-ui}b{letter-spacing:3px}h1{font-size:30px;margin:36px 0 4px}p{color:#52625b;margin:0 0 24px}label{display:block;font-weight:600;margin:16px 0 6px}input,button,select{font:inherit;border:1px solid #b9c4be;border-radius:10px;padding:13px;width:100%;background:white}button{background:#125340;color:white;margin-top:22px;font-weight:600}button:disabled{opacity:.6}small{display:block;color:#516459;margin-top:14px}output{display:block;margin-top:16px;font-weight:bold}</style>
<b>墨时  /  EINK</b><h1>连接家里的 Wi-Fi</h1><p>使用 2.4 GHz 网络。连接成功后，墨水屏将自动校准北京时间。</p>
<form method="post" action="/join" id="join"><label for="ssid">网络名称</label><select id="net" aria-label="附近的无线网络"><option value="">手动输入网络名称</option></select><input style="margin-top:8px" placeholder="或输入隐藏网络名称" required id="ssid" name="ssid" maxlength="32" autocapitalize="off" spellcheck="false" autocomplete="off"><label for="pw">Wi-Fi 密码</label><input id="pw" type="password" name="pw" maxlength="63" autocomplete="off" placeholder="开放网络可留空"><button>连接并校时</button></form>
<output aria-live="polite"></output><small>提交后设备会关闭热点，连接成功才保存。失败时请按屏幕提示重连。</small>
<script>
const f=document.querySelector('form'),o=document.querySelector('output'),b=document.querySelector('button');
const net=document.getElementById('net'),ssid=document.getElementById('ssid');
net.onchange=()=>{ssid.value=net.value;ssid.style.display=net.value?'none':'block'};
fetch('/nearby').then(r=>r.text()).then(t=>{for(const n of t.split('\n'))if(n)net.add(new Option(n,n))}).catch(()=>{});
f.onsubmit=async e=>{e.preventDefault();b.disabled=true;o.textContent='正在连接，请稍候…';
try{const r=await fetch('/join',{method:'POST',body:new URLSearchParams(new FormData(f))});o.textContent=await r.text();if(r.ok){f.reset();f.hidden=true;document.querySelector('small').hidden=true}else b.disabled=false}
catch{b.disabled=false;o.textContent='热点连接已断开。请查看墨水屏；若仍在配网页，请重连热点后重试。'}};
</script></html>)HTML";
static uint8_t failureCode=0;
bool connectTo(const Config &v){
  failureCode=0;
  auto events=WiFi.onStationModeDisconnected([](const WiFiEventStationModeDisconnected& e){
    failureCode=e.reason;
    Serial.printf("STA disconnect reason=%u\n",failureCode);
  });
  WiFi.setAutoReconnect(false);
  WiFi.begin(v.ssid,v.password);
  uint32_t start=millis();
  while(millis()-start<22000){
    if(WiFi.status()==WL_CONNECTED && WiFi.SSID()==v.ssid && WiFi.localIP()!=IPAddress(0,0,0,0))return true;
    if(failureCode && millis()-start>6000 && WiFi.status()!=WL_CONNECTED)break;
    delay(80);
  }
  WiFi.disconnect(false,false);
  return false;
}
bool portal(){
  WiFi.mode(WIFI_STA);
  WiFi.disconnect(false,false);
  delay(200);
  String nearby;
  int count=WiFi.scanNetworks();
  for(int i=0;i<count && nearby.length()<1800;i++){
    String id=WiFi.SSID(i);
    if(id.length()&&id.indexOf('\n')<0&&id.indexOf('\r')<0&&("\n"+nearby).indexOf("\n"+id+"\n")<0)nearby+=id+"\n";
  }
  WiFi.scanDelete();
  Serial.printf("AP scan total=%d\n",count);
  char suffix[7],pin[11],name[16];
  snprintf(suffix,sizeof suffix,"%06u",unsigned(secureRandom(1000000)));
  snprintf(name,sizeof name,"Eink-%s",suffix);
  for(int i=0;i<10;i++)pin[i]='0'+secureRandom(10);
  pin[10]=0;
  int failure=0;
  for(int attempt=0;attempt<3;attempt++){
  WiFi.mode(WIFI_AP);
  if(!WiFi.softAP(name,pin,1,0,1)){Serial.println("AP failure");return false;}
  ui::setupPage(suffix,pin);
  if(failure)ui::bitmap(0,0,400,44,failure==1?noNetwork:failure==2?wrongKey:failure==3?saveFailed:joinFailed);
  if(!panel::refresh(false)){WiFi.softAPdisconnect(true);return false;}
  DNSServer dns;dns.start(53,"*",WiFi.softAPIP());
  ESP8266WebServer web(80);
  bool submitted=false;
  Config candidate;
  web.on("/nearby",HTTP_GET,[&](){
    web.sendHeader("Cache-Control","no-store");web.send(200,"text/plain; charset=utf-8",nearby);
  });
  web.on("/",HTTP_GET,[&](){
    web.sendHeader("Cache-Control","no-store");web.send_P(200,"text/html; charset=utf-8",form);
  });
  web.onNotFound([&](){
    web.sendHeader("Location","http://192.168.4.1/");web.send(302,"text/plain","");
  });
  web.on("/join",HTTP_POST,[&](){
    auto answer=[&](int code,const char *msg){Serial.printf("AP POST status=%d\n",code);web.sendHeader("Cache-Control","no-store");web.send(code,"text/plain; charset=utf-8",msg);};
    String id=web.arg("ssid"),pw=web.arg("pw");
    if(web.client().localIP()!=WiFi.softAPIP() || web.hostHeader()!="192.168.4.1"){answer(403,"请用设备热点打开 192.168.4.1");return;}
    if(!id.length()||id.length()>32||pw.length()>63||(pw.length()&&pw.length()<8)||
       strlen(id.c_str())!=id.length()||strlen(pw.c_str())!=pw.length()){
      answer(400,"名称须为 1–32 字节，密码须为 8–63 字节或留空。");return;
    }

    id.toCharArray(candidate.ssid,sizeof candidate.ssid);
    pw.toCharArray(candidate.password,sizeof candidate.password);
    submitted=true;
    answer(202,"设备已收到。热点将关闭，请等待约 30 秒。若屏幕提示失败，请重新连接热点。");
  });
  web.begin();
  Serial.println("AP READY 192.168.4.1 (300 s)");
  uint32_t started=millis();
  while(!submitted && millis()-started<300000){
    dns.processNextRequest();web.handleClient();delay(5);
  }
  if(submitted)delay(2000);
  web.stop();dns.stop();WiFi.softAPdisconnect(true);
  if(!submitted){Serial.println("AP timeout");return false;}
  WiFi.mode(WIFI_STA);delay(300);
  if(connectTo(candidate)){
    if(saveConfig(candidate)){Serial.println("AP saved");return true;}
    failure=3;
    WiFi.disconnect(false,false);
  }else failure=failureCode==201?1:(failureCode==202||failureCode==15||failureCode==204)?2:4;
  Serial.printf("AP retry type=%d\n",failure);
  }
  return false;
}
