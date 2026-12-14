const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const Store=require('../static/repertoire/js/opening-training-progress.js');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess||mod;
const template=fs.readFileSync(require('node:path').join(__dirname,'../templates/repertoire/line_training.html'),'utf8');
function storage(){const data=new Map();return {getItem:k=>data.get(k)||null,setItem:(k,v)=>data.set(k,v)};}
const moves=['d4','d5','c4','e6'];
function checkpoint(extra={}){return {signature:'abc',side:'b',idx:2,correct:1,wrong:2,waiting:true,completed:false,completionSent:false,...extra};}

test('checkpoints survive another instance, retain other lines and reject edited sources',()=>{
  const memory=storage(),a=new Store(1,memory),b=new Store(1,memory);
  a.save(10,checkpoint());b.save(20,checkpoint({idx:3,waiting:false}));
  assert.equal(a.get(10,'abc').idx,2);assert.equal(a.get(20,'abc').idx,3);assert.equal(a.get(10,'edited'),null);
  b.clearLine(10);assert.equal(a.get(10,'abc'),null);assert.ok(a.get(20,'abc'));
});
test('a new round clears only this opening and leaves pending score receipts untouched',()=>{
  const memory=storage(),a=new Store(1,memory),b=new Store(2,memory);
  memory.setItem('chessTrainingPendingEvents','pending');a.save(10,checkpoint());b.save(20,checkpoint());
  assert.equal(a.newRound(),true);assert.equal(a.read().round,2);assert.equal(a.get(10,'abc'),null);
  assert.ok(b.get(20,'abc'));assert.equal(memory.getItem('chessTrainingPendingEvents'),'pending');
});
test('corrupt or unavailable storage never breaks training',()=>{
  const memory=storage(),a=new Store(1,memory);memory.setItem(a.key,'broken json');assert.equal(a.read().round,1);
  const blocked=new Store(2,{getItem(){throw Error();},setItem(){throw Error();}});
  assert.equal(blocked.get(1,'abc'),null);assert.equal(blocked.save(1,checkpoint()),false);assert.equal(blocked.newRound(),false);
});
test('validation replays SAN and rejects inconsistent counters, positions or completion receipts',()=>{
  const s=new Store(1,storage());assert.ok(s.validate(checkpoint(),moves,Chess));
  assert.ok(s.validate(checkpoint({idx:3,waiting:false}),moves,Chess));
  assert.ok(s.validate(checkpoint({idx:4,correct:2,waiting:false,completed:true,completionSent:true}),moves,Chess));
  for(const extra of [{idx:5},{wrong:-1},{correct:9},{waiting:false},{completed:true},{completionSent:true}])
    assert.equal(s.validate(checkpoint(extra),moves,Chess),null);
  assert.equal(s.validate(checkpoint(),['d4','illegal'],Chess),null);
});

test('resuming a line cannot override the color assigned to its opening',()=>{
  const s=new Store(1,storage()),black=checkpoint();
  const white=checkpoint({side:'w',idx:1,correct:1});
  assert.equal(s.validate(black,moves,Chess,'b'),black);
  assert.equal(s.validate(white,moves,Chess,'w'),white);
  assert.equal(s.validate(black,moves,Chess,'w'),null);
  assert.equal(s.validate(white,moves,Chess,'b'),null);
});
function restore(state){
  const chips=[],frames=[],events=[],game=new Chess();
  const context={game,movesSAN:moves,idx:0,sideToTrain:'b',sessionCorrectMoves:0,sessionWrongAttempts:0,lineaCompletata:false,completionSent:false,
    replay:{reset:fen=>{frames.length=0;frames.push(fen);}},clearMovelists(){chips.length=0;},
    addMoveChip:(san,mine,num)=>{chips.push({san,mine,num});frames.push(game.fen());},
    board:{orientation(){},position(fen){context.displayed=fen;}},openingComments:{show(idx,options){context.note={idx,...options};}},
    restartBtn:{style:{}},nextLineBtn:{classList:{toggle(){}}},setFeedback(){},updateProgress(){},rememberTrainingSession(){},evaluateCurrentPosition(){},saveCurrentSession(){},
    postTrainingEvent:event=>events.push(event)};
  vm.createContext(context);vm.runInContext(template.slice(template.indexOf('  function restoreSession('),template.indexOf('  function setFeedback(')),context);
  vm.runInContext(template.slice(template.indexOf('  function continueLine('),template.indexOf('  function onDragStart(')),context);
  context.restoreSession(state);return {context,chips,frames,events,game};
}
test('restoring a paused comment reconstructs the live board, replay and exact counters without scoring',()=>{
  const h=restore(checkpoint());assert.equal(h.game.fen(),h.context.displayed);assert.equal(h.frames.length,4);
  assert.deepEqual(h.chips.map(c=>c.san),['d4','d5','c4']);assert.equal(h.context.sessionWrongAttempts,2);assert.equal(h.context.sessionCorrectMoves,1);
  assert.equal(h.context.note.idx,3);assert.equal(h.context.note.previousPly,2);assert.equal(h.events.length,0);
});
test('restoring a completed line cannot submit a second completion',()=>{
  const h=restore(checkpoint({idx:4,correct:2,waiting:false,completed:true,completionSent:true}));
  assert.equal(h.events.length,0);assert.equal(h.context.completionSent,true);assert.equal(h.context.lineaCompletata,true);
  assert.equal(h.context.restartBtn.style.display,'inline-flex');assert.equal(h.frames.length,5);
});
