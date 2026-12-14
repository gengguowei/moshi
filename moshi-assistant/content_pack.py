"""MSHI v1. Offsets are relative to the content partition, never the application."""
import datetime as dt
import struct
from zlib import crc32

from library import keyword, preview

BASE = 0xD4000
CAPACITY = 0xFC000 - BASE
COUNTS = dict(words=1000, idioms=500, history=366, facts=500)
HEADER = struct.Struct('<4sIII4HII')
INDEX = struct.Struct('<II')
START = HEADER.size + INDEX.size * sum(COUNTS.values())


def row_crc(package_id, index, descriptor, raw):
    return crc32(struct.pack('<III', package_id, index, descriptor)+raw)


def build(db):
    rows = {(r['bank'],r['pos']):r for r in db.execute('SELECT * FROM entries')}
    records = []
    for bank,count in COUNTS.items():
        seen = set()
        for i in range(count):
            row = rows.pop((bank,i),None)
            if row is None:
                raise ValueError(f'{bank} 缺少第 {i+1} 条')
            if bank=='history' and row['stamp']!=(dt.date(2024,1,1)+dt.timedelta(days=i)).strftime('%m%d'):
                raise ValueError(f'历史日期错位：{i+1}')
            text=row['body']
            key=keyword(bank,text)
            if key in seen:
                raise ValueError(f'{bank} 重复条目：{i+1}')
            seen.add(key)
            preview(bank,text)
            records.append(text.encode('utf8'))
    if rows:
        raise ValueError('存在未识别的栏目或位置')
    content_id=crc32(b'\0'.join(records))
    index=bytearray()
    data=bytearray()
    for i,raw in enumerate(records):
        descriptor=(len(raw)<<24) | (START+len(data))
        index.extend(INDEX.pack(descriptor,row_crc(content_id,i,descriptor,raw)))
        data.extend(raw)
    data.extend(bytes(-len(data)%4))
    payload=index+data
    size=HEADER.size+len(payload)
    if size>CAPACITY:
        raise ValueError(f'超出 160 KiB 内容区 {size-CAPACITY} 字节，请精简后重试')
    header=HEADER.pack(b'MSHI',1,size,content_id,*COUNTS.values(),crc32(payload),0)[:28]
    result=header+struct.pack('<I',crc32(header))+payload
    if decode(result)!=records:
        raise ValueError('内容包回读不一致')
    return result


def decode(blob):
    if not START<len(blob)<=CAPACITY or len(blob)%4:
        raise ValueError('内容包大小异常')
    magic,version,size,code,*counts,payload_crc,header_crc=HEADER.unpack_from(blob)
    if (magic!=b'MSHI' or version!=1 or size!=len(blob) or counts!=list(COUNTS.values())
            or crc32(blob[:28])!=header_crc or crc32(blob[32:])!=payload_crc):
        raise ValueError('格式、版本或 CRC 不匹配')
    records=[]
    offset=START
    for i in range(sum(counts)):
        desc,check=INDEX.unpack_from(blob,32+i*8)
        length=desc>>24
        raw=blob[offset:offset+length]
        if (desc&0xffffff!=offset or not 1<=length<=127 or len(raw)!=length or b'\0' in raw
                or row_crc(code,i,desc,raw)!=check):
            raise ValueError(f'记录 {i} 损坏')
        raw.decode('utf8')
        records.append(raw)
        offset+=length
    if blob[offset:]!=bytes(-offset%4) or crc32(b'\0'.join(records))!=code:
        raise ValueError('内容标识或尾部填充异常')
    return records


def identifier(blob):
    return f'{HEADER.unpack_from(blob)[3]:08X}'
