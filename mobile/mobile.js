(function(){
  'use strict';
  const script=document.currentScript;
  const root=new URL('.',script.src);
  const page=script.dataset.page;
  const q=(s,p=document)=>p.querySelector(s);
  const make=(tag,cls,text)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(text)el.textContent=text;return el;};
  const mobile=matchMedia('(max-width: 1366px) and (pointer: coarse), (max-width: 700px)');
  const home=page==='home';
  if(home)document.body.classList.add('etf-mobile-home');
  const nav=make('nav','etf-mobile-nav');
  nav.setAttribute('aria-label','移动端导航');
  [['home','首页','./'],['gjd','国家队','国家队站/'],['industry','行业ETF','行业站/'],['research','研判','research/']].forEach(([id,label,path])=>{
    const link=make('a','',label);link.href=new URL(path,root).href;
    if(id===page)link.setAttribute('aria-current','page');
    nav.append(link);
  });
  document.body.append(nav);
  if(page==='gjd'){
    const link=make('a','','查看 V3.0 研判与分机构持仓 →');
    link.href=new URL('research/',root).href;
    link.style.cssText='display:inline-block;color:#0969da;padding:10px 0;font-size:14px';
    q('h1').after(link);
    const note=q('.notice');
    if(note)note.textContent='份额变化反映全市场申赎，金额按成交均价或收盘价估算。2025 年报持仓只代表当时情况，未披露不能推断为清仓或低于特定比例。';
  }
  const status=make('div','etf-mobile-status');
  const label=make('span','','正在检查离线缓存…');label.setAttribute('role','status');
  const refresh=make('button','','检查更新');refresh.type='button';
  const install=make('button','','安装到桌面');install.type='button';
  status.append(label,refresh,install);
  q('h1').insertAdjacentElement('afterend',status);
  let promptEvent=null, registration=null, ready=false, pending=false, checking=false, reloading=false;
  const updateText=()=>{
    label.textContent=(navigator.onLine?'联网':'离线 · 非实时行情')+' ｜ '+(pending?'新版本已准备好':checking?'检查中…':ready?'完整离线快照已就绪':'尚未确认完整离线缓存');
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
  const resize=chart=>{const instance=window.echarts&&window.echarts.getInstanceByDom(chart);if(instance)instance.resize();};
  function controls(){
    document.querySelectorAll('.chart').forEach(chart=>{
      if(chart.dataset.etfControls)return;
      const panel=chart.closest('.card,.panel');if(!panel)return;
      chart.dataset.etfControls='1';
      const tools=make('div','etf-mobile-tools');
      const touch=make('button','','锁定图表手势');touch.type='button';touch.setAttribute('aria-pressed','false');
      touch.onclick=()=>{
        const enabled=chart.classList.toggle('etf-touch-locked');
        touch.setAttribute('aria-pressed',String(enabled));
        touch.textContent=enabled?'解锁 · 恢复滚动':'锁定图表手势';
      };
      const full=make('button','','最大化');full.type='button';
      full.onclick=()=>{
        const open=panel.classList.toggle('etf-chart-fullscreen');
        document.body.classList.toggle('etf-chart-open',open);
        full.textContent=open?'退出最大化':'最大化';
        setTimeout(()=>resize(chart),80);
      };
      const reset=make('button','','重置缩放');reset.type='button';
      reset.onclick=()=>{const ch=window.echarts&&window.echarts.getInstanceByDom(chart);if(ch&&ch.getOption().dataZoom?.length)ch.dispatchAction({type:'dataZoom',start:0,end:100});};
      tools.append(touch,reset);
      if(page==='industry')tools.append(full); // V2.0 already has its own fullscreen for national charts.
      chart.before(tools);
      if(page==='industry')document.addEventListener('keydown',e=>{if(e.key==='Escape'&&panel.classList.contains('etf-chart-fullscreen'))full.click();});
    });
  }
  controls();
  // National chart panels may be created by the original generator dynamically.
  if(page==='gjd'){const groups=q('#groups');if(groups)new MutationObserver(controls).observe(groups,{childList:true,subtree:true});}
  const change=()=>{if(!mobile.matches){document.querySelectorAll('.etf-chart-fullscreen').forEach(p=>p.classList.remove('etf-chart-fullscreen'));document.body.classList.remove('etf-chart-open');}if(page==='industry'&&typeof window.renderCat==='function'){const active=q('#tabs button.active');if(active)window.renderCat(active.dataset.cid);}document.querySelectorAll('.chart').forEach(resize);};
  if(mobile.addEventListener)mobile.addEventListener('change',change);else if(mobile.addListener)mobile.addListener(change);
})();
