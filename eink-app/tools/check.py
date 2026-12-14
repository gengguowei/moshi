from pathlib import Path
import argparse,runpy,struct,shutil
parser=argparse.ArgumentParser()
parser.add_argument('--env',choices=('desk','p1','p2','p3','p4','p5'),default='desk')
env=parser.parse_args().env
version={'desk':'1.1.4','p1':'1.2.0-P1','p2':'1.2.0-P2','p3':'1.2.0-P3','p4':'1.2.0-P4','p5':'1.2.0-P5'}[env]
root=Path(__file__).resolve().parents[1]
fw=root/'.pio/build'/env/'firmware.bin'
data=fw.read_bytes()
size,checksum=struct.unpack_from('<II',data,0x1010)
assert size==len(data)<(0xd4000 if env=='p5' else 0xfc000)
sdk=Path.home()/'.platformio/packages/framework-arduinoespressif8266/tools/elf2bin.py'
assert runpy.run_path(str(sdk))['crc8266'](data[:0x1010]+bytes(8)+data[0x1018:])==checksum
assert f'MOSHI {version} '.encode() in data and b'192.168.4.1' in data
shutil.copyfile(fw,root/'dist'/f'Moshi-{version}.bin')
print('CRC and partition bounds OK:',size)
