const test=require('node:test'),assert=require('node:assert/strict');
const Study=require('../static/repertoire/js/line-study.js');
function harness(length=4){
  const queue=new Map(),events=[];let id=0;
  const study=new Study(length,(index,playing)=>events.push({index,playing}),{setTimer(fn){queue.set(++id,fn);return id;},clearTimer(key){queue.delete(key);}});
  return {study,events,queue,tick(){const [key,fn]=queue.entries().next().value||[];if(fn){queue.delete(key);fn();}}};
}
test('manual navigation clamps to valid positions and cancels autoplay',()=>{
  const h=harness();h.study.go(99);assert.equal(h.study.index,3);h.study.step(-1);assert.equal(h.study.index,2);
  h.study.play();assert.equal(h.queue.size,1);h.study.go(1);assert.equal(h.queue.size,0);assert.equal(h.study.playing,false);
  h.study.go(-100);assert.equal(h.study.index,0);
});
test('playback stops at the final position and cannot leave a pending timer',()=>{
  const h=harness();h.study.play();h.tick();h.tick();h.tick();
  assert.equal(h.study.index,3);assert.equal(h.study.playing,false);assert.equal(h.queue.size,0);
  h.study.play();assert.equal(h.study.index,0);assert.equal(h.study.playing,true);
});
test('repeat explicitly restarts the line and changing speed replaces its timer',()=>{
  const h=harness(3);h.study.play(900,true);h.tick();h.tick();assert.equal(h.study.index,2);
  h.tick();assert.equal(h.study.index,0);assert.equal(h.study.playing,true);
  h.study.play(450,true);assert.equal(h.queue.size,1);h.study.stop();assert.equal(h.queue.size,0);
});
test('an empty move list has no autoplay or invalid position',()=>{
  const h=harness(1);h.study.play();assert.equal(h.queue.size,0);h.study.step(1);assert.equal(h.study.index,0);
});
