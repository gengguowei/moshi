"""P2: fetch data only, never execute remote code or unpack to disk."""
import datetime as dt
import html
import io
import json
import random
import re
import subprocess
import tarfile
import tempfile
from collections import Counter
from itertools import combinations
from pathlib import Path
from library import ROOT, identity, preview, update_entry

CATEGORIES = {
    'words': ('四级词汇','六级词汇'),
    'idioms': ('四字成语','比喻用法'),
    'history': ('当月事件','当月人物'),
    'facts': ('地理 · 面积比较','地理 · 内陆国家','文化 · 典籍用例'),
}
NPM = 'https://registry.npmjs.org/'
SOURCES = {
    'words': ('ECDICT · dsh-cet-vocab 0.2.6', NPM+'dsh-cet-vocab/-/dsh-cet-vocab-0.2.6.tgz'),
    'idioms': ('chinese-idiom-chengyu 1.1.0', NPM+'chinese-idiom-chengyu/-/chinese-idiom-chengyu-1.1.0.tgz'),
    'facts': ('mledoze/countries 5.1.0', 'https://cdn.jsdelivr.net/gh/mledoze/countries@v5.1.0/countries.json'),
}


def source(bank, category, stamp):
    if bank=='history' and stamp=='0229':
        return ('TodayInHistory · Wiki 闰日专页','https://cdn.jsdelivr.net/gh/LuoH-AN/TodayInHistory@main/Wiki/WikiJson/2-29.json')
    if bank=='history':
        month=int(stamp[:2])
        return (f'TodayInHistory · 百度 {month} 月',
                f'https://cdn.jsdelivr.net/gh/LuoH-AN/TodayInHistory@main/Baidu/BaiduJson/{month}%E6%9C%88.json')
    return SOURCES['idioms' if category=='文化 · 典籍用例' else bank]


def download(url):
    result = subprocess.run(['curl.exe','-q','-fsSL','--proto','=https','--compressed',
                             '--connect-timeout','12','--max-time','90','--max-filesize','12582912',url],
                            capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise ValueError(f'下载失败（curl {result.returncode}），请检查网络或使用缓存')
    return result.stdout


def member(data, name):
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as archive:
        item=archive.getmember('package/'+name)
        if not item.isfile() or item.size>12000000:
            raise ValueError('数据文件格式或大小异常')
        return archive.extractfile(item).read().decode('utf8')


def parse(bank, category, stamp, data):
    if bank=='words':
        js=member(data,'client.js')
        rows,_=json.JSONDecoder().raw_decode(js,js.index('[{"w"'))
        for r in rows:
            if r['b'] not in ((1,2) if category=='四级词汇' else (2,3)):continue
            definition=r['t'].replace('\\n','\n').splitlines()
            if not definition or not re.fullmatch('[a-zA-Z-]+',r['w']):continue
            gloss='、'.join(definition[0].split(', ')[:3])
            if re.fullmatch(r'[a-z]{1,6}\. [\u4e00-\u9fff、]+',gloss):
                yield '',r['w']+' · '+gloss
    elif bank=='idioms' or category=='文化 · 典籍用例':
        for r in json.loads(member(data,'src/data/idiom.json')):
            term=r['word']
            if not re.fullmatch('[一-鿿]{4}',term):continue
            if bank=='facts':
                example,_,citation=r['example'].partition('★')
                match=re.search('《([一-鿿]{2,9})》',citation)
                if match and '～' in example:
                    yield '',f'“{term}”这个说法，在《{match[1]}》里就能读到'
            else:
                gloss=r['explanation'].strip().rstrip('。')
                if category=='比喻用法' and not gloss.startswith('比喻'):continue
                if not gloss.startswith(('比喻','形容','指','表示','泛指','原指','旧指','用来')):continue
                if gloss and not re.search('[“”《》～]',gloss):
                    yield '',term+' · '+gloss
    elif bank=='history':
        month=stamp[:2]
        payload=json.loads(data)
        if stamp=='0229':
            rows=[]
            for r in payload:
                suffix={'birth':'出生：','death':'逝世：','event':''}.get(r['type'],'')
                rows.append(dict(r,title=suffix+r['content'].rstrip('。')))
            payload={'02':{'0229':rows}}
        for day,events in (payload.get(month) or payload[str(int(month))]).items():
            if not re.fullmatch(month+r'\d\d',day):continue
            for event in events:
                if event['type'] not in (('event',) if category=='当月事件' else ('birth','death')):continue
                title=html.unescape(re.sub('<[^>]+>','',event['title'])).strip()
                year=str(event['year'])
                if re.fullmatch(r'[1-9]\d{2,3}',year) and title:
                    yield day,year+'年 · '+title
    else:
        countries=[(r['area'],r['translations']['zho']['common'],r['landlocked'])
                   for r in json.loads(data) if r['unMember'] and r['area']>=1000 and 'zho' in r['translations']]
        if category=='地理 · 内陆国家':
            for area,name,inland in countries:
                if inland and area>=10000:
                    yield '',f'{name}是内陆国家，面积约为{area/10000:.1f}万平方公里'
        else:
            for (a,x,_),(b,y,_) in combinations(sorted(countries,reverse=True),2):
                ratio=a/b
                if 2<=ratio<=50 and abs(round(ratio)-ratio)<0.04:
                    yield '',f'按面积算，{x}大约相当于{round(ratio)}个{y}'


def fetch(bank, category, stamp, force=False):
    name,url=source(bank,category,stamp)
    cache=ROOT/'.cache'
    cache.mkdir(exist_ok=True)
    path=cache/url.rsplit('/',1)[1]
    cached=path.exists() and not force
    if cached:
        data=path.read_bytes()
    else:
        try:
            data=download(url)
        except ValueError:
            if bank!='history':raise
            url=url.replace('cdn.jsdelivr.net/gh/LuoH-AN/TodayInHistory@main',
                            'raw.githubusercontent.com/LuoH-AN/TodayInHistory/main')
            data=download(url)
    rows=list(parse(bank,category,stamp,data))
    if not rows:raise ValueError('未解析到该分类，请检查来源或切换分类')
    if not cached:
        with tempfile.NamedTemporaryFile(dir=cache,delete=False) as f:
            f.write(data)
        Path(f.name).replace(path)
    date=dt.datetime.fromtimestamp(path.stat().st_mtime).strftime('%Y-%m-%d')
    return rows, ('缓存' if cached else '在线')+' · '+date, name+' | '+category+' | '+date+' | '+url


def propose(entries, known, candidates, limit, include_changed=False):
    bank=entries[0]['bank']
    pool=list(candidates)
    random.shuffle(pool)
    targets=[r for r in entries if include_changed or r['body']==r['original']]
    by_date={r['stamp']:r for r in targets}
    if bank=='history':
        priority={r['stamp']:i for i,r in enumerate(targets)}
        pool.sort(key=lambda item:priority.get(item[0],len(targets)))
    used=set(known)
    stats=Counter()
    proposals=[]
    for stamp,text in pool:
        if len(proposals)>=limit or not targets:break
        if bank=='history' and stamp not in by_date:continue
        try:
            key=identity(bank,text)
            if key in used:
                stats['重复']+=1
                continue
            lines,_=preview(bank,text)
            if not key:raise ValueError('没有有效文字')
        except ValueError as error:
            stats['缺字' if '字库' in str(error) else '格式或超长']+=1
            continue
        target=by_date.pop(stamp) if bank=='history' else targets.pop(0)
        used.add(key)
        proposals.append((target,text,lines))
    order={r['pos']:i for i,r in enumerate(entries)}
    proposals.sort(key=lambda p:order[p[0]['pos']])
    return proposals,stats


def apply_batch(db, selected, origin):
    with db:
        db.execute('BEGIN IMMEDIATE')
        for entry,text,_ in selected:
            bank=entry['bank']
            if db.execute('SELECT 1 FROM seen WHERE bank=? AND identity=?',
                          (bank,identity(bank,text))).fetchone():
                raise ValueError('候选内容已经使用，请重新获取')
            update_entry(db,entry,text,origin)
