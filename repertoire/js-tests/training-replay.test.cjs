const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const Replay=require('../static/repertoire/js/training-replay.js');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess||mod;
function harness(fen) {
  const game=new Chess(fen),events={},status={},button={addEventListener(key,fn){this[key]=fn;}},positions=[],display=[];
  let modal=false;
  const element={classList:{toggle(){}},querySelector:selector=>selector==='[data-replay-status]'?status:button};
  const document={addEventListener:(key,fn)=>events[key]=fn,querySelector:()=>modal?{}:null};
  const replay=new Replay({game,element,document,board:{position:(...args)=>positions.push(args)},onPosition:p=>display.push(p)});
  const key=(value,options={})=>{let prevented=false;events.keydown({key:value,target:{closest:()=>false},preventDefault(){prevented=true;},...options});return prevented;};
  function move(san){game.move(san);replay.record(game.fen(),san);}
  return {game,replay,status,button,positions,display,key,move,modal:value=>{modal=value;}};
}
test('Left and Right review played moves while leaving the live game and its history unchanged',()=>{
  const h=harness();h.move('d4');h.move('d5');h.move('c4');const live=h.game.fen(),history=h.game.history();
  h.key('ArrowLeft');assert.equal(h.replay.cursor,2);assert.equal(h.replay.reviewing,true);assert.equal(h.positions.at(-1)[0],h.replay.frames[2].fen);
  assert.equal(h.button.hidden,false);assert.equal(h.game.fen(),live);assert.deepEqual(h.game.history(),history);
  h.key('ArrowLeft');assert.equal(h.replay.cursor,1);h.key('ArrowRight');assert.equal(h.replay.cursor,2);
  h.key('ArrowRight');assert.equal(h.replay.reviewing,false);assert.equal(h.positions.at(-1)[0],live);assert.equal(h.button.hidden,true);
});
test('navigation stops at the initial position and never reveals unplayed moves',()=>{
  const h=harness(),initial=h.game.fen();h.key('ArrowRight');h.key('ArrowLeft');assert.equal(h.replay.reviewing,false);
  h.move('e4');for(let i=0;i<5;i++)h.key('ArrowLeft');assert.equal(h.replay.cursor,0);assert.equal(h.replay.fen,initial);
  for(let i=0;i<5;i++)h.key('ArrowRight');assert.equal(h.replay.reviewing,false);assert.equal(h.replay.frames.length,2);
});
test('End, Resume and changing the training side reset the review position',()=>{
  const h=harness();h.move('e4');h.move('e5');h.key('ArrowLeft');h.key('End');assert.equal(h.replay.reviewing,false);
  h.key('ArrowLeft');h.button.click();assert.equal(h.replay.reviewing,false);
  h.key('ArrowLeft');h.game.reset();h.replay.reset(h.game.fen());assert.equal(h.replay.frames.length,1);assert.equal(h.replay.reviewing,false);
});
test('text inputs, modal dialogs and modified shortcuts retain their normal keyboard behaviour',()=>{
  const h=harness();h.move('e4');assert.equal(h.key('ArrowLeft',{target:{closest:()=>true}}),false);
  h.modal(true);assert.equal(h.key('ArrowLeft'),false);h.modal(false);
  assert.equal(h.key('ArrowLeft',{altKey:true}),false);assert.equal(h.key('ArrowLeft',{ctrlKey:true}),false);
  assert.equal(h.replay.reviewing,false);
});
test('snapshots preserve en passant, castling and promotion without replaying or undoing the live game',()=>{
  const h=harness();for(const san of ['e4','a6','e5','d5','exd6','exd6','Nf3','Nf6','Be2','Be7','O-O','O-O'])h.move(san);
  const live=h.game.fen();h.replay.go(4);assert.match(h.replay.fen,/ d6 /);h.replay.resume();assert.equal(h.replay.fen,live);
  const p=harness('k7/6P1/8/8/8/8/8/7K w - - 0 1');p.move('g8=N');p.key('ArrowLeft');assert.equal(new Chess(p.replay.fen).get('g7').type,'p');
  p.key('ArrowRight');assert.equal(p.game.get('g8').type,'n');
});
for(const name of ['line_training','finale_line_training']) {
  test(name+': board moves and drag are blocked while reviewing, without changing counters',()=>{
    const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/'+name+'.html'),'utf8');
    const context={replay:{reviewing:true},sessionCorrectMoves:3,sessionWrongAttempts:1,game:{move(){throw Error('Live game must not be changed');}}};
    vm.createContext(context);
    vm.runInContext(template.slice(template.indexOf('  function processMove('),template.indexOf('  function onDrop(')),context);
    assert.equal(context.processMove('e2','e4'),false);assert.equal(context.onDragStart('e2','wP'),false);
    assert.equal(context.sessionCorrectMoves,3);assert.equal(context.sessionWrongAttempts,1);
  });
}
