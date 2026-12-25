"""Optional sources for V3. Do not modify any V2 collection tables."""
import concurrent.futures
import datetime as dt
import json
import re
import sqlite3
import subprocess
import time
from research import ROOT, read, universe, positive

def get(url, **params):
    import requests
    r = requests.get(url, params=params, timeout=(3,6), headers={
        'User-Agent':'Mozilla/5.0', 'Referer':'https://fundf10.eastmoney.com/'})
    r.raise_for_status()
    return r

def history(code):
    sym = ('sh' if code.startswith('5') else 'sz')+code
    obj = get('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get',
              param=sym+',day,,,65,').json()['data'][sym]
    result = {}
    for line in obj.get('day', []):
        if re.fullmatch(r'20\d\d-\d\d-\d\d',line[0]) and positive(float(line[2])):
            result[line[0]] = [float(line[2]), None, None]
    return result

def nav(code):
    rows = get('https://api.fund.eastmoney.com/f10/lsjz',fundCode=code,pageIndex=1,
               pageSize=65).json()['Data']['LSJZList']
    return {x['FSRQ']:float(x['DWJZ']) for x in rows if x.get('DWJZ') and positive(float(x['DWJZ']))}

def minutes(code):
    data = get('https://push2.eastmoney.com/api/qt/stock/trends2/get',
               secid=('1.' if code.startswith('5') else '0.')+code,ndays=1,iscr=0,
               fields1='f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13',
               fields2='f51,f52,f53,f54,f55,f56,f57,f58').json()['data']
    if data['code'] != code:
        return []
    out = []
    for row in data['trends']:
        t,_,p,_,_,_,amt,*_ = row.split(',')
        dt.datetime.strptime(t,'%Y-%m-%d %H:%M')
        if positive(float(p)) and float(amt)>=0:
            out.append([t,float(p),round(float(amt)/10000,2)])
    return out

def parse_report(content,code,period,url):
    flat = re.sub(r'\s+', '', content)
    y,m,d = map(int,period.split('-'))
    if code not in flat[:6000] or not re.search(fr'{y}年0?{m}月0?{d}日',flat[:1600]):
        return
    facts = {'url':url,'holders':[]}
    shares = re.search(r'报告期末基金份额总额(?:（份）)?([\d,]+\.\d{2})份?',flat)
    if shares:
        facts['total'] = float(shares[1].replace(',',''))
    sections = re.split('期末上市基金前十名持有人',flat)
    if len(sections)>1:
        sec=sections[-1].split('期末基金管理人')[0][:1900]
        # Only accept an unambiguous complete row, never a substring of a plan.
        names = {'中央汇金投资有限责任公司':'汇金投资','中央汇金资产管理有限责任公司':'汇金资管',
                 '北京诚通金控投资有限公司':'北京诚通金控','国新投资有限公司':'国新投资',
                 '中国诚通控股集团有限公司':'中国诚通'}
        for name,label in names.items():
            match=re.search(r'(?:10|[1-9])'+name+r'(\d{1,3}(?:,\d{3})+\.00)(\d{1,2}\.\d{2})',sec)
            if match:
                value=int(match[1][:-3].replace(',',''))
                pct=float(match[2])
                if facts.get('total') and abs(value*100/facts['total']-pct)<0.015:
                    facts['holders'].append([label,value,pct])
    return facts if facts.get('total') or facts['holders'] else None

def notices(code,old):
    obj = get('https://api.fund.eastmoney.com/f10/JJGG',
              fundcode=code,pageSize=30,pageIndex=1,type=3).json()
    found = {}
    for row in obj['Data']:
        if row.get('FUNDCODE')!=code:
            continue
        title = row['TITLE'].replace(' ','')
        m = re.search(r'(20\d\d)年(年度|中期|第[1234一二三四]季度)报告$',title)
        aid = row['ID']
        if not m or not re.fullmatch('AN[0-9]+',aid):
            continue
        end = {'年度':'12-31','中期':'06-30'}.get(m[2])
        if not end:
            end = ['03-31','06-30','09-30','12-31']['1234一二三四'.index(m[2][1])%4]
        period = m[1]+'-'+end
        if period<'2025-06-30' or period in old or period in found or period=='2025-12-31':
            continue
        url = 'https://pdf.dfcfw.com/pdf/H2_'+aid+'_1.pdf'
        pdf = get(url).content
        if not pdf.startswith(b'%PDF') or len(pdf)>18000000:
            continue
        result = subprocess.run(['pdftotext','-layout','-','-'],input=pdf,capture_output=True,timeout=10,check=True)
        fact = parse_report(result.stdout.decode('utf8'),code,period,url)
        if fact:
            found[period] = fact
        if len(found)>=2:
            break
    return found

def merge(cache, batch):
    for code,record in batch.items():
        if not re.fullmatch(r'[15]\d{5}',code):
            continue
        current=cache.setdefault(code,{})
        for key in ('reports','nav','quotes'):
            if record.get(key):
                current.setdefault(key,{}).update(record[key])
                if key!='reports':
                    current[key]={d:current[key][d] for d in sorted(current[key])[-80:]}
        incoming=record.get('minute')
        if incoming and (not current.get('minute') or incoming[-1][0]>=current['minute'][-1][0]):
            current['minute']=incoming

def save(cache):
    path=ROOT/'supplement.json'
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(cache,ensure_ascii=False,allow_nan=False),encoding='utf8')
    tmp.replace(path)
    print('Saved coverage', {k:sum(bool(v.get(k)) for v in cache.values()) for k in ('quotes','minute','nav','reports')})
    print('Minute dates',sorted({v['minute'][-1][0][:10] for v in cache.values() if v.get('minute')}))

def collect():
    import os
    oldpath=ROOT/'site_prev/research/supplement.json'
    cache = {}
    for path in [ROOT/'bootstrap-minute.json',ROOT/'bootstrap-market.json',oldpath]:
        if path.exists() and path.stat().st_size:
            merge(cache,read(path))
    if cache:
        save(cache)
    if os.getenv('GITHUB_EVENT_NAME')=='push' and any(v.get('minute') for v in cache.values()) and any(v.get('reports') for v in cache.values()):
        print('Code-only deployment reuses timestamped data')
        return
    with sqlite3.connect((ROOT/'数据库/etf.db').as_uri()+'?mode=ro',uri=True) as db:
        _, core, codes = universe(db)
    # Rotate supplementary requests, keep previous dated responses on outage.
    day=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
    def one(code):
        data = cache.setdefault(code,{})
        tasks = [('quotes',history),('nav',nav)]
        if code in core or int(code)%5==day.toordinal()%5:
            tasks.append(('minute',minutes))
        if codes.index(code)%5==day.toordinal()%5 or code=='510300':
            tasks.append(('reports',lambda c:notices(c,data.get('reports',{}))))
        for name,func in tasks:
            try:
                value=func(code)
                if value:
                    merge(cache,{code:{name:value}})
            except Exception as exc:
                print(code,name,type(exc).__name__)
            time.sleep(.18)
    with concurrent.futures.ThreadPoolExecutor(4) as executor:
        list(executor.map(one, codes))
    print('Optional coverage', {k:sum(bool(v.get(k)) for v in cache.values()) for k in ('quotes','minute','nav','reports')})
    save(cache)
if __name__=='__main__':
    collect()

