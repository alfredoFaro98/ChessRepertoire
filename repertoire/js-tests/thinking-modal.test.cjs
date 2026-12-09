const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../static/repertoire/js/thinking-modal.js'),'utf8');

function harness({absent=false}={}) {
  let document;
  class Element {
    constructor(){this.listeners={};this.attrs={};this.checked=false;this.open=false;this.isConnected=true;this.focusCalls=[];}
    addEventListener(type,fn){(this.listeners[type] ||= []).push(fn);}
    setAttribute(name,value){this.attrs[name]=String(value);}
    fire(type,event={}){for(const fn of this.listeners[type] || [])fn(event);}
    focus(options){document.activeElement=this;this.focusCalls.push(options);}
    getBoundingClientRect(){return {left:100,right:500,top:100,bottom:600};}
    showModal(){this.showCalls=(this.showCalls || 0)+1;this.open=true;}
    close(){this.open=false;this.fire('close');}
  }
  const ids=new Map(['thinkingOpen','thinkingDialog','thinkingClose','thinkingReset','thinkingStatus'].map(id=>[id,new Element()]));
  const checks=Array.from({length:6},()=>new Element()), otherOpener=new Element();
  const classes=new Set(['other-page-state']);
  const dialog=ids.get('thinkingDialog'),trigger=ids.get('thinkingOpen');
  dialog.querySelectorAll=()=>checks;
  document={getElementById:id=>absent?null:ids.get(id),querySelectorAll:()=>[trigger,otherOpener],activeElement:trigger,
    documentElement:{classList:{add:name=>classes.add(name),remove:name=>classes.delete(name)}}};
  const pageListeners={};
  const window={addEventListener(type,fn){pageListeners[type]=fn;}};
  vm.runInNewContext(source,{document,window});
  return {ids,checks,otherOpener,classes,dialog,trigger,document,pageListeners,window};
}

test('the checklist stays closed until requested and tolerates pages without its markup',()=>{
  const h=harness();
  assert.equal(h.dialog.open,false);
  assert.equal(h.ids.get('thinkingStatus').textContent,'0/6');
  assert.equal(h.classes.has('thinking-modal-open'),false);
  assert.doesNotThrow(()=>harness({absent:true}));
});

test('opening once locks the background, and closing restores the actual opener without scrolling',()=>{
  const h=harness();
  h.otherOpener.fire('click');h.trigger.fire('click');
  assert.equal(h.dialog.showCalls,1);
  assert.equal(h.classes.has('thinking-modal-open'),true);
  assert.equal(h.trigger.attrs['aria-expanded'],'true');
  h.ids.get('thinkingClose').fire('click');
  assert.equal(h.dialog.open,false);
  assert.equal(h.classes.has('thinking-modal-open'),false);
  assert.equal(h.classes.has('other-page-state'),true);
  assert.equal(h.trigger.attrs['aria-expanded'],'false');
  assert.equal(h.document.activeElement,h.otherOpener);
  assert.equal(h.otherOpener.focusCalls[0].preventScroll,true);
});

test('only a real click on the backdrop closes the dialog',()=>{
  const h=harness();h.trigger.fire('click');
  h.dialog.fire('click',{target:h.dialog,clientX:200,clientY:200});
  assert.equal(h.dialog.open,true);
  h.dialog.fire('click',{target:h.ids.get('thinkingStatus'),clientX:10,clientY:10});
  assert.equal(h.dialog.open,true);
  h.dialog.fire('click',{target:h.dialog,clientX:10,clientY:10});
  assert.equal(h.dialog.open,false);
});

test('checks survive closing and reopening; manual reset and a fresh page clear them',()=>{
  const h=harness();h.trigger.fire('click');
  h.checks[0].checked=h.checks[4].checked=true;h.checks[0].fire('change');
  assert.equal(h.ids.get('thinkingStatus').textContent,'2/6');
  h.ids.get('thinkingClose').fire('click');h.trigger.fire('click');
  assert.equal(h.checks[0].checked,true);
  assert.equal(h.ids.get('thinkingStatus').textContent,'2/6');
  h.ids.get('thinkingReset').fire('click');
  assert.equal(h.checks.some(check=>check.checked),false);
  assert.equal(h.ids.get('thinkingStatus').textContent,'0/6');
  h.checks[2].checked=true;h.pageListeners.pageshow();
  assert.equal(h.checks[2].checked,false);
});

test('dialog keys cannot reach board shortcuts, while native Escape remains uncancelled',()=>{
  const h=harness();h.trigger.fire('click');
  for(const key of ['ArrowLeft','ArrowRight','Escape','Tab','Enter']) {
    let stopped=false,prevented=false;
    h.dialog.fire('keydown',{key,stopPropagation(){stopped=true;},preventDefault(){prevented=true;}});
    assert.equal(stopped,true,key);assert.equal(prevented,false,key);
  }
  // Native Escape closes a dialog and dispatches close; cleanup handles that path too.
  h.dialog.close();
  assert.equal(h.classes.has('thinking-modal-open'),false);
  assert.equal(h.document.activeElement,h.trigger);
});

test('checks added after page load join the shared counter and reset',()=>{
  const h=harness();
  const personal=new h.trigger.constructor();personal.checked=true;h.checks.push(personal);
  h.window.ThinkingChecklist.update();assert.equal(h.ids.get('thinkingStatus').textContent,'1/7');
  h.ids.get('thinkingReset').fire('click');assert.equal(personal.checked,false);
  assert.equal(h.ids.get('thinkingStatus').textContent,'0/7');
});
