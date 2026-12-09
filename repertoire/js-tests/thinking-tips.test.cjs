const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../static/repertoire/js/thinking-tips.js'),'utf8');

function harness(initial=[]) {
  let document;
  class Element {
    constructor(tag='div'){this.tagName=tag;this.listeners={};this.children=[];this.hidden=false;this.disabled=false;this.value='';this.attrs={};this.dataset={};this.classes=new Set();this.classList={toggle:(name,on)=>on?this.classes.add(name):this.classes.delete(name)};}
    setAttribute(name,value){this.attrs[name]=String(value);}
    set textContent(value){this.text=String(value);this.children=[];}
    get textContent(){return this.text||'';}
    addEventListener(type,fn){(this.listeners[type] ||= []).push(fn);}
    async fire(type,event={}){await Promise.all((this.listeners[type]||[]).map(fn=>fn({preventDefault(){},...event})));}
    append(...nodes){this.children.push(...nodes);}
    replaceChildren(...nodes){this.children=[...nodes];}
    focus(){document.activeElement=this;}
    setCustomValidity(message){this.validityMessage=message;}
    reportValidity(){this.validityReported=true;}
    querySelectorAll(tag){return this.children.flatMap(child=>[...((child.tagName===tag||(tag==='[data-thinking-check]'&&'data-thinking-check' in child.attrs))?[child]:[]),...child.querySelectorAll(tag)]);}
  }
  const ids=new Map(['thinkingTips','thinkingTipForm','thinkingTipText','thinkingTipsList','thinkingTipAdd','thinkingTipsStatus','thinkingTipsRetry','thinkingTipLabel','thinkingTipSave','thinkingTipCancel','thinkingTipCount'].map(id=>[id,new Element()]));
  for(const id of ['thinkingTipAdd','thinkingTipsRetry','thinkingTipSave','thinkingTipCancel'])ids.get(id).tagName='button';
  const panel=ids.get('thinkingTips'),form=ids.get('thinkingTipForm'),list=ids.get('thinkingTipsList');
  panel.dataset.url='/tips/';panel.append(...[...ids].filter(([id])=>id!=='thinkingTips').map(([,node])=>node));
  form.hidden=true;form.querySelector=()=>({value:'csrf-test-token'});
  document={getElementById:id=>ids.get(id),createElement:tag=>new Element(tag),activeElement:null};
  const requests=[],store=initial.map(tip=>({...tip}));let failNext=false,next=100;
  const fetch=async(url,options)=>{
    requests.push({url,...options});
    if(failNext){failNext=false;throw new Error('offline');}
    let data;
    if(options.method==='GET')data={tips:store.map(tip=>({...tip}))};
    else if(options.method==='DELETE'){store.splice(store.findIndex(tip=>tip.url===url),1);data={};}
    else {
      const {text}=JSON.parse(options.body);let tip=store.find(tip=>tip.url===url);
      if(tip)tip.text=text;else {tip={id:++next,text,url:'/tips/'+next+'/'};store.unshift(tip);}
      data={tip:{...tip}};
    }
    return {ok:true,json:async()=>({ok:true,...data})};
  };
  let checkUpdates=0;
  const window={ThinkingChecklist:{update(){checkUpdates++;}}};vm.runInNewContext(source,{document,window,fetch});
  return {ids,list,store,requests,document,refresh:window.ThinkingTips.refresh,fail(){failNext=true;},
    updates:()=>checkUpdates,click:id=>ids.get(id).fire('click'),submit:()=>form.fire('submit')};
}

test('tips are loaded as plain text and saving sends the trimmed draft with CSRF',async()=>{
  const dangerous='<img src=x onerror=alert(1)>';
  const h=harness([{id:1,text:dangerous,url:'/tips/1/'}]);await h.refresh();
  const text=h.list.children[0].children[0].children[1].children[0];
  assert.equal(text.textContent,dangerous);
  assert.equal(text.children.length,0);
  await h.click('thinkingTipAdd');h.ids.get('thinkingTipText').value='  Prima gli scacchi.\nPoi le catture.  ';await h.submit();
  assert.equal(h.store[0].text,'Prima gli scacchi.\nPoi le catture.');
  const saved=h.requests.find(request=>request.method==='POST');
  assert.equal(saved.headers['X-CSRFToken'],'csrf-test-token');assert.equal(saved.credentials,'same-origin');
  assert.equal(h.ids.get('thinkingTipForm').hidden,true);
  assert.equal(h.document.activeElement,h.ids.get('thinkingTipAdd'));
  await h.refresh();assert.equal(h.list.children.length,2);
});

test('a failed save preserves the draft and can be retried without losing existing tips',async()=>{
  const h=harness([{id:1,text:'Originale',url:'/tips/1/'}]);await h.refresh();
  await h.click('thinkingTipAdd');h.ids.get('thinkingTipText').value='La mia nota';h.fail();await h.submit();
  assert.equal(h.ids.get('thinkingTipText').value,'La mia nota');assert.equal(h.ids.get('thinkingTipForm').hidden,false);
  assert.equal(h.ids.get('thinkingTipsStatus').classes.has('is-error'),true);
  assert.equal(h.ids.get('thinkingTipSave').disabled,false);assert.equal(h.store.length,1);
  await h.submit();assert.equal(h.store.length,2);assert.equal(h.store[0].text,'La mia nota');
});

test('editing and deleting target the selected tip and retain the other rows',async()=>{
  const h=harness([{id:1,text:'Primo',url:'/tips/1/'},{id:2,text:'Secondo',url:'/tips/2/'}]);await h.refresh();
  await h.list.children[1].children[1].children[0].fire('click');
  assert.equal(h.ids.get('thinkingTipText').value,'Secondo');h.ids.get('thinkingTipText').value='Secondo modificato';await h.submit();
  assert.equal(h.store[1].text,'Secondo modificato');assert.equal(h.store[0].text,'Primo');
  await h.list.children[0].children[1].children[1].fire('click');
  assert.equal(h.store.length,1);assert.equal(h.store[0].id,2);assert.equal(h.list.children.length,1);
  assert.equal(h.document.activeElement,h.ids.get('thinkingTipAdd'));
});

test('reopening does not overwrite an unfinished edit and blank tips do not reach the server',async()=>{
  const h=harness();await h.refresh();await h.click('thinkingTipAdd');
  h.ids.get('thinkingTipText').value='Bozza';const before=h.requests.length;await h.refresh();
  assert.equal(h.requests.length,before);assert.equal(h.ids.get('thinkingTipText').value,'Bozza');
  h.ids.get('thinkingTipText').value=' \n ';await h.submit();
  assert.equal(h.requests.length,before);assert.equal(h.ids.get('thinkingTipText').validityReported,true);
  await h.click('thinkingTipCancel');assert.equal(h.ids.get('thinkingTipForm').hidden,true);
});

test('loading and deletion failures preserve saved tips and expose retry',async()=>{
  const h=harness([{id:1,text:'Da conservare',url:'/tips/1/'}]);await h.refresh();h.fail();await h.refresh();
  assert.equal(h.list.children.length,1);assert.equal(h.ids.get('thinkingTipsRetry').hidden,false);
  await h.click('thinkingTipsRetry');assert.equal(h.ids.get('thinkingTipsRetry').hidden,true);
  h.fail();await h.list.children[0].children[1].children[1].fire('click');
  assert.equal(h.list.children.length,1);assert.equal(h.store.length,1);assert.equal(h.ids.get('thinkingTipAdd').disabled,false);
});

test('personal checks update the shared counter and survive refresh and edits without restoring reset checks',async()=>{
  const h=harness([{id:1,text:'Primo',url:'/tips/1/'}]);await h.refresh();
  let check=h.list.querySelectorAll('[data-thinking-check]')[0];
  assert.equal(check.type,'checkbox');assert.equal(check.checked,false);
  const before=h.updates();check.checked=true;await check.fire('change');assert.equal(h.updates(),before+1);
  await h.refresh();check=h.list.querySelectorAll('[data-thinking-check]')[0];assert.equal(check.checked,true);
  await h.list.children[0].children[1].children[0].fire('click');h.ids.get('thinkingTipText').value='Modificato';await h.submit();
  check=h.list.querySelectorAll('[data-thinking-check]')[0];assert.equal(check.checked,true);
  check.checked=false;await h.refresh();assert.equal(h.list.querySelectorAll('[data-thinking-check]')[0].checked,false);
});
