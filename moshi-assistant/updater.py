"""Moshi USB updater. No arbitrary addresses or unknown application images."""
import argparse
import datetime as dt
import io
import os
from pathlib import Path
import struct
import time
from types import SimpleNamespace

import content_pack as pack
import probe
from library import ROOT, preview, keyword

P5=(816992,2898329432)
P4=(probe.SIZE,probe.CRC)
BACKUPS=ROOT/'backups'


def release():
    app=(probe.APP/'dist/Moshi-1.2.0-P5.bin').read_bytes()
    probe.validate(app,*P5,'P5')
    return app


def checked(blob):
    rows=iter(pack.decode(blob))
    for bank,count in pack.COUNTS.items():
        seen=set()
        for _ in range(count):
            text=next(rows).decode()
            preview(bank,text)
            key=keyword(bank,text)
            if key in seen:
                raise ValueError('内容包存在重复条目')
            seen.add(key)
    return blob


def snapshot(esp,app,log,repair=False):
    log('正在读取设备并核对固件版本…')
    header=struct.unpack_from('<II',esp.read_flash(4096,4096),16)
    if header==P4:
        old=esp.read_flash(0,probe.SIZE)
        probe.validate(old)
        log('固件版本：1.2.0-P4    内置内容：2,366 条')
        return old
    if header!=P5 or esp.read_flash(0,len(app))!=app:
        raise ValueError('无法确认固件版本。仅支持墨时 1.2.0-P4 和 1.2.0-P5。')
    raw=esp.read_flash(pack.BASE,pack.CAPACITY)
    if len(raw)!=pack.CAPACITY:
        raise IOError('内容区回读长度不符')
    try:
        blob=checked(raw[:pack.HEADER.unpack_from(raw)[2]])
    except ValueError:
        if not repair:
            raise ValueError('内容校验失败。请选择“恢复备份”，打开此设备的 .mshi 备份文件。') from None
        log('已确认 P5 应用，原内容损坏，将从指定备份修复')
        return None
    log('固件版本：1.2.0-P5    内容版本：'+pack.identifier(blob)+'    共 2,366 条')
    return blob


def write(esp,address,data,log):
    import esptool
    if address==0:
        if len(data)==probe.SIZE:
            probe.validate(data)
        else:
            probe.validate(data,*P5,'P5')
        log('正在安装并验证固件，请勿断开连接。')
    elif address==pack.BASE:
        checked(data)
        log('正在写入并验证内容包 '+pack.identifier(data)+'，请勿断开连接。')
    else:
        raise ValueError('禁止写入非目标区域')
    stream=io.BytesIO(data)
    stream.name='moshi'
    esp.WRITE_FLASH_ATTEMPTS=1
    esptool.write_flash(esp,SimpleNamespace(addr_filename=[(address,stream)],compress=True,
        flash_size='keep',flash_mode='keep',flash_freq='keep',encrypt=False,encrypt_files=None,
        erase_all=False,force=False,no_stub=False,no_compress=False))
    if esp.read_flash(address,len(data))!=data:
        raise IOError('设备中的数据与写入内容不一致')
    log(('固件' if address==0 else '内容包')+f'校验通过，共 {len(data):,} 字节。')


def persist(path,data):
    with path.open('xb') as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    if path.read_bytes()!=data:
        raise IOError('备份校验失败')


def transfer(esp,app,target,log,folder,restore=None,stage=None):
    folder.mkdir(parents=True,exist_ok=True)
    marker=folder/'pending'
    if marker.exists():
        recovery,*flags=marker.read_text('utf8').splitlines()
        if not restore or restore.name!=recovery or restore.resolve().parent!=folder.resolve():
            raise ValueError('上次写入中断，请先恢复 '+recovery)
        if stage:stage(3,'恢复备份')
        previous=restore.read_bytes()
        if restore.suffix=='.bin':
            probe.validate(previous)
            if esp.read_flash(0,len(previous))!=previous:
                write(esp,0,previous,log)
            else:
                log('设备应用与 P4 备份逐字节相同，无需重写')
        else:
            checked(previous)
            if esp.read_flash(0,len(app))!=app:
                if flags!=['app']:
                    raise ValueError('应用不匹配，禁止恢复内容区')
                write(esp,0,app,log)
            write(esp,pack.BASE,previous,log)
        marker.unlink()
        return previous
    if restore:
        if restore.resolve().parent!=folder.resolve():
            raise ValueError('请选择本机对应的备份')
        target=restore.read_bytes()
        if restore.suffix=='.bin':
            probe.validate(target)
        else:
            checked(target)
    elif target is not None:
        checked(target)
    old=snapshot(esp,app,log,restore is not None and restore.suffix=='.mshi')
    if stage:stage(3,'恢复备份' if restore else '检查设备内容' if target is None else '备份与更新')
    if old is None:
        persist(marker,restore.name.encode('utf8'))
        write(esp,pack.BASE,target,log)
        marker.unlink()
        return target
    if target is None:return old
    if target==old:
        log('设备内容与所选内容一致，无需更新。')
        return old
    migrate=len(old)==probe.SIZE
    stamp=dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    name=stamp+('-P4.bin' if migrate else '-'+pack.identifier(old)+'.mshi')
    persist(folder/name,old)
    log('已创建并验证备份：'+name)
    persist(marker,(name+('\napp' if len(target)==probe.SIZE else '')).encode('ascii'))
    try:
        if len(target)==probe.SIZE:
            write(esp,0,target,log)
        else:
            if migrate:
                write(esp,0,app,log)
            write(esp,pack.BASE,target,log)
    except Exception as error:
        log('更新未完成，正在恢复备份…')
        try:
            if not migrate and len(target)==probe.SIZE:
                write(esp,0,app,log)
            write(esp,0 if migrate else pack.BASE,old,log)
        except Exception as failure:
            raise RuntimeError(f'连接或恢复失败，请重接原设备并恢复 {name}：{failure}') from error
        marker.unlink()
        raise RuntimeError(f'更新失败，原版本已恢复：{error}') from error
    marker.unlink()
    return target


def run(port,target=None,restore=None,log=print,stage=None):
    app=release()
    expected=None
    def boot(serial):
        if not expected:return
        if stage:stage(4,'确认设备已启动')
        log('正在等待设备重启并检查内容…')
        serial.timeout=0.5
        end=time.monotonic()+12
        version=False
        while time.monotonic()<end:
            line=serial.readline().decode('utf8','ignore').strip()
            if 'MOSHI 1.2.0-' in line:
                version=('MOSHI 1.2.0-'+expected[0]+' ') in line
                if version:log('设备已重启，固件版本为 1.2.0-'+expected[0]+'。')
                if version and expected[0]=='P4':return
            if line.startswith('MSHI '):
                if version and line==f'MSHI {expected[1]} sample=1':
                    log(f'内容包 {expected[1]} 已生效，四个栏目均通过抽查。')
                    return
                break
        raise RuntimeError('数据校验通过，但未能确认设备启动。请重新检测设备。')
    log('正在连接 '+port+'，请保持设备供电。')
    with probe.connect(port,boot) as esp:
        folder=BACKUPS/bytes(esp.read_mac()).hex()
        log('设备容量：4 MB    备份文件夹尾号：'+folder.name[-4:])
        if stage:stage(2,'核对固件和内容')
        result=transfer(esp,app,target,log,folder,restore,stage)
        expected=('P4',None) if len(result)==probe.SIZE else ('P5',pack.identifier(result))
    log('设备已正常启动，可以断开 USB 连接。')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',required=True)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--inspect',action='store_true')
    mode.add_argument('--install',type=Path)
    mode.add_argument('--restore',type=Path)
    args=parser.parse_args()
    run(args.port,args.install.read_bytes() if args.install else None,args.restore,
        lambda line:print('>> '+line,flush=True))
