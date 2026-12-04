const test=require('node:test');
const assert=require('node:assert/strict');

test('timeout covers a stalled response body, not just headers',async()=>{
  const {request}=await import('../../src/lib/api.js');
  const old=global.fetch;
  let signal;
  global.fetch=async(_url,options)=>{
    signal=options.signal;
    return {ok:true,headers:{get:()=> 'application/json'},json:()=>new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>resolve({late:true}),150);
      signal.addEventListener('abort',()=>{clearTimeout(timer);reject(new DOMException('Aborted','AbortError'));},{once:true});
    })};
  };
  try{
    await assert.rejects(request('','/body',{timeout:20}),/too long/);
    assert.equal(signal.aborted,true);
  }finally{global.fetch=old;}
});

test('parent cancellation reaches the request and preserves AbortError',async()=>{
  const {request}=await import('../../src/lib/api.js');
  const old=global.fetch;
  global.fetch=(_url,options)=>new Promise((_resolve,reject)=>options.signal.addEventListener('abort',()=>reject(new DOMException('Aborted','AbortError'))));
  try{
    const parent=new AbortController();const pending=request('','/cancel',{signal:parent.signal});parent.abort();
    await assert.rejects(pending,error=>error.name==='AbortError');
  }finally{global.fetch=old;}
});

test('query encoding keeps zero time, ignores null fields and escapes source',async()=>{
  const {filterQuery}=await import('../../src/lib/api.js');
  const query=filterQuery({source:'gate & road',from_seconds:0,to_seconds:null,status:''});
  assert.equal(query.get('source'),'gate & road');assert.equal(query.get('from_seconds'),'0');
  assert.equal(query.has('to_seconds'),false);assert.equal(query.has('status'),false);
});
