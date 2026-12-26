(()=>{
'use strict';
const M=window.ETF_FLOWS,$=id=>document.getElementById(id);
const individual=M.individual||{};
const num=(v,d=2)=>Number.isFinite(v)?v.toFixed(d):'—';
const signed=v=>Number.isFinite(v)?(v>0?'+':'')+num(v):'—';
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const tone=v=>v>0?'up':v<0?'down':'muted';
const a=(url,label)=>url&&/^https:\/\//.test(url)?'<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+label+' ↗</a>':'';
let direction='in';
$('dated').textContent=M.date?'数据日期 '+M.date+' · 份额基准 '+M.previous:'暂无可对齐的沪深数据';
function row(r,i,key){
 const v=r[key],label=r.note||(v===null?'缺当日'+(key==='flow'?'净值':'价格'):'');
 return '<div class="rankrow"><div><strong>'+(i===null?'':(i+1)+'. ')+esc(r.name)+'</strong><small>'+esc(r.code)+' · '+esc(r.group)+(label?' · '+esc(label):'')+'</small></div><span class="value '+tone(v)+'">'+signed(v)+'</span><div class="rank-shares"><span>总份额 <b>'+num(r.shares,4)+'</b> 亿份</span><span>份额增减 <b class="'+tone(r.delta)+'">'+fmt(r.delta,4)+'</b> 亿份</span>'+(individual[r.code]?'<button type="button" class="detail-chart" data-code="'+esc(r.code)+'">查看走势</button>':'')+'</div><details><summary>份额与核算依据</summary><p>前日 '+num(r.prior,4)+' 亿份 · 当日 '+num(r.shares,4)+' 亿份 · 增减 '+num(r.delta,4)+' 亿份<br>单位净值 '+num(r.nav,4)+' 元 · '+esc(r.price_basis||'成交价')+' '+num(r.price,4)+' 元<br>净值口径 '+signed(r.flow)+' 亿 · 行情口径 '+signed(r.average)+' 亿<br>'+a(r.source,'净值来源')+' '+(r.source&&!/^https:\/\//.test(r.source)?esc(r.source):'')+' '+a(r.evidence,'份额交叉核对')+'</p></details></div>';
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
const labels=M.history.map(x=>x.date);
const shards=new Map();
let requestId=0, tableData=null, tablePage=0;
const PAGE_SIZE=30;
const fmt=(v,d=2)=>Number.isFinite(v)?(v>0?'+':'')+num(v,d):'—';
function choices(){
 const code=$('ticker').value,q=$('historySearch').value.trim().toLowerCase();
 const list=Object.entries(individual).filter(([c,x])=>!q||(c+x.name).toLowerCase().includes(q)||c===code);
 $('ticker').innerHTML='<option value="">组合合计</option>'+list.map(([c,x])=>'<option value="'+esc(c)+'">'+esc(c+' '+x.name)+'</option>').join('');
 if([...$('ticker').options].some(x=>x.value===code))$('ticker').value=code;
}
async function loadOne(code){
 const file=individual[code]?.file;
 if(!file||!/^\d+\.json$/.test(file))throw Error('历史索引缺失');
 if(!shards.has(file)){
   const task=fetch('history/'+file).then(r=>{if(!r.ok)throw Error('历史数据未加载');return r.json()});
   shards.set(file,task);
   task.catch(()=>shards.delete(file));
 }
 const one=(await shards.get(file))[code];
 if(!one||!Array.isArray(one.shares)||one.shares.length!==labels.length)throw Error('历史数据与当前版本不一致');
 return one;
}
function dailyDelta(one,i){
 const current=one.shares[i],previous=i?one.shares[i-1]:one.prior;
 return Number.isFinite(current)&&Number.isFinite(previous)&&previous>0?current-previous:null;
}
function tableRender(){
 if(!tableData)return;
 const {one,values,pending}=tableData;
 const indices=labels.map((_,i)=>i).filter(i=>Number.isFinite(one.shares[i])||Number.isFinite(values[i])).reverse();
 const start=tablePage*PAGE_SIZE;
 $('dailyRows').innerHTML=indices.slice(start,start+PAGE_SIZE).map(i=>{
   const d=dailyDelta(one,i);
   return '<tr><td>'+esc(labels[i])+'</td><td class="'+tone(values[i])+'">'+fmt(values[i])+(pending.has(i)?'<small>待核</small>':'')+'</td><td>'+num(one.shares[i],4)+'</td><td class="'+tone(d)+'">'+fmt(d,4)+'</td></tr>';
 }).join('')||'<tr><td colspan="4">暂无历史份额数据</td></tr>';
 $('dayPage').textContent=indices.length?(start+1)+'–'+Math.min(start+PAGE_SIZE,indices.length)+' / '+indices.length+' 日':'无数据';
 $('newer').disabled=tablePage===0;$('older').disabled=start+PAGE_SIZE>=indices.length;
}
function plot(values,line,shareMode,one){
 const lineName=shareMode?'总份额':'已覆盖日累计',unit=shareMode?' 亿份':' 亿元';
 chart.setOption({animation:false,grid:{top:48,bottom:68,left:12,right:12,containLabel:true},legend:{data:['单日净流入',lineName]},
 tooltip:{trigger:'axis',confine:true,renderMode:'richText',formatter:rows=>{
   const i=rows[0]?.dataIndex;
   return [labels[i]||'', '单日净流入 '+fmt(values[i])+' 亿元',
     lineName+' '+(shareMode?num(line[i],4):fmt(line[i]))+unit,
     ...(one?['份额增减 '+fmt(dailyDelta(one,i),4)+' 亿份',...(one.pending.includes(i)?['该日大额变动待核，资金不计入']:[])]:[])].join('\n');
 }},
 xAxis:{type:'category',data:labels,axisLabel:{hideOverlap:true,formatter:v=>v.slice(2)}},
 yAxis:[{type:'value',scale:true,name:'净流入(亿元)'},{type:'value',scale:true,name:shareMode?'总份额(亿份)':'累计(亿元)'}],
 dataZoom:[{type:'inside'},{type:'slider',bottom:8,height:24}],
 series:[{name:'单日净流入',type:'bar',data:values,itemStyle:{color:x=>x.value>=0?'#d44851':'#198562'}},
 {name:lineName,type:'line',yAxisIndex:1,showSymbol:false,connectNulls:false,data:line,itemStyle:{color:'#176dc2'},lineStyle:{width:2}}]},true);
}
async function history(){
 const id=++requestId, key=$('basis').value,basis=key==='flow'?0:1,which=$('basket').value,code=$('ticker').value;
 $('historyModeLabel').hidden=!code;$('historyTable').hidden=true;tableData=null;
 $('historyTitle').textContent=code?(individual[code]?.name||code)+' · 资金与份额':'历史净申赎';
 let one=null, values;
 if(code){
   $('histcoverage').textContent='正在读取 '+code+' 历史数据…';
   chart.clear();chart.showLoading('default',{text:'加载历史数据'});
   try {one=await loadOne(code)} catch(e){
     if(id!==requestId)return;
     chart.hideLoading();$('histcoverage').textContent='历史数据无法读取，请联网更新后重新选择。';return;
   }
   if(id!==requestId)return;
   chart.hideLoading();
   values=labels.map((_,i)=>one[key][i]??null);
 } else {
   chart.hideLoading();
   values=M.history.map(x=>x[which][basis][0]);
 }
 let total=0;
 const cumulative=values.map(v=>Number.isFinite(v)?(total+=v):null);
 const complete=values.filter(Number.isFinite).length;
 const shareMode=!!one&&$('historyMode').value==='shares';
 plot(values,shareMode?one.shares:cumulative,shareMode,one);
 if(one){
   const shareDays=one.shares.filter(Number.isFinite).length;
   $('histcoverage').textContent=code+' · 份额 '+shareDays+'/'+labels.length+' 日 · 资金 '+complete+'/'+labels.length+' 日 · '+(complete?'已覆盖日累计 '+fmt(total)+' 亿元':'暂无可计算资金');
   $('historyNote').textContent='红/绿柱：当日估算净申赎（亿元）；蓝线：'+(shareMode?'交易所披露的总份额（亿份）':'已覆盖交易日累计资金（亿元）')+'。份额和资金独立显示，缺失日留空，大额待核不计入资金累计。';
   tableData={one,values,pending:new Set(one.pending)};tablePage=0;$('historyTable').hidden=false;tableRender();
 } else {
   $('histcoverage').textContent=(which==='core'?'核心18只合计':'扩展宽基20只合计')+' · 完整 '+complete+'/'+values.length+' 日 · '+(complete?'仅完整日累计 '+fmt(total)+' 亿元':'尚无可计算历史数据');
   $('historyNote').textContent='覆盖不足的日期留空。蓝线为有完整数据的交易日累计；缺失日不计入，但不会导致后续整段消失。原页面的历史均价口径不变。';
 }
}
function selectHistory(e){
 const b=e.target.closest('.detail-chart');
 if(!b)return;
 $('historySearch').value='';choices();$('ticker').value=b.dataset.code;
 $('historyMode').value='shares';history();
 $('historyTitle').scrollIntoView({block:'start',behavior:'smooth'});
}
$('rank').addEventListener('click',selectHistory);$('pending').addEventListener('click',selectHistory);
$('in').onclick=()=>{direction='in';render()};$('out').onclick=()=>{direction='out';render()};
$('basis').onchange=()=>{render();history()};$('scope').onchange=$('limit').onchange=$('query').oninput=render;
$('basket').onchange=()=>{$('ticker').value='';history()};$('ticker').onchange=()=>{$('historyMode').value='shares';history()};
$('historySearch').oninput=()=>{
 choices();
 const q=$('historySearch').value.trim().toLowerCase();
 const matched=Object.keys(individual).find(c=>c===q);
 if(matched){$('ticker').value=matched;history()}
};
$('historyMode').onchange=history;
$('newer').onclick=()=>{if(tablePage>0){tablePage--;tableRender()}};
$('older').onclick=()=>{tablePage++;tableRender()};
window.addEventListener('resize',()=>chart.resize());
choices();render();history();
})();
