const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {JSDOM}=require('jsdom');
const esbuild=require('esbuild');

test('obsolete backend responses cannot overwrite new state; older video history is reachable',async()=>{
  const dom=new JSDOM('<!doctype html><div id="root"></div>',{url:'http://dashboard.test/'});
  for(const name of ['window','document','HTMLElement','HTMLInputElement','HTMLTextAreaElement','HTMLDialogElement','Event','MouseEvent','localStorage']){
    Object.defineProperty(globalThis,name,{configurable:true,value:dom.window[name]});
  }
  Object.defineProperty(globalThis,'navigator',{configurable:true,value:dom.window.navigator});
  globalThis.IS_REACT_ACT_ENVIRONMENT=true;
  HTMLDialogElement.prototype.showModal=function(){this.setAttribute('open','');};
  localStorage.setItem('helmetguard-api','http://a.test');
  const React=require('react'),{act}=React;
  const client=require('react-dom/client');
  const {fireEvent,getByRole}=require('@testing-library/react');
  const videos=Array.from({length:25},(_,i)=>({id:`a${i}`,filename:`alpha-${i}.mp4`,source_label:`Alpha ${i}`,status:'ready',fps:10,width:320,height:240,duration:3,size_bytes:1000,progress:0,frames_inferred:0,observation_count:0,save_threshold:.7,associations:[],manifest:{}}));
  const beta=[{...videos[0],id:'b0',filename:'beta.mp4'}];
  let calls=0,held=false,release;
  const response=body=>({ok:true,headers:{get:()=> 'application/json'},json:async()=>body});
  const oldFetch=global.fetch;
  global.fetch=async input=>{
    const u=new URL(input,'http://dashboard.test'),isA=u.origin==='http://a.test';
    if(u.pathname==='/api/health')return response({status:'ok',schema_version:2,model_available:true,active_video_id:null});
    if(u.pathname==='/api/stats')return response({videos:isA?25:1,completed:0,observations:0,pending:0});
    if(u.pathname==='/api/videos'){
      const offset=Number(u.searchParams.get('offset')||0),items=(isA?videos:beta).slice(offset,offset+20);
      return response({items,total:isA?25:1,next_offset:isA&&offset===0?20:null});
    }
    if(u.pathname.startsWith('/api/videos/'))return response((isA?videos:beta).find(v=>v.id===u.pathname.split('/').pop()));
    if(u.pathname==='/api/observations'){
      if(isA&&++calls===2){held=true;return new Promise(resolve=>{release=()=>resolve(response({items:[],total:0,limit:50,offset:0,next_offset:null}));});}
      return response({items:[],total:0,limit:50,offset:0,next_offset:null});
    }
    throw Error('Unexpected URL '+u);
  };
  let root;
  const localRequire=name=>name==='react-dom/client'?{...client,createRoot:(...args)=>(root=client.createRoot(...args))}:require(name);
  const project=path.resolve(__dirname,'../..');
  const code=esbuild.buildSync({entryPoints:[path.join(project,'src/main.jsx')],bundle:true,write:false,platform:'node',format:'cjs',packages:'external',loader:{'.css':'empty'},jsx:'automatic',logLevel:'silent'}).outputFiles[0].text;
  const flush=async()=>act(async()=>{await new Promise(resolve=>setTimeout(resolve,20));});
  const until=async check=>{const deadline=Date.now()+6000;while(!check()){if(Date.now()>deadline)throw Error('Timed out waiting for UI state');await flush();}};
  try{
    await act(async()=>{new Function('require','module','exports',code)(localRequire,{exports:{}},{});});
    await until(()=>document.querySelectorAll('.recent-video').length===20);
    await act(async()=>fireEvent.click(getByRole(document.body,'button',{name:/Show older videos/})));
    await until(()=>document.querySelectorAll('.recent-video').length===25);
    assert.ok(document.body.textContent.includes('alpha-24.mp4'));
    await until(()=>held);
    await act(async()=>fireEvent.click(getByRole(document.body,'button',{name:'Engine connected'})));
    await act(async()=>fireEvent.change(document.querySelector('input[type="url"]'),{target:{value:'http://b.test'}}));
    await act(async()=>fireEvent.submit(document.querySelector('dialog form')));
    await until(()=>document.body.textContent.includes('beta.mp4'));
    await act(async()=>release());
    await flush();
    assert.equal(localStorage.getItem('helmetguard-api'),'http://b.test');
    assert.ok(document.body.textContent.includes('beta.mp4'));
    assert.equal(document.body.textContent.includes('alpha-0.mp4'),false);
  }finally{
    await act(async()=>root?.unmount());dom.window.close();global.fetch=oldFetch;
  }
});
