import ctypes
import datetime as dt
from pathlib import Path
import re
import sqlite3
import unicodedata

from probe import APP, BANKS, RESOURCES
import os, sys

ROOT = RESOURCES
if getattr(sys,'frozen',False):
    location = Path(sys.executable).parent
    ROOT = location if (location/'library.sqlite3').exists() else Path(os.environ['LOCALAPPDATA'])/'MoshiAssistant'
    ROOT.mkdir(parents=True,exist_ok=True)
LABELS = dict(words='每日单词', idioms='每日成语', history='那年今日', facts='冷知识')
MINUTES = dict(words=10, idioms=20, history=30, facts=50)
BJ = dt.timezone(dt.timedelta(hours=8))
font = (APP/'include/p0_font.h').read_text('utf8')
GLYPHS = set(map(int, re.search(r'ids14.*?{(.*?)};', font).group(1).split(',')))
render = ctypes.CDLL(str(RESOURCES/'preview.dll')).render
render.argtypes = [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p]
render.restype = ctypes.c_int


def position(bank, when):
    # Firmware indexes by local calendar days and hours since 1970.
    days = (when.date()-dt.date(1970, 1, 1)).days
    if bank == 'history':
        return when.date().replace(year=2024).timetuple().tm_yday-1
    return (days*24+when.hour if bank == 'facts' else days) % BANKS[bank][-1]


def preview(bank, text, when=None):
    if not text.strip() or text != text.strip():
        raise ValueError('请输入正文，首尾不能有空格')
    if len(text.encode()) > 127:
        raise ValueError('正文超过 127 字节，请精简')
    missing = ''.join(dict.fromkeys(c for c in text if ord(c) not in GLYPHS))
    if missing:
        raise ValueError('字库不支持：'+repr(missing[:10]))
    pixels = ctypes.create_string_buffer(15000) if when else None
    epoch = int(when.replace(minute=MINUTES[bank], second=0, tzinfo=BJ).timestamp()) if when else 0
    lines = render(epoch, LABELS[bank].encode(), text.encode(), pixels)
    if not lines:
        raise ValueError('正文超出显示范围，请精简至两行以内。')
    return lines, pixels.raw if pixels else None


def keyword(bank, text):
    if bank in ('words','idioms'):
        key, _, meaning = text.partition(' · ')
        if not key.strip() or not meaning.strip():
            raise ValueError('请按「词条 · 释义」填写')
        return key.strip().casefold()
    return text


def identity(bank, text):
    key = unicodedata.normalize('NFKC', keyword(bank,text)).casefold()
    return ''.join(c for c in key if c.isalnum())


def remember(db, bank, text, source):
    db.execute('INSERT OR IGNORE INTO seen(bank,identity,body,source) VALUES(?,?,?,?)',
               (bank,identity(bank,text),text,source))


def open_db(path=ROOT/'library.sqlite3'):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute("""CREATE TABLE IF NOT EXISTS entries(
            bank TEXT, pos INTEGER, stamp TEXT, original TEXT, body TEXT, term TEXT,
            PRIMARY KEY(bank,pos), UNIQUE(bank,term))""")
        if not db.execute('SELECT 1 FROM entries LIMIT 1').fetchone():
            for bank in LABELS:
                rows = (APP/'assets/p2'/f'{bank}.txt').read_text('utf-8-sig').splitlines()
                for i, body in enumerate(rows):
                    stamp = ''
                    if bank == 'history':
                        stamp, body = body.split(' ',1)
                        if stamp != (dt.date(2024,1,1)+dt.timedelta(days=i)).strftime('%m%d'):
                            raise ValueError('历史日期顺序异常')
                    preview(bank, body)
                    db.execute('INSERT INTO entries VALUES (?,?,?,?,?,?)',
                               (bank,i,stamp,body,body,keyword(bank,body)))
        for bank in LABELS:
            count = BANKS[bank][-1]
            if tuple(db.execute('SELECT count(*),min(pos),max(pos) FROM entries WHERE bank=?',
                                (bank,)).fetchone()) != (count,0,count-1):
                raise ValueError('本地库不完整：'+LABELS[bank])
        db.execute("""CREATE TABLE IF NOT EXISTS seen(
            bank TEXT, identity TEXT, body TEXT, source TEXT,
            recorded TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(bank,identity))""")
        for r in db.execute('SELECT bank,original,body FROM entries'):
            remember(db,r['bank'],r['original'],'P4')
            if r['original']!=r['body']:
                remember(db,r['bank'],r['body'],'本地编辑')
    return db


def save(db, entry, text):
    with db:
        update_entry(db,entry,text,'本地编辑')


def update_entry(db, entry, text, source):
    bank = entry['bank']
    preview(bank,text)
    term = keyword(bank,text)
    try:
        updated = db.execute('UPDATE entries SET body=?,term=? WHERE bank=? AND pos=? AND body=?',
                             (text,term,bank,entry['pos'],entry['body']))
    except sqlite3.IntegrityError:
        raise ValueError('本栏目已有相同的词条或正文。') from None
    if not updated.rowcount:
        raise ValueError('此条目已在其他窗口修改，请重新打开后再编辑。')
    total = db.execute('SELECT sum(length(cast(body as blob))+1) FROM entries WHERE bank=?',
                       (bank,)).fetchone()[0]
    if total >= 65536:
        raise ValueError('本栏目已超出容量限制，请缩短正文。')
    remember(db,bank,text,source)


def query(db, bank, search='', changed=False):
    rows = db.execute('SELECT * FROM entries WHERE bank=? AND (?=0 OR body<>original) ORDER BY pos',
                      (bank, changed))
    term=search.strip().casefold()
    if bank=='history' and re.fullmatch(r'\d{2}/\d{2}',term):
        term=term.replace('/','')
    return [r for r in rows if term in (r['stamp']+' '+r['body']).casefold()]
