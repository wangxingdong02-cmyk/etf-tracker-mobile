"""V3 research panel. Read-only access to the original market database."""
import json
import math
import sqlite3
from pathlib import Path
from statistics import mean
from flow_rank import EXTENDED, EXTRA, EVIDENCE, nav_table

ROOT = Path(__file__).resolve().parents[1]
BASE = '2025-12-31'
EVENTS = {
    '2024-02-06': 'https://www.huijin-inv.cn/huijin-inv/c100077/2024-02/1002262.shtml',
    '2025-04-07': 'https://www.huijin-inv.cn/huijin-inv/SC20252/2025-04/1002841.shtml',
}
MID = 'https://www.sse.com.cn/disclosure/fund/announcement/c/new/2026-08-29/510300_20260829_2Q86.pdf#page=60'
MID_RECORD = {'url': MID, 'holders': [], 'total': 18914887690}
def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def universe(db):
    reports = read(ROOT/'scripts/disclosures.json')
    core = {it['code']: it for it in read(ROOT/'证据/站点二_config.json')['watchlist']}
    # New index products are candidates only. A product name is never a holder.
    candidates = dict(db.execute("""SELECT code,name FROM shares WHERE date=
        (SELECT date FROM shares GROUP BY date HAVING count(DISTINCT exch)=2 ORDER BY date DESC LIMIT 1) AND (name LIKE '%国新%' OR name LIKE '%诚通%')"""))
    return reports, core, sorted(set(reports) | set(core) | set(candidates) | set(EXTENDED) | set(EXTRA))

def total(values):
    return round(sum(values), 5) if values and None not in values else None

def positive(v):
    return v is not None and math.isfinite(v) and v > 0

def series(dates, shares, prices, navs, code=None):
    rows = []
    prev = None
    for d in dates:
        s = shares.get(d)
        close, vwap, turnover = prices.get(d, (None, None, None))
        nav = navs.get(d)
        px = vwap if positive(vwap) else close
        kind = '均价' if positive(vwap) else '收盘'
        if not positive(px):
            px, kind = nav, '净值'
        delta = round(s-prev, 6) if positive(s) and positive(prev) else None
        # A discontinuity is not proof of a split. Quarantine until verified.
        jump = delta is not None and abs(delta/prev) >= 0.5
        evidence=EVIDENCE['changes'].get(code,{}).get(d)
        confirmed=bool(jump and evidence and abs(delta-evidence['delta'])<=evidence['tolerance'])
        if jump and not confirmed:
            delta = None
        flow = round(delta*px, 5) if delta is not None and positive(px) else None
        rows.append(dict(date=d, shares=s, delta=delta, jump=jump and not confirmed, confirmed_jump=confirmed, flow=flow,
                         price=px, basis=kind if positive(px) else None, nav=nav,
                         amount=turnover, rate=100*delta/prev if delta is not None else None))
        prev = s
    return rows

def signal(data, i):
    day = [rows[i] for rows in data]
    rates = [r['rate'] for r in day if r['rate'] is not None]
    volumes = []
    for rows in data:
        hist = [x['amount'] for x in rows[i-20:i]]
        a = rows[i]['amount']
        if positive(a) and len(hist)==20 and all(map(positive,hist)):
            volumes.append(a/mean(hist))
    breadth = sum(v>0 for v in rates)
    rate = mean(rates) if len(rates)==len(data) else None
    prior = []
    for j in range(max(0,i-90),i):
        vals = [rows[j]['rate'] for rows in data]
        if None not in vals:
            prior.append(mean(vals))
    prior=prior[-60:]
    rank = (round(100*sum(v < rate for v in prior)/len(prior),1)
            if rate is not None and len(prior)==60 else None)
    volume = round(mean(volumes),2) if len(volumes)==len(data) else None
    label = '样本不足'
    if rank is not None:
        if rate>0 and rank>=90 and breadth*3>=len(day)*2:
            label = '同步放量申购' if volume is not None and volume>=1.5 else '集中净申购'
        elif rate<0 and rank<=10 and sum(v<0 for v in rates)*3>=len(day)*2:
            label = '集中净赎回'
        else:
            label = '未见集中异动'
    return dict(label=label, rank=rank, plus=breadth, n=len(rates), volume=volume,
                rate=rate, date=day[0]['date'])

def generate(db, extra):
    reports, core, codes = universe(db)
    dates = [r[0] for r in db.execute("""SELECT date FROM shares WHERE date >= '2023-01-01'
             GROUP BY date ORDER BY date""")]
    common = db.execute("SELECT date FROM shares GROUP BY date HAVING count(distinct exch)=2 ORDER BY date DESC LIMIT 1").fetchone()
    dates = [d for d in dates if common and d<=common[0]]
    if len(dates)<21:
        raise ValueError('缺少可对齐的沪深份额历史')
    items, panel = [], []
    dated_nav = nav_table(db,dates[0])
    for code in codes:
        rows = db.execute('SELECT date,shares_yi,name FROM shares WHERE code=? ORDER BY date',(code,)).fetchall()
        shares = {d:s for d,s,_ in rows}
        prices = {d:(p,w,a) for d,p,w,a in db.execute('SELECT date,close,vwap,amount_yi FROM kline WHERE code=?',(code,))}
        ext = extra.get(code,{})
        for d, row in ext.get('quotes',{}).items():
            prices.setdefault(d,row)
        navs=dict(ext.get('nav',{}))
        navs.update({d:dated_nav[(code,d)][0] for d in dates if (code,d) in dated_nav})
        hist = series(dates,shares,prices,navs,code)
        if code in core:
            panel.append(hist)
        facts = dict(ext.get('reports',{}))
        if code in reports:
            facts[BASE] = reports[code]
        if code=='510300':
            prefix='https://www.sse.com.cn/disclosure/fund/announcement/c/new/'
            facts.update({
                '2024-06-30': {'url':prefix+'2024-08-31/510300_20240831_CHUN.pdf',
                               'holders':[['汇金投资',35654598859,58.70],['汇金资管',728041500,1.20],['北京诚通金控',395895276,0.65]]},
                '2024-12-31': {'url':prefix+'2025-03-31/510300_20250331_07Z1.pdf#page=72',
                               'holders':[['汇金投资',35654598859,39.89],['汇金资管',26621328344,29.78]]},
                '2025-06-30': {'url':prefix+'2025-08-30/510300_20250830_9SZQ.pdf#page=58',
                               'holders':[['汇金投资',35654598859,37.91],['汇金资管',37858474974,40.26],['北京诚通金控',144386370,0.15]]},
                '2026-06-30': MID_RECORD})
        obj = core.get(code,{})
        items.append(dict(code=code, name=obj.get('name') or EXTENDED.get(code) or EXTRA.get(code) or (rows[-1][2] if rows else code),
                     group=obj.get('index','扩展观察'), reports=facts,
                     minute=ext.get('minute',[]), today=hist[-1],
                     deltas=[total([x['delta'] for x in hist[-w:]]) for w in (1,5,20)],
                     flows=[total([x['flow'] for x in hist[-w:]]) for w in (1,5,20)],
                     trend=[x['shares'] for x in hist[-61:]]))
    review = []
    for date, url in EVENTS.items():
        if date not in dates:
            continue
        i = dates.index(date)
        eligible=[x for x in panel if x[i]['rate'] is not None and
                  sum(r['rate'] is not None for r in x[max(0,i-90):i])>=60]
        sample=eligible if len(eligible)>=len(panel)*.8 else panel
        review.append(dict(signal(sample,i),url=url))
    return dict(dates=dates[-61:],items=items,core=len(core),signal=signal(panel,len(dates)-1),
                history=review, daily=[total([row[i]['flow'] for row in panel]) for i in range(max(0,len(dates)-60),len(dates))])

def build(folder):
    with sqlite3.connect((ROOT/'数据库/etf.db').as_uri()+'?mode=ro',uri=True) as db:
        data = generate(db,read(folder/'supplement.json') if (folder/'supplement.json').exists() else {})
    (folder/'market.js').write_text('window.MARKET='+json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))+';', encoding='utf-8')
    print('Research:',len(data['items']),data['signal'], 'events', data['history'])

