const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../static/repertoire/js/main-menu.js'), 'utf8');

function harness(saved = null, brokenStorage = false) {
  const events = {}, store = new Map(), timers = [];
  if (saved !== null) store.set('chessTrainerMenuOrder', JSON.stringify(saved));
  const classes = () => ({add(){}, remove(){}});
  const status = {}, body = {classList:classes(), appendChild(){}};
  const grid = {children:[], listeners:{}, addEventListener(k,f){this.listeners[k]=f;},
    appendChild(card){this.children=this.children.filter(c=>c!==card);this.children.push(card);},
    insertBefore(card,target){this.children=this.children.filter(c=>c!==card);const i=this.children.indexOf(target);this.children.splice(i<0?this.children.length:i,0,card);},
    contains(target){return this.children.includes(target);}, setPointerCapture(){}, hasPointerCapture(){return true;}, releasePointerCapture(){}
  };
  function card(id) {
    const item = {dataset:{function:id}, parentElement:grid, classList:classes(), style:{},
      closest(){return this;}, querySelector(){return {textContent:id};}, focus(){},
      getBoundingClientRect(){return {left:0,top:100,width:200,height:200};},
      removeAttribute(){}, setAttribute(){}, remove(){}, cloneNode(){return card(id);}
    };
    Object.defineProperty(item,'nextSibling',{get:()=>grid.children[grid.children.indexOf(item)+1]||null});
    return item;
  }
  const originals = ['a','b','c'].map(card); grid.children = [...originals];
  let hit;
  const document = {body, querySelector:s=>s==='.main-menu-grid'?grid:status,
    addEventListener:(k,f)=>events[k]=f, elementFromPoint:x=>hit===undefined?grid.children[x<80?0:2]:hit};
  vm.runInNewContext(source,{document,window:{innerHeight:900,scrollBy(){},addEventListener:(k,f)=>events[k]=f},
    localStorage:{getItem:k=>{if(brokenStorage)throw Error();return store.get(k)||null;},setItem:(k,v)=>{if(brokenStorage)throw Error();store.set(k,v);}},
    setTimeout:f=>{timers.push(f);return timers.length;},clearTimeout(){}});
  const event = (target=originals[0]) => ({target,pointerId:1,button:0,pointerType:'mouse',clientX:50,clientY:150,preventDefault(){},stopPropagation(){}});
  return {grid,events,originals,status,store,timers,event,hit:target=>{hit=target;},order:()=>grid.children.map(c=>c.dataset.function)};
}

test('stored order ignores stale and duplicate keys and appends new cards',()=>{
  assert.deepEqual(harness(['c','gone','c','a']).order(),['c','a','b']);
  assert.deepEqual(harness({invalid:true}).order(),['a','b','c']);
});
test('pointer drag commits the new order and prevents link navigation',()=>{
  const h=harness();h.grid.listeners.pointerdown(h.event());
  h.events.pointermove({...h.event(),clientX:100});
  h.events.pointerup(h.event());
  assert.deepEqual(h.order(),['b','c','a']);
  assert.deepEqual(JSON.parse(h.store.get('chessTrainerMenuOrder')),['b','c','a']);
  let prevented=false;h.grid.listeners.click({...h.event(),preventDefault(){prevented=true;}});
  assert.equal(prevented,true);
});
test('Escape and a drop outside the menu restore the original order',()=>{
  for(const escape of [true,false]) {
    const h=harness();h.grid.listeners.pointerdown(h.event());h.events.pointermove({...h.event(),clientX:100});
    if(escape)h.events.keydown({key:'Escape',preventDefault(){}});
    else {h.hit(null);h.events.pointerup(h.event());}
    assert.deepEqual(h.order(),['a','b','c']);assert.equal(h.store.has('chessTrainerMenuOrder'),false);
  }
});
test('a normal click follows its link and keyboard reorder works without storage',()=>{
  const h=harness(null,true);h.grid.listeners.pointerdown(h.event());h.events.pointerup(h.event());
  let prevented=false;h.grid.listeners.click({...h.event(),preventDefault(){prevented=true;}});assert.equal(prevented,false);
  h.events.keydown({...h.event(),altKey:true,key:'ArrowRight'});
  assert.deepEqual(h.order(),['b','a','c']);assert.match(h.status.textContent,/non consente di salvarlo/);
});
test('touch scrolling before the long press does not reorder cards',()=>{
  const h=harness();h.grid.listeners.pointerdown({...h.event(),pointerType:'touch'});
  h.events.pointermove({...h.event(),clientY:180});h.events.pointerup(h.event());
  assert.deepEqual(h.order(),['a','b','c']);assert.equal(h.store.size,0);
});
