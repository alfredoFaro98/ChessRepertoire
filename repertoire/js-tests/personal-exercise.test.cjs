const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess || mod;
const source=fs.readFileSync(path.join(__dirname,'../static/repertoire/js/personal-exercise.js'),'utf8');
function harness() {
  const nodes=new Map(),requests=[],storage=new Map();let config,offline=false;
  function element(id){if(!nodes.has(id))nodes.set(id,{textContent:'',hidden:false,disabled:false,dataset:{total:1},listeners:{},classList:{add(){},remove(){}},addEventListener(name,fn){this.listeners[name]=fn;}});return nodes.get(id);}
  element('exercise-data').textContent=JSON.stringify({id:1,fen:new Chess().fen(),token:'signed-attempt',url:'/result/'});
  const context={Chess,window:{addEventListener(){}},document:{cookie:'csrftoken=csrf',getElementById:element,querySelectorAll:()=>[],querySelector:()=>null},
    Chessboard:(id,options)=>{config=options;return {position(){}};},AbortController,setTimeout:()=>1,clearTimeout(){},
    sessionStorage:{getItem:key=>storage.get(key),setItem:(key,value)=>storage.set(key,value),removeItem:key=>storage.delete(key)},
    fetch:async(url,options)=>{requests.push(JSON.parse(options.body));if(offline)throw new Error('offline');return {ok:true,json:async()=>({ok:true,success:true,assisted:false,solution:['e2e4','e7e5'],san:['e4','e5'],due_at:'2026-11-30T12:00:00Z',successes:1,attempts:1,due_count:0})};},
  };
  vm.runInNewContext(source,context);
  function press(square){const el={dataset:{square},classList:{add(){},remove(){}}};element('exerciseBoard').listeners.mousedown({target:{closest:()=>el}});}
  return {press,config,requests,nodes,setOffline:value=>{offline=value;}};
}
test('two clicks submit the selected move even when a stationary drag ends between them',async()=>{
  const h=harness();h.press('e2');assert.equal(h.config.onDrop('e2','e2'),'snapback');h.press('e4');await new Promise(setImmediate);
  assert.equal(h.requests.length,1);assert.equal(h.requests[0].move,'e2e4');assert.equal(h.nodes.get('exerciseFeedback').textContent,'Corretto!');
});
test('a pending answer prevents further moves and retries the original signed attempt',async()=>{
  const h=harness();h.setOffline(true);h.press('e2');h.press('e4');await new Promise(setImmediate);
  h.press('e7');h.press('e5');assert.equal(h.requests.length,1);
  h.setOffline(false);h.nodes.get('retryExerciseSave').listeners.click();await new Promise(setImmediate);
  assert.deepEqual(h.requests[0],h.requests[1]);assert.equal(h.nodes.get('exerciseStats').textContent.startsWith('1/1'),true);
});
