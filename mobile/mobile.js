(function(){
  'use strict';
  const script=document.currentScript;
  const root=new URL('.',script.src);
  const page=script.dataset.page;
  const VERSION='V3.2.0';
  const q=(s,p=document)=>p.querySelector(s);
  const make=(tag,cls,text)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(text)el.textContent=text;return el;};
  const mobile=matchMedia('(max-width: 1366px) and (pointer: coarse), (max-width: 700px)');
  const home=page==='home';
  if(home)document.body.classList.add('etf-mobile-home');
  const nav=make('nav','etf-mobile-nav');
  nav.setAttribute('aria-label','移动端导航');
  [['home','首页','./'],['gjd','国家队','国家队站/'],['industry','行业ETF','行业站/'],['research','研判','research/']].forEach(([id,label,path])=>{
    const link=make('a','',label);link.href=new URL(path,root).href;
    if(id===page||(page==='flows'&&id==='research'))link.setAttribute('aria-current','page');
    nav.append(link);
  });
  document.body.append(nav);
  if(page==='gjd'){
    const link=make('a','','查看研判与分机构持仓 →');
    const direct=make('button','etf-direct','横屏查看每日净申赎');
    direct.type='button';
    direct.onclick=()=>{
      const chart=q('#chartTotal');
      if(chart&&instance(chart))maximize(chart,direct);
    };
    q('h1').after(direct);
    link.href=new URL('research/',root).href;
    link.style.cssText='display:inline-block;color:#0969da;padding:10px 0;font-size:14px';
    direct.after(link);
    const ranking=make('a','etf-flow-entry','全市场 ETF 资金与份额走势 →');
    ranking.href=new URL('fund-flows/',root).href;
    ranking.style.cssText='display:block;color:#0969da;padding:10px 0;font-size:15px;font-weight:600';
    link.after(ranking);
    const note=q('.notice');
    if(note)note.textContent='份额变化反映全市场申赎，金额按成交均价或收盘价估算。2025 年报持仓只代表当时情况，未披露不能推断为清仓或低于特定比例。';
  }
  if(page==='home'||page==='industry'){
    const entry=make('a','etf-flow-entry','全市场 ETF 资金与份额走势 →');
    entry.href=new URL('fund-flows/',root).href;
    entry.style.cssText='display:block;color:#0969da;padding:10px 0;font-size:15px;font-weight:600';
    q('h1').after(entry);
  }
  const status=make('div','etf-mobile-status');
  const label=make('span','','正在检查离线缓存…');label.setAttribute('role','status');
  const refresh=make('button','','检查更新');refresh.type='button';
  const install=make('button','','安装到桌面');install.type='button';
  status.append(label,refresh,install);
  q('h1').insertAdjacentElement('afterend',status);
  let promptEvent=null, registration=null, ready=false, pending=false, checking=false, reloading=false;
  const updateText=()=>{
    label.textContent=VERSION+' ｜ '+(navigator.onLine?'联网':'离线 · 非实时行情')+' ｜ '+(pending?'新版本已准备好':checking?'检查中…':ready?'完整离线快照已就绪':'尚未确认完整离线缓存');
    refresh.textContent=pending?'加载新版本':'检查更新';
    status.classList.toggle('etf-update-pending',pending);
  };
  window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();promptEvent=e;});
  install.addEventListener('click',async()=>{
    if(promptEvent){await promptEvent.prompt();promptEvent=null;return;}
    alert('iPhone / iPad：Safari 分享 → 添加到主屏幕（如有“作为网页 App 打开”，请开启）。\n安卓：Chrome 菜单 → 安装应用 / 添加到主屏幕。\n首次联网打开并等待完整离线快照就绪。');
  });
  if(matchMedia('(display-mode: standalone)').matches||navigator.standalone)install.hidden=true;
  const checkCache=()=>{
    if(!navigator.serviceWorker.controller){ready=false;updateText();return;}
    const channel=new MessageChannel();
    const timer=setTimeout(()=>{channel.port1.close();ready=false;updateText();},5000);
    channel.port1.onmessage=e=>{clearTimeout(timer);channel.port1.close();ready=!!e.data.ready;updateText();};
    navigator.serviceWorker.controller.postMessage('STATUS',[channel.port2]);
  };
  const watch=worker=>{
    if(!worker)return;
    worker.addEventListener('statechange',()=>{
      if(worker.state==='installed'&&navigator.serviceWorker.controller){pending=true;checking=false;updateText();}
      if(worker.state==='redundant'){checking=false;checkCache();}
    });
  };
  if('serviceWorker' in navigator && window.isSecureContext){
    let previousController=!!navigator.serviceWorker.controller;
    navigator.serviceWorker.addEventListener('controllerchange',()=>{
      if(previousController&&!reloading){reloading=true;location.reload();return;}
      previousController=true;pending=false;checking=false;checkCache();
    });
    navigator.serviceWorker.register(new URL('sw.js',root),{updateViaCache:'none'}).then(reg=>{
      registration=reg;
      pending=!!reg.waiting&&!!navigator.serviceWorker.controller;
      watch(reg.installing);
      reg.addEventListener('updatefound',()=>{watch(reg.installing);checking=true;updateText();});
      checkCache();
      if(navigator.onLine)reg.update().catch(()=>{});
    }).catch(()=>{ready=false;label.textContent='离线缓存不可用，请使用 HTTPS 或 localhost';});
    refresh.addEventListener('click',async()=>{
      if(!registration){label.textContent='缓存服务尚未就绪';return;}
      if(registration.waiting){registration.waiting.postMessage('ACTIVATE_UPDATE');return;}
      if(!navigator.onLine){checkCache();return;}
      checking=true;updateText();
      try{await registration.update();pending=!!registration.waiting;}catch(e){}
      checking=!!registration.installing;checkCache();
    });
    window.addEventListener('online',()=>{checkCache();if(registration)registration.update().catch(()=>{});});
    window.addEventListener('offline',checkCache);
    // iOS may restore the previously suspended page instead of running scripts again.
    window.addEventListener('pageshow',()=>{if(navigator.onLine&&registration)registration.update().catch(()=>{});});
    // A failed install (for example while Pages is propagating) keeps the old verified
    // release. Retry only while this page is foregrounded and online.
    setInterval(()=>{if(!document.hidden&&navigator.onLine&&registration&&!registration.installing)
      registration.update().catch(()=>{});},60000);
    document.addEventListener('visibilitychange',()=>{if(!document.hidden){checkCache();if(navigator.onLine&&registration)registration.update().catch(()=>{});}});
  }else{
    label.textContent='离线应用需要 HTTPS 或 localhost';refresh.disabled=true;
  }
  // Desktop layout and original ECharts options stay unchanged.
  if(page==='industry'){
    document.querySelectorAll('table').forEach(table=>{
      const wrap=make('div','etf-table-scroll');wrap.tabIndex=0;wrap.setAttribute('aria-label','可横向滚动的数据表');
      table.before(wrap);wrap.append(table);
    });
    // On desktop the wrapper is transparent to layout.
    document.querySelectorAll('.cat').forEach(section=>{
      const select=make('select');select.setAttribute('aria-label','选择子类查看成分ETF');
      const box=make('div','etf-mobile-components');
      const first=make('option','','查看子类成分 ETF');first.value='';select.append(first);
      section.querySelectorAll('.stattbl tbody tr td:first-child').forEach(td=>{
        const option=make('option','',td.textContent);option.value=td.textContent;select.append(option);
      });
      const list=make('div','etf-component-list');
      select.addEventListener('change',()=>{
        list.replaceChildren();
        const items=window.ETFS&&window.ETFS[select.value];
        if(!select.value)return;
        if(!items||!items.length){list.textContent='暂无成分明细';return;}
        list.append(make('div','',items.length+' 只 · 按最新份额排序'));
        items.forEach(e=>list.append(make('div','',e.code+' '+e.name+'（'+e.ex+'）'+(e.x?' † 已无最新日数据':''))));
      });
      box.append(select,list);
      const table=q('.etf-table-scroll',section);if(table)table.after(box);
    });
  }
  // On narrow screens give the plot more space, while retaining tooltip values.
  if(page==='industry' && typeof window.renderChart==='function'){
    const original=window.renderChart;
    window.renderChart=function(el,cfg,cid){
      original(el,cfg,cid);
      if(!mobile.matches||el.clientWidth>600)return;
      const ch=window.echarts.getInstanceByDom(el);
      if(!ch)return;
      const series=ch.getOption().series.map(s=>s.endLabel?{endLabel:{width:66,overflow:'truncate',fontSize:10}}:{});
      ch.setOption({grid:{left:48,right:78},legend:{left:4,right:8},series:series});
    };
  }
  const instance=chart=>window.echarts?.getInstanceByDom(chart);
  const resize=chart=>instance(chart)?.resize();
  function zoom(chart, factor){
    const ch=instance(chart), range=ch?.getOption().dataZoom?.[0];
    if(!range)return;
    const center=(range.start+range.end)/2;
    const width=factor?Math.min(100,Math.max(1,(range.end-range.start)*factor)):100;
    const start=Math.max(0,Math.min(100-width,center-width/2));
    ch.dispatchAction({type:'dataZoom',start,end:start+width});
  }

  // Reuse the live ECharts node, so its zoom, legend selection and callbacks survive.
  let viewer=null;
  function maximize(chart, opener){
    const ch=instance(chart);
    if(!ch||viewer)return;
    const panel=chart.closest('.card,.panel');
    const title=chart.closest('details')?.querySelector('summary b')||
      panel?.querySelector('.grp-head .t,h2,h3');
    const caption=title?.firstChild?.textContent.trim()||'ETF 图表';
    const box=make('dialog','etf-viewer');
    const stage=make('div','etf-stage');
    const bar=make('div','etf-bar');
    const slot=make('div');
    slot.style.height=chart.offsetHeight+'px';
    const locked=chart.classList.contains('etf-touch-locked');
    const scrollY=window.scrollY;
    const offset=opener.getBoundingClientRect().top;
    const viewport=window.visualViewport;
    let raf=0, rotation=0, flipped=false;
    box.setAttribute('aria-label',caption+' 横屏查看');
    bar.append(make('strong','',caption));
    const action=(label,fn,name)=>{
      const b=make('button','',label);
      b.type='button';b.onclick=fn;
      if(name)b.setAttribute('aria-label',name);
      bar.append(b);
      return b;
    };
    const addedZoom=!ch.getOption().dataZoom?.length;
    if(addedZoom)ch.setOption({dataZoom:[{type:'inside',filterMode:'filter'}]});
    if(ch.getOption().dataZoom?.length){
      action('−',()=>zoom(chart,1.5),'缩小时间轴');
      action('＋',()=>zoom(chart,2/3),'放大时间轴');
      action('重置',()=>zoom(chart,0));
    }
    const flip=action('翻转',()=>{flipped=!flipped;layout();},'翻转横屏方向');
    const exit=action('退出',close);
    exit.className='etf-exit';
    function layout(){
      if(viewer!==box)return;
      const w=Math.round(viewport?.width||innerWidth),h=Math.round(viewport?.height||innerHeight);
      box.style.width=w+'px';box.style.height=h+'px';
      box.style.left=(viewport?.offsetLeft||0)+'px';
      box.style.top=(viewport?.offsetTop||0)+'px';
      const portrait=h>w;
      flip.hidden=!portrait;
      rotation=portrait?(flipped?-90:90):0;
      stage.style.width=Math.max(w,h)+'px';
      stage.style.height=Math.min(w,h)+'px';
      stage.dataset.turn=String(rotation);
      stage.style.transform='translate(-50%,-50%) rotate('+rotation+'deg)';
      resize(chart);
    }
    function schedule(){
      cancelAnimationFrame(raf);raf=requestAnimationFrame(layout);
    }
    // A locked portrait viewport rotates the canvas, but touch events use screen axes.
    function touchPosition(e){
      if(!rotation)return;
      const t=e.targetTouches[0]||e.changedTouches[0];
      if(!t)return;
      const r=chart.getBoundingClientRect();
      e.zrX=rotation===90?t.clientY-r.top:r.bottom-t.clientY;
      e.zrY=rotation===90?r.right-t.clientX:t.clientX-r.left;
    }
    const touchEvents=['touchstart','touchmove','touchend'];
    function close(){
      if(viewer!==box)return;
      viewer=null;
      cancelAnimationFrame(raf);
      window.removeEventListener('resize',schedule);
      window.removeEventListener('keydown',escape);
      window.removeEventListener('hashchange',close);
      viewport?.removeEventListener('resize',schedule);
      viewport?.removeEventListener('scroll',schedule);
      touchEvents.forEach(name=>chart.removeEventListener(name,touchPosition,true));
      ch.dispatchAction({type:'hideTip'});
      if(addedZoom)ch.setOption({dataZoom:[]},{replaceMerge:['dataZoom']});
      chart.classList.toggle('etf-touch-locked',locked);
      slot.replaceWith(chart);
      if(box.close)box.close();
      box.remove();
      document.documentElement.classList.remove('etf-viewing');
      resize(chart);
      opener.focus({preventScroll:true});
      window.scrollTo(0,opener.isConnected?window.scrollY+opener.getBoundingClientRect().top-offset:scrollY);
    }
    function escape(e){if(e.key==='Escape')close();}
    viewer=box;
    chart.before(slot);
    chart.classList.add('etf-touch-locked');
    stage.append(bar,chart);
    box.append(stage);
    document.body.append(box);
    document.documentElement.classList.add('etf-viewing');
    if(box.showModal)box.showModal();else box.setAttribute('open','');
    box.oncancel=e=>{e.preventDefault();close();};
    window.addEventListener('keydown',escape);
    window.addEventListener('hashchange',close);
    window.addEventListener('resize',schedule);
    viewport?.addEventListener('resize',schedule);
    viewport?.addEventListener('scroll',schedule);
    touchEvents.forEach(name=>chart.addEventListener(name,touchPosition,{capture:true,passive:true}));
    layout();schedule();
  }

  function controls(){
    document.querySelectorAll('.chart,.plot,.mini').forEach(chart=>{
      if(chart.dataset.etfControls||chart.closest('.etf-viewer'))return;
      if(!chart.closest('.card,.panel'))return;
      chart.dataset.etfControls='1';
      const tools=make('div','etf-mobile-tools');
      if(page==='gjd'&&!chart.closest('.panel')?.querySelector('.chart-fullscreen-btn'))tools.classList.add('etf-no-legacy');
      if(chart.classList.contains('chart')){
        const touch=make('button','','锁定图表手势');touch.type='button';touch.setAttribute('aria-pressed','false');
        touch.onclick=()=>{
          const enabled=chart.classList.toggle('etf-touch-locked');
          touch.setAttribute('aria-pressed',String(enabled));
          touch.textContent=enabled?'解锁 · 恢复滚动':'锁定图表手势';
        };
        const reset=make('button','','重置缩放');reset.type='button';
        reset.onclick=()=>zoom(chart,0);
        tools.append(touch,reset);
      }
      const full=make('button','etf-max','横屏放大');full.type='button';
      full.onclick=()=>maximize(chart,full);
      tools.append(full);
      chart.before(tools);
    });
  }
  controls();
  const dynamic=page==='gjd'?q('#groups'):page==='research'?q('#list'):null;
  if(dynamic)new MutationObserver(controls).observe(dynamic,{childList:true,subtree:true});
  const change=()=>{
    if(viewer)return;
    if(page==='industry'&&typeof window.renderCat==='function'){
      const active=q('#tabs button.active');if(active)window.renderCat(active.dataset.cid);
    }
    document.querySelectorAll('.chart').forEach(resize);
  };
  if(mobile.addEventListener)mobile.addEventListener('change',change);else if(mobile.addListener)mobile.addListener(change);
})();
