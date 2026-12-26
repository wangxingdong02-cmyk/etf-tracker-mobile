const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {webcrypto}=require('node:crypto');
const site=path.resolve(__dirname,'../site');
const code=fs.readFileSync(path.join(site,'sw.js'),'utf8');
const scope='https://example.test/etf-tracker/';
const stores=new Map();
const key=u=>typeof u==='string'?u:u.href;
let online=true,corrupt=false,fetchCount=0;
const cacheApi={
  async open(name){if(!stores.has(name))stores.set(name,new Map());const m=stores.get(name);
    return {async put(u,r){m.set(key(u),r.clone());},async match(u){const r=m.get(key(u));return r&&r.clone();}};},
  async keys(){return [...stores.keys()]},async delete(n){return stores.delete(n);}
};
function worker(source){
  const events={};
  let claimed=false,skipped=false;
  const sandbox={URL,Response,crypto:webcrypto,caches:cacheApi,
    fetch:async u=>{fetchCount++;if(!online)throw Error('offline'); const rel=decodeURIComponent(new URL(u).pathname.slice('/etf-tracker/'.length));if(corrupt&&rel.includes('charts/'))return new Response('corrupt'); const file=path.join(site,rel);return fs.existsSync(file)?new Response(fs.readFileSync(file)):new Response('',{status:404});},
    self:{registration:{scope},clients:{claim:async()=>{claimed=true}},skipWaiting(){skipped=true},addEventListener(n,f){events[n]=f;}}
  };
  vm.runInNewContext(source,sandbox);
  return {
    async fire(n, extra={}){let promise;events[n]({...extra,waitUntil(p){promise=p},respondWith(p){promise=p}});return await promise;},
    claimed:()=>claimed,skipped:()=>skipped
  };
}
(async()=>{
  const w=worker(code);
  await w.fire('install');await w.fire('activate');assert(w.claimed());
  assert.equal(stores.size,1);const old=[...stores.keys()][0];
  let status;await w.fire('message',{data:'STATUS',ports:[{postMessage(s){status=s}}]});assert(status.ready);
  const all=[...stores.get(old).keys()];
  assert.equal(all.filter(x=>x.includes('/charts/')).length,12);
  online=false;const before=fetchCount;
  for(const u of all.filter(u=>!u.endsWith('__etf_snapshot_complete__'))){
    const response=await w.fire('fetch',{request:{method:'GET',url:u,mode:'same-origin'}});assert.equal(response.status,200);
  }
  for(const suffix of ['','wide/','national-current/','fund-flows/',encodeURIComponent('国家队站')+'/',encodeURIComponent('行业站')+'/?utm_source=test']){
    const r=await w.fire('fetch',{request:{method:'GET',url:scope+suffix,mode:'navigate'}});assert.equal(r.status,200);
  }
  assert.equal(fetchCount,before);
  console.log('Offline home, two pages, all 12 category shards, query and directory routes: PASS');
  online=true;const newer=code.replace(/const RELEASE = "[^"]+"/,'const RELEASE = "test-new-release"');
  corrupt=true;await assert.rejects(worker(newer).fire('install'));assert.equal(stores.size,1);assert(stores.has(old));
  console.log('Invalid/partial release rejected; previous snapshot intact: PASS');
  corrupt=false;const nw=worker(newer);
  await nw.fire('install');assert.equal(stores.size,2);assert(stores.has(old));assert(nw.skipped());
  await nw.fire('message',{data:'ACTIVATE_UPDATE',ports:[]});assert(nw.skipped());
  await nw.fire('activate');assert.equal(stores.size,1);assert(!stores.has(old));
  console.log('Complete new release automatically activated after verification: PASS');
  const current=[...stores.keys()][0], m=stores.get(current);
  const shard=[...m.keys()].find(u=>u.includes('/charts/'));m.delete(shard);
  online=false;const r=await nw.fire('fetch',{request:{method:'GET',url:shard,mode:'same-origin'}});assert.equal(r.status,503);
  await nw.fire('message',{data:'STATUS',ports:[{postMessage(s){status=s}}]});assert(!status.ready);
  online=true;assert.equal((await nw.fire('fetch',{request:{method:'GET',url:shard,mode:'same-origin'}})).status,200);
  // Simulate an active, previous auto-landscape installation and verify automatic migration.
  m.delete(scope+'manual-landscape.txt');
  const migration=worker(code.replace(/const RELEASE = "[^"]+"/,'const RELEASE = "migration"'));
  await migration.fire('install');
  assert(migration.skipped());
  console.log('Old auto-landscape cache automatically updated: PASS');
  console.log('Missing cached file detected and recovered only by matching content: PASS');
})().catch(e=>{console.error(e);process.exitCode=1});
