const test=require('node:test'),assert=require('node:assert/strict');
const TacticsSession=require('../static/repertoire/js/tactics-session.js');
function storage(){const map=new Map();return {getItem:k=>map.get(k)||null,setItem:(k,v)=>map.set(k,v),removeItem:k=>map.delete(k)};}
test('session resumes counters and pending saves without counting a puzzle twice',()=>{
  const store=storage(),config={count:2,minutes:0};let s=new TacticsSession(config,store,'x');
  s.begin({id:42});s.pending({puzzle_id:42,success:true});s.complete({id:42},true);
  s=new TacticsSession(config,store,'x');assert.equal(s.state.pending.puzzle_id,42);s.complete({id:42},true);
  assert.equal(s.state.done,1);assert.equal(s.state.solved,1);assert.deepEqual(s.state.seen,[42]);
  s.saved();s.complete({id:43},false);assert.equal(s.ended(),true);assert.equal(s.state.streak,0);
});
test('deadline survives reload and resetting creates a fresh session',()=>{
  let now=1000;const store=storage(),config={count:10,minutes:1};
  let s=new TacticsSession(config,store,'x',()=>now);now=61000;
  s=new TacticsSession(config,store,'x',()=>now);assert.equal(s.remaining(),0);assert.equal(s.ended(),true);
  s.reset();s=new TacticsSession(config,store,'x',()=>now);assert.equal(s.remaining(),60);assert.equal(s.ended(),false);
});
test('unavailable browser storage does not prevent training',()=>{
  const store={getItem(){throw Error()},setItem(){throw Error()},removeItem(){throw Error()}};
  const s=new TacticsSession(null,store,'x');s.begin({id:1});s.complete({id:1},false);assert.equal(s.ended(),false);s.reset();
});

test('server counters survive reload and completing the same saved result does not increment twice',()=>{
  const store=storage();let s=new TacticsSession(null,store,'server');s.state.serverToken='signed';
  s.sync({id:'session',total:1,correct:1,errors:0,streak:1,best_streak:1,ended:false});
  s.complete({id:42},true);assert.equal(s.state.done,1);
  s=new TacticsSession(null,store,'server');assert.equal(s.state.streak,1);assert.equal(s.state.best_streak,1);
  s.sync({id:'session',total:2,correct:1,errors:1,streak:0,best_streak:1,ended:true});
  s.complete({id:43},false);assert.equal(s.state.done,2);assert.equal(s.state.errors,1);assert.equal(s.ended(),true);
});
