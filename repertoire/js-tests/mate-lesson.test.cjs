const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess || mod;
const source=fs.readFileSync(path.join(__dirname,'../static/repertoire/js/mate-lesson.js'),'utf8');
function harness(options={}){
  const nodes=new Map(),requests=[],storage=options.storage || new Map(),events={};let config;
  class Element{
    constructor(){this.listeners={};this.textContent='';this.disabled=false;this.children=[];this.classList={toggle(){},remove(){}};}
    addEventListener(name,fn){this.listeners[name]=fn;}
    appendChild(el){this.children.push(el);}
  }
  const $=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
  const chess=new Chess('7k/4Q3/6K1/8/8/8/8/8 w - - 0 1'),fen=chess.fen();chess.move('Qg7#');
  $('mate-lesson-data').textContent=JSON.stringify({frames:[fen,chess.fen()],sans:['Qg7#'],moves:['e7g7'],practiceFen:fen,orientation:'white',
    completionUrl:'/matti/kingQueen/esempi/0/completato/',exampleHash:'fingerprint',lessonKey:'kingQueen',exampleNumber:1,completed:Boolean(options.completed)});
  const state={fen,orientation:'white'};
  vm.runInNewContext(source,{Chess,ChessPromotion:require('../static/repertoire/js/promotion.js'),document:{cookie:'csrftoken=test',getElementById:$,querySelectorAll:()=>[],querySelector:()=>null,createElement:()=>new Element()},
    localStorage:{getItem:key=>storage.get(key) || null,setItem:(key,value)=>storage.set(key,value),removeItem:key=>storage.delete(key)},
    AbortController,setTimeout:()=>1,clearTimeout(){},fetch:async(url,settings)=>{
      requests.push({url,payload:JSON.parse(settings.body),headers:settings.headers});
      if(options.fetch) return options.fetch(url,settings);
      return {ok:true,json:async()=>({ok:true,completed_count:1,total_examples:4})};
    },
    window:{addEventListener:(name,fn)=>{events[name]=fn;}},Chessboard:(id,options)=>{config=options;return {position:value=>{state.fen=value;},flip(){state.orientation=state.orientation==='white'?'black':'white';},resize(){}};},
  });
  function press(square){const element={dataset:{square},classList:{add(){}}};$('mateBoard').listeners.mousedown({target:{closest:()=>element}});}
  return {nodes,config,state,fen,press,requests,storage,events};
}
test('guided examples cannot be moved until practice is requested',()=>{
  const h=harness();assert.equal(h.config.onDragStart('e7','wQ'),false);
  assert.equal(h.config.onDrop('e7','g7'),'snapback');assert.equal(h.state.fen,h.fen);
});
test('practice rejects a non-mate and accepts an alternative mating move',()=>{
  const h=harness();h.nodes.get('matePractice').listeners.click();
  assert.equal(h.config.onDrop('e7','e6'),'snapback');assert.equal(h.state.fen,h.fen);
  assert.equal(h.config.onDrop('e7','e8'),undefined);
  assert.match(h.nodes.get('mateFeedback').textContent,/Corretto: Qe8#/);
  assert.equal(new Chess(h.state.fen).in_checkmate(),true);
  assert.equal(h.config.onDragStart('e8','wQ'),false);
});
test('rotation preserves the exercise and reset restores guided navigation',()=>{
  const h=harness();h.nodes.get('matePractice').listeners.click();
  h.nodes.get('gameFlip').listeners.click();assert.equal(h.state.orientation,'black');assert.equal(h.state.fen,h.fen);
  assert.equal(h.nodes.get('mateNext').disabled,true);
  h.nodes.get('mateReset').listeners.click();assert.equal(h.nodes.get('mateNext').disabled,false);
  h.nodes.get('mateNext').listeners.click();assert.equal(new Chess(h.state.fen).in_checkmate(),true);
});

test('click selection survives a stationary drag before the destination is pressed',()=>{
  const h=harness();h.nodes.get('matePractice').listeners.click();
  h.press('e7');assert.equal(h.config.onDrop('e7','e7'),'snapback');h.config.onSnapEnd();h.press('e8');
  assert.equal(new Chess(h.state.fen).in_checkmate(),true);
  assert.match(h.nodes.get('mateFeedback').textContent,/Corretto: Qe8#/);
});

test('only solving the final mate records completion; navigation and reveal do not',async()=>{
  const h=harness();h.nodes.get('mateNext').listeners.click();h.nodes.get('mateReveal').listeners.click();
  assert.equal(h.requests.length,0);
  h.nodes.get('matePractice').listeners.click();h.config.onDrop('e7','e6');
  assert.equal(h.requests.length,0);
  h.config.onDrop('e7','e8');await new Promise(setImmediate);
  assert.equal(h.requests.length,1);
  assert.equal(h.requests[0].payload.move,'e7e8');
  assert.equal(h.requests[0].payload.example_hash,'fingerprint');
  assert.equal(h.requests[0].headers['X-CSRFToken'],'test');
  assert.equal(h.nodes.get('mateCompletedCount').textContent,'1 / 4');
  assert.equal(h.nodes.get('mateExamplesProgress').value,1);
  assert.equal(h.storage.size,0);
  h.nodes.get('matePractice').listeners.click();h.config.onDrop('e7','e8');await new Promise(setImmediate);
  assert.equal(h.requests.length,1);
});

test('failed saves stay pending and can be retried without falsely marking the example complete',async()=>{
  let attempts=0;
  const h=harness({fetch:async()=>{if(attempts++===0)throw new Error('Offline');return {ok:true,json:async()=>({ok:true,completed_count:1,total_examples:4})};}});
  h.nodes.get('matePractice').listeners.click();h.config.onDrop('e7','e8');await new Promise(setImmediate);
  assert.equal(h.nodes.get('mateSaveRetry').hidden,false);
  assert.equal(h.nodes.get('mateExamplesProgress'),undefined);
  assert.equal(h.storage.size,1);
  await h.nodes.get('mateSaveRetry').listeners.click();
  assert.equal(h.requests.length,2);
  assert.equal(h.storage.size,0);
  assert.equal(h.nodes.get('mateExamplesProgress').value,1);
});

test('pending completion survives reloading and previously completed examples do not resubmit',async()=>{
  const storage=new Map([['mateExamplePending:kingQueen:fingerprint','e7e8']]);
  const h=harness({storage});await new Promise(setImmediate);
  assert.equal(h.requests.length,1);assert.equal(storage.size,0);
  const completed=harness({completed:true});completed.nodes.get('matePractice').listeners.click();completed.config.onDrop('e7','e8');
  assert.equal(completed.requests.length,0);
});
