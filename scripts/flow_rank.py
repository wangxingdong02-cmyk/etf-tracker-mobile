"""V3.1: dated NAV estimates and coverage-aware rankings, independent of V2 tables."""
import argparse
import concurrent.futures
import datetime as dt
import json
import math
import re
import sqlite3
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'数据库/etf.db'
START='2023-12-29'
EXTENDED={'588060':'科创50ETF广发','159949':'创业板50ETF华安'}
EXTRA={'159530':'机器人ETF易方达','562500':'机器人ETF华夏'}
EXCLUDED={'159001','159003','159005'}
SOURCE='东方财富历史单位净值'
EVIDENCE=json.loads((ROOT/'scripts/flow_evidence.json').read_text(encoding='utf8'))

def valid(v):
    return isinstance(v,(float,int)) and math.isfinite(v) and v>0
def share(v):
    return isinstance(v,(float,int)) and math.isfinite(v) and v>=0
def core_codes():
    return {x['code']:x['name'] for x in json.loads((ROOT/'证据/站点二_config.json').read_text(encoding='utf8'))['watchlist']}
def dates_of(db):
    days=list(db.execute("SELECT date,count(DISTINCT exch) FROM shares GROUP BY date ORDER BY date"))
    end=next((i for i in range(len(days)-1,-1,-1) if days[i][1]==2),-1)
    return [d for d,_ in days[:end+1]] if end>=0 else []
def eligible(code,name):
    # Scope: ETF codes in the existing exchange share feeds, excluding money funds and LOFs.
    return bool(re.fullmatch(r'(?:15[89]\d{3}|5\d{5})',code)) and not code.startswith(('501','502','519')) and code not in EXCLUDED and not any(x in (name or '') for x in ('货币','快线','快钱','LOF'))
def snapshot(db,dates):
    if len(dates)<2:return {},{}
    day,prev=dates[-1],dates[-2]
    latest={c:(n,s) for c,n,s in db.execute("SELECT code,name,shares_yi FROM shares WHERE date=?",(day,)) if eligible(c,n)}
    prior=dict(db.execute("SELECT code,shares_yi FROM shares WHERE date=?",(prev,)))
    return latest,prior
def ensure(db):
    db.execute('CREATE TABLE IF NOT EXISTS nav_daily(date TEXT NOT NULL,code TEXT NOT NULL,nav REAL NOT NULL,source TEXT NOT NULL,PRIMARY KEY(date,code))')
def nav_table(db, start):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='nav_daily'").fetchone():return {}
    return {(c,d):(v,s) for d,c,v,s in db.execute('SELECT date,code,nav,source FROM nav_daily WHERE date>=?',(start,)) if valid(v)}
def seed(db):
    # Verified dated quotes, not inferred from the requested ranking. Never overwrite API results.
    ensure(db)
    for c, records in EVIDENCE['nav'].items():
        for d, x in records.items():
            if db.execute('SELECT 1 FROM shares WHERE date=? AND code=?',(d,c)).fetchone():
                db.execute('INSERT OR IGNORE INTO nav_daily VALUES(?,?,?,?)',(d,c,x['value'],x['url']))
    db.commit()
def nav_pages(code,start,end):
    from supplement import get
    out={}
    # The provider may return fewer rows than requested. Read pages until the date boundary,
    # empty page, or repeated page; never treat a prior-day NAV as the requested date.
    seen=set()
    for page in range(1,9):
        obj=get('https://api.fund.eastmoney.com/f10/lsjz',fundCode=code,pageIndex=page,
                pageSize=100,startDate=start,endDate=end).json()
        data=obj.get('Data') or {}
        rows=data.get('LSJZList') or []
        if not rows:break
        sig=tuple(str(x.get('FSRQ')) for x in rows)
        if sig in seen:break
        seen.add(sig)
        for x in rows:
            d=x.get('FSRQ','')
            if not re.fullmatch(r'20\d{2}-\d{2}-\d{2}',d) or not start<=d<=end:continue
            # Some responses include a code; validate it whenever present.
            if x.get('FCODE') and str(x['FCODE'])!=code:continue
            try:v=float(x['DWJZ'])
            except (ValueError,TypeError,KeyError):continue
            if valid(v):out[d]=v
        if min(sig)<=start or start==end:break
        time.sleep(.12)
    return out
def market_backfill_tasks(db, dates, have, skip):
    """Collect missing dated NAV only when adjacent reported shares actually changed.
    Order recent windows before older ones, and exclude already scheduled watch ETFs.
    A missing session is never bridged; the resulting amount would not be a daily flow.
    """
    day=dates[-1]
    indices={d:i for i,d in enumerate(dates)}
    end=dt.date.fromisoformat(day)
    windows={}
    previous_code=None
    previous_date=None
    previous_shares=None
    for c,n,d,v in db.execute(
        'SELECT code,name,date,shares_yi FROM shares WHERE date>=? AND date<=? ORDER BY code,date',
        (START,day)):
        if c not in skip and c==previous_code and eligible(c,n) and d!=day and (
            indices.get(d,-2)==indices.get(previous_date,-4)+1
        ) and share(v) and valid(previous_shares) and v!=previous_shares and (c,d) not in have:
            block=(end-dt.date.fromisoformat(d)).days//120
            key=(block,c)
            lo,hi=windows.get(key,(d,d))
            windows[key]=(min(lo,d),max(hi,d))
        previous_code,previous_date,previous_shares=c,d,v
    return [(c,lo,hi) for (block,c),(lo,hi) in sorted(windows.items())]

def collect(db, budget=720):
    dates=dates_of(db)
    if len(dates)<2:return
    ensure(db);seed(db)
    day=dates[-1];latest,prior=snapshot(db,dates);have=nav_table(db,START)
    watch={**core_codes(),**EXTENDED,**EXTRA}
    wanted=[]
    # Latest coverage first. Unchanged shares produce exactly zero without a quote.
    changed=[c for c,(_,s) in latest.items() if share(s) and share(prior.get(c)) and s!=prior[c]]
    changed.sort(key=lambda c:(c not in watch,-abs(latest[c][1]-prior[c]),c))
    wanted += [(c,day,day) for c in changed if (c,day) not in have]
    # Core historical backfill is independent of the original VWAP history.
    for c in watch:
        available=set(d for d, in db.execute('SELECT date FROM shares WHERE code=? AND date>=? AND date<=?',(c,START,day)))
        missing=sorted(d for d in available if (c,d) not in have and d!=day)
        # Date windows avoid unbounded pagination. Start with recent dates.
        while missing:
            end=missing[-1];lo=(dt.date.fromisoformat(end)-dt.timedelta(days=119)).isoformat()
            start=max(START,lo)
            wanted.append((c,start,end))
            missing=[d for d in missing if d<start]
    # All eligible ETFs now have individual share/flow charts. Backfill their NAV
    # progressively, using the same dated source and existing time budget.
    market=market_backfill_tasks(db,dates,have,watch)
    # Reserve a share of each batch for broader history after the most important
    # latest-day quotes. Otherwise a large daily queue could starve backfill forever.
    priority,wanted_rest=wanted[:144],wanted[144:]
    wanted=priority
    from itertools import zip_longest
    for primary,historical in zip_longest(
        (wanted_rest[i:i+18] for i in range(0,len(wanted_rest),18)),
        (market[i:i+6] for i in range(0,len(market),6)),fillvalue=[]):
        wanted.extend(primary);wanted.extend(historical)
    deadline=time.monotonic()+budget
    def request(task):
        c,lo,hi=task
        if time.monotonic()>=deadline:return c,{}
        try:
            data=nav_pages(c,lo,hi)
            return c,data
        except Exception as exc:
            print('NAV',c,lo,hi,type(exc).__name__,flush=True)
            return c,{}
        finally:time.sleep(.25)
    # Checkpoint each batch; a timeout or partial failure cannot erase prior dates.
    count=0
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for i in range(0,len(wanted),24):
            if time.monotonic()>=deadline:break
            for c,values in pool.map(request,wanted[i:i+24]):
                db.executemany('INSERT OR REPLACE INTO nav_daily VALUES(?,?,?,?)',
                               [(d,c,v,SOURCE) for d,v in values.items()])
                count+=len(values)
            db.commit()
            if i%120==0:print('NAV collection',i,'/',len(wanted),'dated rows',count,flush=True)
    current=nav_table(db,day)
    available=sum((c,day) in current for c in changed)
    print('NAV latest changed coverage',day,available,'/',len(changed),'rows updated',count,flush=True)

def calc(code,date,s,prev,nav,price):
    delta=s-prev if share(s) and valid(prev) else None
    note=None
    jump=delta is not None and prev>0 and abs(delta/prev)>=.5
    evidence=EVIDENCE['changes'].get(code,{}).get(date)
    confirmed=bool(jump and evidence and abs(delta-evidence['delta'])<=evidence['tolerance'])
    pending=bool(jump and not confirmed)
    if delta is None:note='缺相邻日份额'
    elif pending:note='份额异常待核'
    elif confirmed:note='大额变动已媒体交叉核对'
    value=lambda p: (0 if delta==0 else round(delta*p,5) if delta is not None and valid(p) else None)
    navvalue=value(nav);avgvalue=value(price)
    return dict(delta=round(delta,5) if delta is not None else None,nav=nav if valid(nav) else None,
                price=price if valid(price) else None,flow=navvalue,average=avgvalue,pending=pending,
                note=note,evidence=evidence['url'] if confirmed else None)

def generate(db):
    dates=dates_of(db)
    if len(dates)<2:return dict(date=None,previous=None,rows=[],history=[],watch=[])
    day,prev=dates[-1],dates[-2]
    latest,prior=snapshot(db,dates)
    navs=nav_table(db,START)
    quotes={(c,d):(v if valid(v) else p,'成交均价' if valid(v) else '收盘价') for d,c,p,v in
            db.execute('SELECT date,code,close,vwap FROM kline WHERE date>=?',(START,))}
    core=core_codes()
    names={**core,**EXTENDED,**EXTRA}
    rows=[]
    for c,(name,s) in latest.items():
        nav,source=navs.get((c,day),(None,None))
        price,basis=quotes.get((c,day),(None,None))
        r=calc(c,day,s,prior.get(c),nav,price)
        r.update(code=c,name=names.get(c,name),shares=s,prior=prior.get(c),source=source,
                 price_basis=basis,group='核心18只' if c in core else '扩展宽基' if c in EXTENDED else '其他ETF')
        rows.append(r)
    # Neither delisted/missing-day funds nor a preceding one-exchange-only date may be silently zero-filled.
    missing_today=sum(c not in latest for c,n in db.execute('SELECT code,name FROM shares WHERE date=?',(prev,)) if eligible(c,n))
    # Independent same-basket histories. Strict date-specific NAV; no price fallback.
    watch=[]
    hist_days=[d for d in dates if d>=START]
    for c,name in names.items():
        sh=dict(db.execute('SELECT date,shares_yi FROM shares WHERE code=? AND date>=?',(c,START)))
        hist=[]
        for i,d in enumerate(hist_days):
            a=navs.get((c,d),(None,None))[0];px=quotes.get((c,d),(None,None))[0]
            r=calc(c,d,sh.get(d),sh.get(hist_days[i-1]) if i else None,a,px)
            hist.append([None,None] if r['pending'] else [r['flow'],r['average']])
        watch.append(dict(code=c,name=name,group='core' if c in core else 'wide' if c in EXTENDED else 'other',series=hist))
    def aggregate(which,basis,i):
        selected=[x['series'][i][basis] for x in watch if x['group'] in which]
        cov=sum(x is not None for x in selected)
        return [round(sum(selected),5) if cov==len(selected) else None,cov,len(selected)]
    history=[dict(date=d,core=[aggregate({'core'},b,i) for b in (0,1)],
                  wide=[aggregate({'core','wide'},b,i) for b in (0,1)]) for i,d in enumerate(hist_days) if d>= '2024-01-02']
    # Align chart's individual rows to its date range.
    offset=len(hist_days)-len(history)
    for x in watch:x['series']=x['series'][offset:]
    rows.sort(key=lambda x:x['code'])
    print('Flow ranking',day,'scope',len(rows),'NAV available',sum(r['flow'] is not None for r in rows),
          'IV pending',sum(r['pending'] for r in rows),'prev',prev)
    return dict(date=day,previous=prev,rows=rows,history=history,watch=watch,missing_today=missing_today)
def individual_histories(db, folder, obj, batch_size=64):
    """Write bounded, lazy-loaded per-ETF shards using the same trade dates as ranking.
    Shares and amounts are independent: no NAV is needed to draw reported shares.
    Every missing value is null, never zero or a forward-filled estimate.
    """
    dates=dates_of(db)
    days=[d for d in dates if d>=START]
    labels=[x['date'] for x in obj['history']]
    if not labels:return {}
    ix={d:i for i,d in enumerate(days)}
    offset=len(days)-len(labels)
    names={r['code']:r['name'] for r in obj['rows']}
    names.update({r['code']:r['name'] for r in obj['watch']})
    has_nav=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='nav_daily'").fetchone()
    nav_select='n.nav' if has_nav else 'NULL'
    nav_join='LEFT JOIN nav_daily n ON n.date=s.date AND n.code=s.code' if has_nav else ''
    query=f"""SELECT s.code,s.name,s.date,s.shares_yi,{nav_select},k.close,k.vwap
          FROM shares s LEFT JOIN kline k ON k.date=s.date AND k.code=s.code
          {nav_join} WHERE s.date>=? AND s.date<=? ORDER BY s.code,s.date"""
    from itertools import groupby
    dest=folder/'history'
    dest.mkdir(exist_ok=True)
    index={}
    chunk={}
    part=0
    def flush():
        nonlocal part
        if not chunk:return
        filename=f'{part:03d}.json'
        (dest/filename).write_text(json.dumps(chunk,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
        for c in chunk:index[c]['file']=filename
        chunk.clear()
        part+=1
    for c,records in groupby(db.execute(query,(days[0],days[-1])),key=lambda r:r[0]):
        records=list(records)
        if not eligible(c,records[-1][1]):continue
        sh=[None]*len(days)
        flow={}
        avg={}
        pending=[]
        for _,_,d,v,nav,close,vwap in records:
            i=ix.get(d)
            if i is None:continue
            sh[i]=v if share(v) else None
            if i<offset:continue
            r=calc(c,d,sh[i],sh[i-1] if i else None,nav,vwap if valid(vwap) else close)
            j=i-offset
            if r['pending']:pending.append(j)
            else:
                if r['flow'] is not None:flow[j]=r['flow']
                if r['average'] is not None:avg[j]=r['average']
        latest_name=names.get(c) or records[-1][1] or c
        index[c]={'name':latest_name}
        chunk[c]={'shares':sh[offset:],'prior':sh[offset-1] if offset else None,
                  'flow':flow,'average':avg,'pending':pending}
        if len(chunk)>=batch_size:flush()
    flush()
    return index

def build(folder):
    with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True) as db:
        obj=generate(db)
        obj['individual']=individual_histories(db,folder,obj)
    (folder/'data.js').write_text('window.ETF_FLOWS='+json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':'))+';',encoding='utf8')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--budget',type=int,default=720)
    args=p.parse_args()
    with sqlite3.connect(DB) as db:collect(db,args.budget)
