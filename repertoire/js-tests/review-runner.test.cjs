const test=require('node:test'), assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm'), path=require('node:path');
const mod=require('../static/vendor/chessjs/chess.min.js'), Chess=mod.Chess || mod;
const source=fs.readFileSync(path.join(__dirname,'../static/repertoire/js/review-runner.js'),'utf8');
function setup(existing=[],fail=false,pause=false) {
  const context={window:{},Chess};vm.runInNewContext(source,context);
  const board=new Chess(), frames=[{fen:board.fen()}];board.move('e4');frames.push({fen:board.fen()});
  const analyses=new Map(existing), calls=[], saved=[];
  let disposed=false,runner;
  runner=new context.window.ChessReviewRunner({frames,analyses,
    engineFactory:options=>({analyse(fen){calls.push(fen);queueMicrotask(()=>options.onComplete({fen,cp:10,mate:null,pv:fen===frames[0].fen?'e2e4':'e7e5',depth:14,engine:'Test'}));},dispose(){disposed=true;}}),
    save:async payload=>{if(fail)throw new Error('offline');saved.push(payload);return {analysis:payload,reviews:[]};},
    onSaved:()=>{if(pause)runner.pause();},
  });
  return {runner,calls,saved,analyses,disposed:()=>disposed};
}
const config={depth:14,movetime:500,indices:[0,1]};
test('completed positions are skipped and new results are persisted before advancing',async()=>{
  const h=setup([[0,{depth:14,movetime:500}]]);await h.runner.run(config);
  assert.equal(h.calls.length,1);assert.equal(h.saved[0].ply,1);assert.equal(h.analyses.size,2);assert.equal(h.disposed(),true);
});
test('pausing saves the current position and a second run resumes the remaining work',async()=>{
  const h=setup([],false,true);await h.runner.run(config);assert.equal(h.analyses.size,1);
  await h.runner.run(config);assert.equal(h.analyses.size,2);assert.equal(h.calls.length,2);
});
test('a failed save stops the batch without claiming that position was saved',async()=>{
  const h=setup([],true);await assert.rejects(h.runner.run(config),/offline/);
  assert.equal(h.calls.length,1);assert.equal(h.analyses.size,0);assert.equal(h.disposed(),true);assert.equal(h.runner.running,false);
});

test('an older engine is recalculated even at a greater depth and budget, then resumes without repeating',async()=>{
  const h=setup([[0,{depth:30,movetime:10000,engine:'Stockfish 2018-11-29 Multi-Variant'}]]);
  const upgrade={...config,engineName:'Test'};
  await h.runner.run(upgrade);
  assert.deepEqual(h.saved.map(item=>item.ply),[0,1]);
  assert.equal(h.analyses.get(0).engine,'Test');
  await h.runner.run(upgrade);
  assert.equal(h.calls.length,2);
});

test('a terminal result needs no engine upgrade',async()=>{
  const h=setup([[0,{depth:0,movetime:0,engine:'Posizione conclusa'}]]);
  await h.runner.run({...config,engineName:'Test'});
  assert.deepEqual(h.saved.map(item=>item.ply),[1]);
});
