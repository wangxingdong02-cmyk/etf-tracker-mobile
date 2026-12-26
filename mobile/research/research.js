(()=>{
'use strict';
const M=window.MARKET, $=id=>document.getElementById(id);
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const num=(v,d=2)=>Number.isFinite(v)?v.toFixed(d):'—';
const sign=v=>Number.isFinite(v)?'<span class="'+(v>0?'up':v<0?'down':'')+'">'+(v>0?'+':'')+num(v)+'</span>':'<span class="muted">—</span>';
const sum=v=>v.length&&v.every(Number.isFinite)?v.reduce((a,b)=>a+b,0):null;
const link=(url,label)=>'<a target="_blank" rel="noopener noreferrer" href="'+esc(url)+'">'+label+' ↗</a>';
const block=(title,v)=>'<div><small>'+title+'</small><b>'+v+'</b></div>';
const items=M.items,core=items.filter(x=>x.group!=='扩展观察'), sig=M.signal;
$('asof').textContent='沪深份额截至 '+sig.date+' · 核心 '+core.length+' 只 · 共 '+items.length+' 只';
$('signal').textContent=sig.label;
$('factors').innerHTML=block('份额增加',sig.plus+' / '+sig.n)+block('60 日分位',sig.rank===null?'—':num(sig.rank,1)+'%')+block('成交额倍数',sig.volume===null?'—':num(sig.volume)+'×');
$('note').textContent='有效份额 '+sig.n+' / '+M.core+' 只。'+(sig.volume===null?'成交额历史不完整，暂不判断放量。':'')+'这些信号只能说明市场申赎，无法确认汇金当天是否交易。';
$('kpis').innerHTML=[1,5,20].map((w,i)=>block(i?'近 '+w+' 日':'当日',sign(sum(core.map(x=>x.flows[i]))))).join('');
function plot(el,labels,values,line=false,minute=false){
  const chart=echarts.getInstanceByDom(el)||echarts.init(el);
  chart.setOption({animation:false,grid:{top:12,bottom:32,left:4,right:10,containLabel:true},
    tooltip:{trigger:'axis',confine:true,renderMode:'richText',formatter:rows=>rows.map(x=>x.name+'  '+num(x.value, line?4:2)).join('\n')},
    xAxis:{type:'category',data:labels,axisLabel:{hideOverlap:true,formatter:x=>x.length===10?x.slice(5):x}},
    yAxis:{type:'value',scale:true,splitNumber:3,splitLine:{lineStyle:{color:'#edf2f8'}}},
    series:[{type:line?'line':'bar',showSymbol:false,data:values,itemStyle:{color:line||minute?'#176dc2':x=>x.value>0?'#d44851':'#198562'},areaStyle:line?{opacity:.08}:undefined}]},true);
}
plot($('bars'),M.dates.slice(-M.daily.length),M.daily);
const label='<div class="record"><div>基金 / 指数</div><span>增减·亿份</span><span>估算·亿元</span></div>';
function render(){
  const period=+$('period').value;
  const key=$('sort').value;
  const query=$('query').value.trim().toLowerCase();
  const filtered=items.filter(x=>(x.name+x.code+x.group).toLowerCase().includes(query));
  const compare=(a,b)=>a===null?b===null?0:1:b===null?-1:key==='out'?a-b:b-a;
  const value=x=>key==='deltas'?x.deltas[period]:x.flows[period];
  filtered.sort((a,b)=>key==='code'?a.code.localeCompare(b.code):compare(value(a),value(b)));
  $('count').textContent='监控清单 · '+filtered.length;
  const grouped=[...new Set(core.map(x=>x.group))].map(name=>{
    const subset=core.filter(x=>x.group===name);
    return {name,delta:sum(subset.map(x=>x.deltas[period])),flow:sum(subset.map(x=>x.flows[period]))};
  });
  $('groups').innerHTML=label+grouped.sort((a,b)=>(b.flow??-Infinity)-(a.flow??-Infinity)).map(x=>'<div class="record"><div>'+esc(x.name)+'</div>'+sign(x.delta)+sign(x.flow)+'</div>').join('');
  $('list').querySelectorAll('.mini').forEach(el=>echarts.getInstanceByDom(el)?.dispose());
  $('list').innerHTML=label+filtered.map(x=>{
    const r=x.today;
    const gap=r.price&&r.nav?' · 估价偏离净值 '+num((r.price/r.nav-1)*100)+'%':'';
    return '<details data-code="'+x.code+'"><summary class="record"><div><b>'+esc(x.name)+'</b><small>'+x.code+' · '+esc(x.group)+'</small></div>'+sign(x.deltas[period])+sign(x.flows[period])+'</summary>'+
      '<p>总份额 '+num(r.shares,4)+' 亿份 · 当日成交额 '+num(r.amount)+' 亿元<br>当日'+(r.basis||'价格')+' '+num(r.price,4)+' 元 · 单位净值 '+num(r.nav,4)+gap+'</p>'+
      (r.jump?'<p>份额变化达到 50%，请核对折算或其他公告。该日暂不计入。</p>':r.confirmed_jump?'<p>大额份额变化已与公开报道交叉核对，不能识别交易主体。</p>':'')+
      '<small>近期总份额 · 亿份</small><div class="mini"></div><div class="tools"><a href="#reports/'+x.code+'">查持仓</a><a href="#minute/'+x.code+'">看分钟线</a></div></details>';
  }).join('')+(filtered.length?'':'<p>没有匹配的 ETF</p>');
  $('list').querySelectorAll('details').forEach(d=>d.ontoggle=()=>{
    const el=d.querySelector('.mini');
    if(d.open)plot(el,M.dates,items.find(x=>x.code===d.dataset.code).trend,true);
    else echarts.getInstanceByDom(el)?.dispose();
  });
}
$('period').onchange=$('sort').onchange=$('query').oninput=render;
render();
const periods=[...new Set(items.flatMap(x=>Object.keys(x.reports)))].sort().reverse();
$('periods').innerHTML=periods.map(d=>'<option>'+d+'</option>').join('');
$('periods').value='2025-12-31';
function reports(){
  const date=$('periods').value, filter=$('owner').value, q=$('lookup').value.trim().toLowerCase();
  const matches=n=>!filter||(filter==='汇金资管'?n===filter:n.includes(filter));
  let count=0,seen=0;
  $('facts').innerHTML=items.map(x=>{
    if(!(x.code+x.name).toLowerCase().includes(q))return '';
    const fact=x.reports[date];
    if(fact)seen++;
    const rows=(fact?.holders||[]).filter(y=>matches(y[0]));
    if(!rows.length&&filter)return '';
    if(rows.length)count++;
    const links=Object.keys(x.reports).sort().reverse().map(t=>link(x.reports[t].url,t+' 原文')).join(' ');
    return '<article><strong>'+esc(x.name)+'</strong> <small>'+x.code+'</small>'+
      (fact?.total?'<p>报告期末基金总份额 '+num(fact.total/1e8,4)+' 亿份</p>':'')+
      (rows.map(([name,v,pct])=>{
        const prevDate=periods.find(t=>t<date && x.reports[t]?.holders.some(h=>h[0]===name));
        const prev=prevDate&&x.reports[prevDate].holders.find(h=>h[0]===name)[1];
        return '<div class="metrics"><div>'+esc(name)+'<br><small>'+v.toLocaleString('zh-CN')+' 份</small></div><div>'+num(v/1e8,4)+' 亿份<br><small>'+num(pct)+'%</small></div></div>'+
        (prevDate?'<small>较 '+prevDate+' '+sign((v-prev)/1e8)+' 亿份</small>':'');
      }).join('')||'<p>'+(fact?'本期未取得可核验的具名记录':'本期报告待补充')+'</p>')+
      '<div class="tools">'+links+' '+link('https://fundf10.eastmoney.com/jjgg_'+x.code+'_3.html','公告列表')+'</div></article>';
  }).join('')||'<p>未取得符合条件的具名记录。不能据此推断持仓为零。</p>';
  $('coverage').textContent='对应报告 '+seen+' 只 · 匹配具名记录 '+count+' 只。国新相关计划指国新央企新发展格局私募基金相关资管计划。';
}
$('periods').onchange=$('owner').onchange=$('lookup').oninput=reports;
$('review').innerHTML=M.history.map(x=>'<article><strong>'+x.date+' · '+x.label+'</strong><p>增份 '+x.plus+' / '+x.n+' 只 · 60 日分位 '+num(x.rank,1)+'% · 成交额倍数 '+num(x.volume)+'</p>'+link(x.url,'汇金公告')+'</article>').join('')+'<p>覆盖 '+M.history.length+' 个公告日。样本量有限，不能据此估算识别准确率。历史信号采用固定宽基样本，存在事后选样偏差。</p>';
$('ticker').innerHTML=items.map(x=>'<option value="'+x.code+'">'+x.code+' · '+esc(x.name)+'</option>').join('');
$('ticker').value='510300';
const latest=new Map();
function showMinutes(msg=''){
  const c=$('ticker').value, rows=latest.get(c)||items.find(x=>x.code===c).minute;
  $('state').textContent=msg+(rows.length?' 数据截至 '+rows.at(-1)[0]+' · '+(latest.has(c)?'在线查询':'已保存快照'):' 暂无分钟数据，请联网刷新。');
  $('intraday').hidden=!rows.length;
  $('spikes').replaceChildren();
  if(!rows.length)return;
  plot($('intraday'),rows.map(x=>x[0].slice(11)),rows.map(x=>x[2]),false,true);
  const alerts=[];
  for(let i=20;i<rows.length;i++){
    const avg=sum(rows.slice(i-20,i).map(x=>x[2]))/20;
    const t=rows[i][0].slice(11);
    if(avg>0 && rows[i][2]>=avg*3)alerts.push('<div class="record">'+esc(t)+(t>='14:30'?' 尾盘':'')+' · '+num(rows[i][2])+' 万元 <b>'+num(rows[i][2]/avg)+' 倍</b></div>');
  }
  $('spikes').innerHTML=alerts.reverse().join('')||'<p>'+(rows.length<21?'样本不足':'未出现 3 倍放量')+'</p>';
}
async function refresh(){
  if(!navigator.onLine)return showMinutes('离线。');
  const c=$('ticker').value;
  const params=new URLSearchParams({secid:(c.startsWith('5')?'1.':'0.')+c,ndays:1,iscr:0,fields1:'f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13',fields2:'f51,f52,f53,f54,f55,f56,f57,f58'});
  $('refresh').disabled=true;
  const ctl=new AbortController(), timer=setTimeout(()=>ctl.abort(),8000);
  try{
    const res=await fetch('https://push2.eastmoney.com/api/qt/stock/trends2/get?'+params,{cache:'no-store',signal:ctl.signal});
    const data=(await res.json()).data;
    if(data.code!==c)throw Error();
    const rows=data.trends.map(row=>{const r=row.split(',');return [r[0],+r[2],+r[6]/10000]});
    if(!rows.length||rows.some(([t,p,a],i)=>!/^20\d\d-\d\d-\d\d \d\d:\d\d$/.test(t)||!Number.isFinite(a)||a<0||!(p>0)||(i&&t<=rows[i-1][0])))throw Error();
    const prior=latest.get(c)||items.find(x=>x.code===c).minute;
    if(prior.length&&rows.at(-1)[0]<prior.at(-1)[0])throw Error();
    latest.set(c,rows);
    if(c===$('ticker').value)showMinutes();
  }catch{if(c===$('ticker').value)showMinutes('行情接口未响应或数据不可用。')}
  finally{clearTimeout(timer);$('refresh').disabled=false}
}
$('refresh').onclick=refresh;
$('ticker').onchange=()=>showMinutes();
$('auto').onchange=()=>{if($('auto').checked)refresh()};
setInterval(()=>{if($('auto').checked&&!document.hidden&&!$('minute').hidden&&navigator.onLine)refresh()},60000);
function view(){
  let [tab,code]=location.hash.slice(1).split('/');
  if(!['flow','reports','minute','events'].includes(tab))tab='flow';
  const valid=items.find(x=>x.code===code);
  document.querySelectorAll('#switch button').forEach(b=>{
    $(b.dataset.tab).hidden=b.dataset.tab!==tab;
    b.setAttribute('aria-pressed',String(b.dataset.tab===tab));
    b.onclick=()=>{location.hash=b.dataset.tab};
  });
  if(tab==='reports'){
    if(valid){$('lookup').value=code;$('owner').value='';$('periods').value='2025-12-31'}
    reports();
  }
  if(tab==='minute'){if(valid)$('ticker').value=code;showMinutes()}
  window.scrollTo(0,0);resize();
}
function resize(){document.querySelectorAll('.plot,.mini').forEach(el=>{if(el.offsetWidth)echarts.getInstanceByDom(el)?.resize()})}
window.addEventListener('resize',resize);window.addEventListener('hashchange',view);view();
})();
