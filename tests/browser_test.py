"""Browser regression on synthetic fixture only. Requires playwright + Chromium."""
import contextlib
import hashlib
import json
import re
import shutil
import tempfile
import http.server
import os
import subprocess
import threading
from pathlib import Path
from urllib.parse import quote, unquote
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw):super().__init__(*a,directory=str(ROOT),**kw)
    def log_message(self,*a):pass
    def send_head(self):
        # Deployments can occur within a single second in this fixture. Avoid the
        # simple HTTP server's mtime-only 304 for changed release files.
        if 'If-Modified-Since' in self.headers:
            del self.headers['If-Modified-Since']
        return super().send_head()
    def end_headers(self):
        self.send_header('Cache-Control','no-store')
        super().end_headers()
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
BASE=f"http://127.0.0.1:{server.server_port}/site/"
GJD=BASE+quote('国家队站')+'/'
IND=BASE+quote('行业站')+'/'
def no_overflow(page):
    sizes=page.evaluate('[document.documentElement.scrollWidth,innerWidth]')
    assert sizes[0]<=sizes[1]+2,sizes
def ready(page):
    page.wait_for_function("navigator.serviceWorker.controller !== null",timeout=60000)
    page.wait_for_function("document.querySelector('.etf-mobile-status [role=status]').textContent.includes('完整离线快照已就绪')",timeout=60000)
try:
  with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM'),args=['--no-sandbox'])
    for device in ['iPhone 13','iPad (gen 7)','Pixel 7']:
      ctx=browser.new_context(**p.devices[device])
      page=ctx.new_page()
      errors=[]
      page.on('pageerror',lambda exc:(print('page error:',exc,flush=True),errors.append(str(exc))))
      page.goto(BASE);ready(page);no_overflow(page)
      assert page.locator('.etf-mobile-nav').is_visible()
      page.locator('.etf-mobile-nav a').nth(1).click()
      page.wait_for_url(GJD)
      page.wait_for_function("document.querySelectorAll('#tbl tbody tr').length===18")
      no_overflow(page)
      # The chart must recover after a missing quote, without pretending the gap was zero.
      page.wait_for_function("document.querySelector('#chartTotal canvas') !== null")
      assert page.evaluate('''()=>{
          const chart=echarts.getInstanceByDom(document.querySelector('#chartTotal'));
          const option=chart.getOption(), flow=DATA.agg.flow.slice(DATA.start_index);
          const gap=flow.indexOf(null), cum=option.series[1].data;
          let sum=0;
          if(gap<1 || gap>=flow.length-1 || !option.series[1].name.includes('仅完整日')) return false;
          for(let i=0;i<flow.length;i++){
            if(flow[i]===null){if(cum[i]!==null) return false;}
            else {sum+=flow[i]; if(Math.abs(cum[i]-Math.round(sum*100)/100)>1e-8) return false;}
          }
          const tip=option.tooltip[0].formatter([{axisValue:DATA.dates[DATA.start_index+gap],
            dataIndex:gap, marker:'', seriesName:'区间累计', value:'-'}]);
          return Number.isFinite(cum[gap+1]) && !tip.includes('NaN') && tip.includes('缺失')
            && document.querySelector('#totalCoverage').textContent.includes('缺失 1 个交易日');
      }''')
      print(device,'cumulative resumes after missing historical price, incomplete marked PASS',flush=True)
      page.locator('#tbl th.sortable').first.click()
      page.locator('#ranges button').first.click()
      # Exercise a restored national page with no generated fullscreen controls.
      page.evaluate("document.querySelectorAll('.chart-tools').forEach(el=>el.remove())")
      open_chart=page.locator('.etf-max').first
      open_chart.scroll_into_view_if_needed()
      orig=page.viewport_size
      def landscape(selector,rotated):
          page.wait_for_function('''([sel,rotation])=>{
            const stage=document.querySelector('.etf-stage'), el=document.querySelector(sel);
            return stage && el && stage.dataset.turn===rotation && el.clientWidth>el.clientHeight
              && el.clientWidth>=innerWidth*.94 && el.clientHeight>175
              && Math.abs(echarts.getInstanceByDom(el).getWidth()-el.clientWidth)<3;
          }''',arg=[selector,rotated])
          assert page.locator('.etf-exit').is_visible()
          assert not page.locator('.etf-mobile-nav').is_visible()
      open_chart.tap()
      landscape('.etf-stage #chartTotal','90')
      page.locator('[aria-label=放大时间轴]').tap()
      page.wait_for_function("echarts.getInstanceByDom(document.querySelector('#chartTotal')).getOption().dataZoom[0].start>0")
      page.locator('[aria-label=翻转横屏方向]').tap()
      landscape('.etf-stage #chartTotal','-90')
      page.set_viewport_size(dict(width=orig['height'],height=orig['width']))
      landscape('.etf-stage #chartTotal','0')
      page.locator('.etf-bar button',has_text='重置').tap()
      page.wait_for_function("echarts.getInstanceByDom(document.querySelector('#chartTotal')).getOption().dataZoom[0].start===0")
      page.locator('.etf-exit').tap()
      assert page.locator('.etf-viewer').count()==0
      assert page.locator('.panel #chartTotal').is_visible()
      page.set_viewport_size(orig)
      open_chart.tap()
      landscape('.etf-stage #chartTotal','90')
      page.locator('.etf-exit').tap()
      assert page.locator('.etf-mobile-nav').is_visible()
      print(device,'national landscape, flip, zoom, orientation change and exit PASS',flush=True)
      page.locator('.etf-mobile-nav a').nth(2).click()
      page.wait_for_url(IND)
      page.wait_for_function("Object.keys(_charts).length>=3")
      no_overflow(page)
      select=page.locator('.cat:visible .etf-mobile-components select')
      select.select_option(index=1)
      assert page.locator('.cat:visible .etf-component-list').inner_text()
      page.locator('.cat:visible .etf-mobile-tools button').first.click()
      assert page.locator('.cat:visible .etf-touch-locked').count()==1
      page.locator('.cat:visible .etf-mobile-tools button').first.click()
      page.locator('.cat:visible .etf-mobile-tools button').nth(2).click()
      landscape('.etf-stage .chart','90')
      page.locator('.etf-exit').tap()
      assert page.locator('.etf-viewer').count()==0
      # Verify all lazy category shards even for categories never opened before offline.
      ready(page);ctx.set_offline(True)
      page.reload()
      page.wait_for_function("Object.keys(_charts).length>=3")
      for i in range(page.locator('#tabs button').count()):
        btn=page.locator('#tabs button').nth(i)
        cid=btn.get_attribute('data-cid')
        btn.click()
        page.wait_for_function("(cid)=>window.CHARTS_DATA&&window.CHARTS_DATA[cid]&&_charts[cid+'_c1']",arg=cid)
      page.locator('.etf-mobile-nav a').first.click();page.wait_for_url(BASE)
      page.locator('.etf-mobile-nav a').nth(1).click();page.wait_for_url(GJD)
      assert page.locator('#tbl tbody tr').count()==18
      # The previous direct link must now behave just like a normal page.
      for normal in (BASE+'wide/', BASE+'national-current/', GJD):
          page.goto(normal)
          page.wait_for_selector('#chartTotal canvas')
          assert page.locator('.etf-viewer').count()==0
          assert page.locator('.etf-mobile-nav').is_visible()
          no_overflow(page)
          page.locator('.etf-direct').tap()
          landscape('.etf-stage #chartTotal','90')
          page.locator('.etf-exit').tap()
          assert page.locator('.etf-viewer').count()==0
          page.reload()
          page.wait_for_selector('#chartTotal canvas')
          assert page.locator('.etf-viewer').count()==0
      print(device,'normal portrait on open and reload; landscape only on tap, including old link PASS',flush=True)
      # New ranking must be available in the complete offline release without changing old pages.
      page.locator('.etf-flow-entry').click()
      page.wait_for_url(BASE+'fund-flows/')
      page.wait_for_selector('#history canvas')
      no_overflow(page)
      assert '不是完整市场排名' in page.inner_text('#coverage')
      page.locator('#query').fill('588060')
      assert '588060' in page.inner_text('#rank')
      assert '缺当日净值' not in page.inner_text('#rank')
      page.locator('#query').fill('')
      page.locator('#limit').select_option('30')
      page.locator('#out').tap()
      assert page.locator('#out').get_attribute('aria-pressed')=='true'
      page.locator('#basis').select_option('average')
      page.locator('#basis').select_option('flow')
      page.locator('#basket').select_option('wide')
      page.locator('#ticker').select_option('588060')
      page.wait_for_function("document.querySelector('#dailyRows tr') && !document.querySelector('#historyTable').hidden")
      assert page.evaluate("echarts.getInstanceByDom(document.querySelector('#history')).getOption().series[1].name==='总份额'")
      assert '总份额' in page.inner_text('.daily-table')
      assert page.locator('#ticker option').count()>100
      page.locator('#historyMode').select_option('cumulative')
      page.wait_for_function("echarts.getInstanceByDom(document.querySelector('#history')).getOption().series[1].name==='已覆盖日累计'")
      page.locator('#historyMode').select_option('shares')
      page.wait_for_function("echarts.getInstanceByDom(document.querySelector('#history')).getOption().series[1].name==='总份额'")
      page.locator('#older').tap()
      assert '31–' in page.inner_text('#dayPage')
      page.locator('#newer').tap()
      # Choose a non-watch ETF whose share series is available without a NAV quote.
      ordinary=page.evaluate("Object.keys(window.ETF_FLOWS.individual).find(c=>!window.ETF_FLOWS.watch.some(w=>w.code===c))")
      page.locator('#ticker').select_option(ordinary)
      page.wait_for_function("!document.querySelector('#historyTable').hidden")
      assert page.evaluate("echarts.getInstanceByDom(document.querySelector('#history')).getOption().series[1].data.some(Number.isFinite)")
      page.locator('#query').fill('588060')
      page.locator('#rank .detail-chart').tap()
      page.wait_for_function("!document.querySelector('#historyTable').hidden")
      assert page.locator('#ticker').input_value()=='588060'
      no_overflow(page)
      page.locator('.etf-max').tap()
      landscape('.etf-stage #history','90')
      page.locator('.etf-exit').tap()
      page.locator('.etf-mobile-nav a').nth(3).click()
      page.wait_for_selector('#bars canvas')
      no_overflow(page)
      page.locator('#flow .etf-max').first.tap()
      landscape('.etf-stage #bars','90')
      page.locator('.etf-exit').tap()
      page.locator('#period').select_option('2')
      page.fill('#query','510300')
      assert page.locator('#list details').count()==1
      page.locator('#list summary').click()
      page.wait_for_selector('.mini canvas')
      page.locator('#list .etf-max').first.tap()
      landscape('.etf-stage .mini','90')
      page.locator('.etf-exit').tap()
      page.locator('#list a').first.click()
      page.wait_for_selector('#facts article')
      assert '37,858,474,974' in page.inner_text('#facts')
      page.locator('#owner').select_option(label='汇金投资')
      assert '35,654,598,859' in page.inner_text('#facts')
      assert '37,858,474,974' not in page.inner_text('#facts')
      no_overflow(page)
      page.locator('#periods').select_option('2026-06-30')
      assert '不能据此推断' in page.inner_text('#facts')
      page.click('[data-tab=minute]')
      page.click('#refresh')
      assert '离线' in page.inner_text('#state')
      ctx.set_offline(False)
      rows=[f'2026-12-24 14:{i:02d},0,4,0,0,0,{40000 if i==30 else 10000},0' for i in range(10,31)]
      page.route('https://push2.eastmoney.com/**',lambda route: route.fulfill(
          content_type='application/json',headers={'Access-Control-Allow-Origin':'*'},
          body=json.dumps({'data':{'code':'510300','trends':rows}})))
      page.click('#refresh')
      page.wait_for_function("document.querySelector('#spikes').textContent.includes('4.00 倍')")
      assert '尾盘' in page.inner_text('#spikes')
      no_overflow(page)
      page.click('[data-tab=events]')
      page.wait_for_selector('#review article')
      no_overflow(page)
      assert not errors,errors
      print(device,'layout, controls, all 12 offline shards, navigation PASS',flush=True)
      ctx.close()
    ctx=browser.new_context(viewport={'width':1440,'height':1000})
    page=ctx.new_page();page.goto(IND)
    page.wait_for_function("Object.keys(_charts).length>=3")
    assert not page.locator('.etf-mobile-nav').is_visible()
    assert page.locator('.summary').evaluate("el=>getComputedStyle(el).gridTemplateColumns").count('px')==2
    assert not page.locator('.etf-mobile-tools').first.is_visible()
    page.goto(GJD)
    page.locator('.chart-fullscreen-btn').first.click()
    assert page.locator('.chart-panel-fullscreen').count()==1
    page.locator('.chart-fullscreen-btn').first.click()
    print('Desktop layout and original fullscreen PASS',flush=True)
    # End-to-end migration from a previously installed broken cumulative chart.
    # Serve the old verified snapshot, then replace it with the new deployment.
    with tempfile.TemporaryDirectory(prefix="upgrade-",dir=ROOT) as folder:
      root=Path(folder)
      active=root/'active'
      shutil.copytree(ROOT/'site',active)
      shutil.rmtree(active/'national-current')
      for rel in ('国家队站/index.html','wide/index.html'):
        path=active/rel
        html=path.read_text(encoding='utf8')
        good='else {acc+=v;cum.push(Math.round(acc*100)/100);}'
        assert good in html
        path.write_text(html.replace(good,
          'else if(!gapCount){acc+=v;cum.push(Math.round(acc*100)/100);}else{cum.push(null);}'),encoding='utf8')
      sw=active/'sw.js'
      src=sw.read_text(encoding='utf8')
      files=json.loads(re.search(r'const FILES = (.+);',src).group(1))
      files=[f for f in files if not f['path'].startswith('national-current/')]
      for f in files:
        f['sha256']=hashlib.sha256((active/unquote(f['path'])).read_bytes()).hexdigest()
      src=re.sub(r'const RELEASE = "[^"]+";', 'const RELEASE = "test-old-cache";',src)
      src=re.sub(r'const FILES = .+;',lambda _: 'const FILES = '+json.dumps(files)+';',src,count=1)
      sw.write_text(src.replace('await self.skipWaiting();','/* old release waited for a manual update */'),encoding='utf8')
      url=BASE.removesuffix('site/')+root.name+'/active/'
      gjd=url+quote('国家队站')+'/'
      ctx=browser.new_context(**p.devices['iPhone 13'])
      page=ctx.new_page();page.goto(gjd);ready(page)
      assert page.evaluate("echarts.getInstanceByDom(document.querySelector('#chartTotal')).getOption().series[1].data.at(-1)===null")
      active.rename(root/'old')
      shutil.copytree(ROOT/'site',active)
      # A fresh route is not intercepted by an outdated snapshot's manifest.
      page.goto(url+'national-current/')
      page.wait_for_function("Number.isFinite(echarts.getInstanceByDom(document.querySelector('#chartTotal')).getOption().series[1].data.at(-1))")
      # Wait for the launch-time update check to finish. No ACTIVATE_UPDATE
      # message or button is used -- the new worker must activate by itself.
      # The old cache was verified and active before the deployment.
      expected=re.search(r'const RELEASE = "([^"]+)"',(active/'sw.js').read_text(encoding='utf8')).group(1)
      page.wait_for_function("""expected=>new Promise(resolve=>{
        const controller=navigator.serviceWorker.controller;
        if(!controller){resolve(false);return;}
        const ch=new MessageChannel();
        const timer=setTimeout(()=>resolve(false),2000);
        ch.port1.onmessage=e=>{clearTimeout(timer);resolve(e.data.release===expected);};
        controller.postMessage('STATUS',[ch.port2]);
      })""",arg=expected,timeout=30000)
      # The wait above has already verified the exact active release.
      ready(page)
      # The ordinary route now loads from the verified new snapshot.
      page.goto(gjd)
      page.wait_for_function("""()=>{
        const el=document.querySelector('#chartTotal');
        const ch=el&&window.echarts&&echarts.getInstanceByDom(el);
        return ch&&Number.isFinite(ch.getOption().series[1].data.at(-1));
      }""",timeout=15000)
      ready(page)
      assert page.locator('.etf-viewer').count()==0
      print("iPhone old cached chart automatically upgraded; fresh URL and ordinary route PASS",flush=True)
      ctx.close()
    browser.close()
finally:
  server.shutdown()
