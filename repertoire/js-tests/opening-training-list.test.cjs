const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const Store=require('../static/repertoire/js/opening-training-progress.js');
const source=fs.readFileSync(require('node:path').join(__dirname,'../static/repertoire/js/opening-training-list.js'),'utf8');
function harness(states={},lastLineId=null,side){
  const data=new Map(),storage={getItem:k=>data.get(k)||null,setItem:(k,v)=>data.set(k,v)};
  const store=new Store(1,storage),lines=[1,2].map(id=>({id,signature:'sig',url:'/line/'+id,title:'Linea '+id}));
  store.write({version:1,round:3,sessions:states,lastLineId});
  const cards=lines.map(line=>{
    const span={},play={dataset:{url:line.url},querySelector:()=>span,setAttribute(k,v){this[k]=v;}},main={},status={};
    return {dataset:{trainingLine:String(line.id)},play,main,status,span,querySelector:s=>s==='[data-line-play]'?play:s==='.linea-main'?main:status};
  });
  const nodes={openingTraining:{dataset:{root:1,side}},'opening-training-lines':{textContent:JSON.stringify(lines)},openingResume:{},openingRoundStatus:{},
    openingNewRound:{addEventListener(k,fn){this[k]=fn;}}};
  const events={},window={localStorage:storage,addEventListener:(k,fn)=>events[k]=fn,location:{assign:url=>window.destination=url}};
  vm.runInNewContext(source,{OpeningTrainingProgress:class extends Store{constructor(id){super(id,storage);}},window,
    document:{getElementById:id=>nodes[id],querySelectorAll:()=>cards}});
  return {nodes,cards,events,store,window};
}
const state=(completed=false)=>({signature:'sig',completed,correct:1});
test('play, resume and repeat links reflect each line and the last active line',()=>{
  const h=harness({1:state(true),2:state()},'2');
  assert.equal(h.cards[0].span.textContent,'Ripeti');assert.equal(h.cards[0].main.href,'/line/1?restart=1');
  assert.equal(h.cards[1].span.textContent,'Riprendi');assert.equal(h.cards[1].status.textContent,'1 mossa · in corso');
  assert.equal(h.nodes.openingResume.href,'/line/2');assert.match(h.nodes.openingRoundStatus.textContent,/1\/2/);
});
test('completing the last visited line proposes the next unfinished one, then hides resume at round end',()=>{
  const h=harness({1:state(true)},'1');assert.equal(h.nodes.openingResume.textContent,'▶ Prossima linea');assert.equal(h.nodes.openingResume.href,'/line/2');
  h.store.save(2,state(true));h.events.pageshow();assert.equal(h.nodes.openingResume.hidden,true);assert.match(h.nodes.openingRoundStatus.textContent,/2\/2/);
});
test('new round resets the local round and navigates to the first canonical line',()=>{
  const h=harness({1:state(true),2:state(true)},'2');h.nodes.openingNewRound.click();
  assert.equal(h.store.read().round,4);assert.deepEqual(h.store.read().sessions,{});assert.equal(h.window.destination,'/line/1');
});

test('a session played from the other color does not complete the assigned repertoire round',()=>{
  const h=harness({1:{...state(true),side:'w'},2:{...state(),side:'b'}},'1','b');
  assert.equal(h.cards[0].span.textContent,'Play');
  assert.equal(h.cards[0].status.textContent,'');
  assert.equal(h.cards[1].span.textContent,'Riprendi');
  assert.match(h.nodes.openingRoundStatus.textContent,/0\/2/);
});
