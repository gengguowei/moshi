<div align="center">

# 墨时 · Moshi

一块放在桌上的墨水屏。抬眼看时间，顺便学个单词。

**ESP8266EX** · **400 × 300** · **PlatformIO** · **Windows 助手**

<img src="docs/clock.png" width="47%" alt="时钟页：室温、湿度、电压和每日单词">　<img src="docs/month.png" width="47%" alt="月历页：周一开头，反白标记今天">

<sub>固件绘图代码渲染的界面预览，使用示例数据</sub>

</div>

## 桌面上的三页

- **时钟** 每分钟局刷，定时联网校准北京时间。底栏每十分钟切换农历节气、单词、成语、历史、微博热搜或冷知识；热搜不可用时改播冷知识。
- **月历** 周一开头，反白标出今天。每半小时检查一次日期，没跨日就不重绘日历。
- **室内** 每五分钟采样，显示温度、湿度和电池电压估值。两次唤醒之间进入深睡。

[墨时助手](moshi-assistant/) 可以离线编辑四个栏目，用固件同一套排版代码预览，导出带 CRC 校验的 160 KiB 以内内容包。P5 把内容和程序分区存放，换内容无需重新编译。

## 从源码运行

硬件针对 **ESP8266EX / 4 MB Flash / HINK-E042A13-A0**，引脚和屏幕参数见 [eink_stock.h](eink-app/include/eink_stock.h)。同尺寸屏幕不一定兼容。

构建环境：Windows x64、Python 3.10+（含 Tk）、PlatformIO Core，需本机安装微软雅黑、Consolas 和 Segoe UI。以下命令从仓库根目录执行：

```powershell
python -m pip install platformio "Pillow>=10"
cd eink-app
python prepare.py
pio run -c p5.ini
python tools/check.py --env p5
```

产物为 `dist/Moshi-1.2.0-P5.bin`。首次准备会生成本地字模、提醒卡和 2,366 条占位记录，保留已有的四库文本。示例用于验证排版，不含个人图库、真实内容库或设备备份。

**试用助手，无需接设备。** 安装 VS 2022 C++ 构建工具，在 x64 开发者命令行中进入仓库的 `moshi-assistant` 目录，完成上面的资源生成后执行：

```bat
python -m pip install "esptool>=4.7,<5"
build.cmd
python assistant.pyw
```

选择栏目，编辑或在线获取内容，保存后点「导出内容包」。首次运行从本地示例建库，后续修改保存在 SQLite。在线获取需要 curl.exe。

## 连接设备前

- **USB 更新只接受已验证的发布镜像。** 公开版替换了私人资源，自编译固件不匹配原版 CRC，助手会拒绝写入。仓库不附原版镜像。请勿跳过校验或将 P5 内容包直接写入 P4。
- P5 应用区止于 `0xD4000`，其后至 `0xFC000` 为内容区，接下来两个扇区以明文保存网络配置。整片备份请仅保留在本地。
- 已装机设备首次启动时，按屏幕提示加入临时热点，访问 [配网页](http://192.168.4.1) 选择 2.4 GHz Wi-Fi。复位唤醒后短按换页，长按中键约两秒重新配网。
