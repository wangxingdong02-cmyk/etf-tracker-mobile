(()=>{
'use strict';
const M=window.ETF_FLOWS,$=id=>document.getElementById(id);
const num=(v,d=2)=>Number.isFinite(v)?v.toFixed(d):'—';
const signed=v=>Number.isFinite(v)?(v>0?'+':'')+num(v):'—';
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const tone=v=>v>0?'up':v<0?'down':'muted';
const a=(url,label)=>url&&/^https:\/\//.test(url)?'<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+label+' ↗</a>':'';
let direction='in';
$('dated').textContent=M.date?'数据日期 '+M.date+' · 份额基准 '+M.previous:'暂无可对齐的沪深数据';
function row(r,i,key){
 const v=r[key],label=r.note||(v===null?'缺当日'+(key==='flow'?'净值':'价格'):'');
 return '<div class="rankrow"><div><strong>'+(i===null?'':(i+1)+'. ')+esc(r.name)+'</strong><small>'+esc(r.code)+' · '+esc(r.group)+(label?' · '+esc(label):'')+'</small></div><span class="value '+tone(v)+'">'+signed(v)+'</span><details><summary>份额与核算依据</summary><p>前日 '+num(r.prior,4)+' 亿份 · 当日 '+num(r.shares,4)+' 亿份 · 增减 '+num(r.delta,4)+' 亿份<br>单位净值 '+num(r.nav,4)+' 元 · '+esc(r.price_basis||'成交价')+' '+num(r.price,4)+' 元<br>净值口径 '+signed(r.flow)+' 亿 · 行情口径 '+signed(r.average)+' 亿<br>'+a(r.source,'净值来源')+' '+(r.source&&!/^https:\/\//.test(r.source)?esc(r.source):'')+' '+a(r.evidence,'份额交叉核对')+'</p></details></div>';
}
function scopeRows(){return M.rows.filter(r=>$('scope').value==='all'||r.group==='核心18只'||($('scope').value==='wide'&&r.group==='扩展宽基'))}
function render(){
 const key=$('basis').value,scope=scopeRows(),limit=+$('limit').value,q=$('query').value.trim().toLowerCase();
 const ok=scope.filter(r=>!r.pending&&Number.isFinite(r[key]));
 const pos=ok.filter(r=>r[key]>0),neg=ok.filter(r=>r[key]<0),pending=scope.filter(r=>r.pending);
 const sum=arr=>arr.reduce((v,r)=>v+r[key],0);
 $('coverage').textContent='可计算（含零变动） '+ok.length+' / '+scope.length+' 只 · 未核实异常 '+pending.length+' 只 · 其他数据不足 '+(scope.length-ok.length-pending.length)+' 只'+(M.missing_today?' · 前日有份额、本日缺报 '+M.missing_today+' 只（未纳入）':'')+'。'+(ok.length<scope.length||M.missing_today?'榜单仅代表已覆盖样本，不是完整市场排名。':'本次范围计算齐全。');
 $('in').setAttribute('aria-pressed',String(direction==='in'));$('out').setAttribute('aria-pressed',String(direction==='out'));
 const ranked=(direction==='in'?pos:neg).sort((a,b)=>direction==='in'?b[key]-a[key]||a.code.localeCompare(b.code):a[key]-b[key]||a.code.localeCompare(b.code));
 const selection=q?scope.filter(r=>(r.name+r.code).toLowerCase().includes(q)):ranked.slice(0,limit);
 $('ranktotal').textContent=q?'搜索结果 '+selection.length+' 只':'当前榜单合计 '+signed(selection.length?sum(selection):null)+' 亿元 · 覆盖样本净流入 '+signed(ok.length?sum(ok):null)+' 亿元';
 $('rank').innerHTML=selection.map((r,i)=>row(r,q?null:i,key)).join('')||'<p>暂无符合条件的已计算数据。</p>';
 $('pendingTitle').textContent='份额异常待核（'+pending.length+' 只）';
 $('pending').innerHTML=pending.sort((a,b)=>Math.abs(b.delta??0)-Math.abs(a.delta??0)).map(r=>row(r,null,key)).join('')||'<p>无未核实的大额份额异常。</p>';
}
const chart=echarts.init($('history'));
function choices(){
 let code=$('ticker').value;
 $('ticker').innerHTML='<option value="">组合合计</option>'+M.watch.filter(x=>x.group==='core'||$('basket').value==='wide'&&x.group==='wide'||x.group==='other').map(x=>'<option value="'+x.code+'">'+x.code+' '+esc(x.name)+'</option>').join('');
 if([...$('ticker').options].some(x=>x.value===code))$('ticker').value=code;
}
function history(){
 const basis=$('basis').value==='flow'?0:1,which=$('basket').value,code=$('ticker').value,one=M.watch.find(x=>x.code===code);
 const values=one?one.series.map(x=>x[basis]):M.history.map(x=>x[which][basis][0]);
 const labels=M.history.map(x=>x.date),complete=values.filter(Number.isFinite).length;
 let total=0;const cumulative=values.map(v=>Number.isFinite(v)?(total+=v):null);
 $('histcoverage').textContent=(one?one.name:which==='core'?'核心18只合计':'扩展宽基20只合计')+' · 完整 '+complete+'/'+values.length+' 日 · '+(complete?'仅完整日累计 '+signed(total)+' 亿元':'尚无可计算历史数据');
 chart.setOption({animation:false,grid:{top:42,bottom:68,left:12,right:12,containLabel:true},legend:{data:['每日','已覆盖日累计']},
 tooltip:{trigger:'axis',confine:true,renderMode:'richText',formatter:rows=>[rows[0]?.axisValue,...rows.map(x=>x.seriesName+' '+(Number.isFinite(x.value)?signed(x.value)+' 亿':'缺失'))].join('\n')},
 xAxis:{type:'category',data:labels,axisLabel:{hideOverlap:true}},yAxis:[{type:'value',scale:true,name:'日(亿)'},{type:'value',scale:true,name:'累计(亿)'}],
 dataZoom:[{type:'inside'},{type:'slider',bottom:8,height:24}],series:[{name:'每日',type:'bar',data:values,itemStyle:{color:x=>x.value>0?'#d44851':'#198562'}},{name:'已覆盖日累计',type:'line',yAxisIndex:1,showSymbol:false,connectNulls:false,data:cumulative,itemStyle:{color:'#176dc2'}}]},true);
}
$('in').onclick=()=>{direction='in';render()};$('out').onclick=()=>{direction='out';render()};
$('basis').onchange=()=>{render();history()};$('scope').onchange=$('limit').onchange=$('query').oninput=render;
$('basket').onchange=()=>{choices();history()};$('ticker').onchange=history;
window.addEventListener('resize',()=>chart.resize());
choices();render();history();
})();
