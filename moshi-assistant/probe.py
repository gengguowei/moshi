"""Read-only inspector for the released Moshi P4 image."""
import argparse
from contextlib import contextmanager
import datetime as dt
import json
from pathlib import Path
import struct
import sys

RESOURCES = Path(__file__).resolve().parent
APP = (RESOURCES if getattr(sys,'frozen',False) else RESOURCES.parent) / 'eink-app'
SIZE, CRC = 939120, 509947409
# Data offset, payload bytes, uint16 index offset, count in the P4 release.
BANKS = {
    'words': (507904, 35498, 543402, 1000),
    'idioms': (474518, 32386, 506904, 500),
    'history': (454304, 19481, 473786, 366),
    'facts': (422870, 30434, 453304, 500),
}


def validate(image, size=SIZE, checksum=CRC, release='P4'):
    if len(image) != size or struct.unpack_from('<II', image, 0x1010) != (size, checksum):
        raise ValueError(f'不是已支持的 {release} 发布镜像，拒绝套用固定偏移')
    # Arduino ESP8266 eboot CRC (non-reflected, no final XOR).
    crc = 0xffffffff
    for byte in image[:0x1010] + bytes(8) + image[0x1018:]:
        crc ^= byte << 24
        for _ in range(8):
            crc = ((crc << 1) & 0xffffffff) ^ (0x04c11db7 if crc & 0x80000000 else 0)
    if crc != checksum or f'MOSHI 1.2.0-{release} '.encode() not in image:
        raise ValueError('应用 CRC 或版本不匹配')


def extract(image, name):
    start, size, index, count = BANKS[name]
    offsets = struct.unpack_from(f'<{count}H', image, index) + (size,)
    lines = []
    for i, (a, b) in enumerate(zip(offsets, offsets[1:])):
        raw = image[start+a:start+b]
        if (i == 0 and a != 0) or not 2 <= b-a <= 128 or b > size or raw.count(0) != 1 or raw[-1]:
            raise ValueError(f'{name} 索引或终止符异常：{i}')
        text = raw[:-1].decode('utf8')
        if name == 'history':
            day = dt.date(2024, 1, 1) + dt.timedelta(days=i)
            text = f'{day:%m%d} {text}'
        lines.append(text)
    return lines


def ports():
    from serial.tools import list_ports
    return [p.device for p in list_ports.comports() if (p.vid, p.pid) == (0x1a86, 0x7523)]


@contextmanager
def connect(port, after_reset=None):
    import esptool
    if port not in ports():
        raise ValueError(f'{port} 未检测到 CH340')
    esp = esptool.detect_chip(port, connect_attempts=3)
    try:
        chip = esp.get_chip_description()
        if chip != 'ESP8266EX':
            raise ValueError(f'芯片不匹配：{chip}')
        esp = esp.run_stub()
        capacity = esptool.detect_flash_size(esp)
        if capacity != '4MB':
            raise ValueError(f'容量不匹配：{capacity}')
        esp.change_baud(460800)
        yield esp
    finally:
        try:
            if after_reset:
                esp._port.baudrate=115200
                esp._port.reset_input_buffer()
            esp.hard_reset()
            if after_reset:
                after_reset(esp._port)
        finally:
            esp._port.close()


def read_device(port):
    with connect(port) as esp:
        header = esp.read_flash(0x1000, 0x1000)
        if struct.unpack_from('<II', header, 16) != (SIZE, CRC):
            raise ValueError('设备应用头不匹配 P4，停止读取')
        return esp.read_flash(0, SIZE), dict(port=port, chip='ESP8266EX', flash='4MB')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--list', action='store_true')
    mode.add_argument('--port', type=str.upper, help='复位设备，只读应用区')
    mode.add_argument('--image', type=Path)
    parser.add_argument('--out', type=Path, help='导出到新目录')
    args = parser.parse_args()
    if args.list:
        print('CH340 候选（未确认设备身份）：', ', '.join(ports()) or '无')
        return
    if args.out and args.out.exists():
        raise ValueError('导出目录已存在，请使用新目录')
    if args.image:
        image, source = args.image.read_bytes(), {'file': args.image.name}
    else:
        image, source = read_device(args.port)
    validate(image)
    report = dict(source=source, firmware='1.2.0-P4', size=SIZE, crc8266=f'{CRC:08X}',
                  free_before_config=0xfc000-SIZE, banks={})
    records = {}
    for name, (_, size, _, count) in BANKS.items():
        lines = records[name] = extract(image, name)
        path = APP / 'assets/p2' / (name + '.txt')
        match = lines == path.read_text('utf-8-sig').splitlines() if path.exists() else None
        report['banks'][name] = dict(count=count, text_bytes=size, index_bytes=count*2,
                                     matches_local=match)
    result = json.dumps(report, indent=2, ensure_ascii=False)
    print(result)
    if args.out:
        args.out.mkdir(parents=True)
        for name, lines in records.items():
            (args.out / (name+'.txt')).write_text('\n'.join(lines)+'\n', encoding='utf8')
        (args.out / 'report.json').write_text(result+'\n', encoding='utf8')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        sys.exit(f'检查失败：{error}')
