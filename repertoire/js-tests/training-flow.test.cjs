const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess||mod;
const Alternatives=require('../static/repertoire/js/training-alternatives.js');
const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/line_training.html'),'utf8');
const source=template.slice(template.indexOf('  function trainingInputGame('),template.indexOf('  function onDrop('));
function harness(moves=['d4','d5','c4','e6'],notes=[2,4]) {
  const game=new Chess();game.move(moves[0]);const events=[],chips=[],feedback=[];
  const comments={waiting:false,show(ply,{pause=false}={}){this.ply=ply;this.waiting=notes.includes(ply)&&pause;return this.waiting;}};
  const context={game,Chess,replay:{reviewing:false},lineaCompletata:false,openingComments:comments,sideToTrain:'b',
    ChessPromotion:require('../static/repertoire/js/promotion.js'),idx:1,movesSAN:moves,sessionWrongAttempts:0,sessionCorrectMoves:0,completionSent:false,
    alternatives:new Alternatives(),updateProgress(){},saveCurrentSession(){},postTrainingEvent:event=>{events.push(event);return Promise.resolve(null);},setFeedback:(text,kind)=>feedback.push({text,kind}),
    board:{position(){}},addMoveChip:san=>chips.push(san),hideHintArrow(){},showHintArrow(){},evaluateCurrentPosition(){},
    restartBtn:{style:{}},nextLineBtn:{style:{},classList:{add(){}}},compCountInline:null,lineAccuracyEl:null,lineMistakesEl:null};
  vm.createContext(context);vm.runInContext(source,context);return {context,game,comments,events,chips,feedback};
}
test('the opponent replies automatically even when our move has a comment',()=>{
  const h=harness();h.context.processMove('d7','d5');assert.equal(h.comments.waiting,false);assert.equal(h.game.turn(),'b');
  assert.notEqual(h.context.onDragStart('e7','bP'),false);
  assert.equal(h.context.processMove('e7','e6'),true);assert.equal(h.context.idx,4);assert.deepEqual(h.chips,['d5','c4','e6']);
  assert.equal(h.context.sessionCorrectMoves,2);assert.equal(h.context.lineaCompletata,true);assert.equal(h.comments.waiting,false);
  assert.equal(h.events.filter(e=>e.event==='completed').length,1);assert.equal(h.context.nextLineBtn.style.display,'inline-flex');
});
test('an incorrect next move does not roll back the automatic opponent reply',()=>{
  const h=harness();h.context.processMove('d7','d5');const before=h.game.fen();
  assert.equal(h.context.processMove('g8','f6'),false);assert.equal(h.game.fen(),before);assert.equal(h.context.idx,3);assert.equal(h.comments.waiting,false);
  assert.equal(h.events[0].move_index,3);assert.equal(new Chess(h.events[0].fen).turn(),'b');assert.equal(h.feedback.at(-1).kind,'off-line');
  h.context.processMove('e7','e6');assert.equal(h.context.lineaCompletata,true);assert.equal(h.context.sessionCorrectMoves,2);
});

test('Fantasy: d4 is followed immediately by d5, then f3 completes the line',()=>{
  const h=harness(['e4','c6','d4','d5','f3'],[3,5]);
  h.game.reset();h.context.idx=0;h.context.sideToTrain='w';
  h.context.processMove('e2','e4');h.context.processMove('d2','d4');
  assert.equal(h.context.idx,4);assert.equal(h.game.get('d5').type,'p');assert.equal(h.game.turn(),'w');
  assert.equal(h.comments.waiting,false);assert.equal(h.context.sessionCorrectMoves,2);
  h.context.processMove('f2','f3');assert.equal(h.context.lineaCompletata,true);
  assert.equal(h.events.filter(e=>e.event==='completed').length,1);
});
test('a final automatic reply does not require Continue before completing a line',()=>{
  const h=harness(['d4','d5','c4'],[2]);h.context.processMove('d7','d5');
  assert.equal(h.context.idx,3);assert.equal(h.context.lineaCompletata,true);assert.equal(h.comments.waiting,false);assert.equal(h.events[0].event,'completed');
});
test('the preview handles a capture onto a square currently occupied by our own pawn',()=>{
  const moves=['d4','d5','c4','e6','Nc3','Nf6','Bg5','Be7','e3','O-O','Nf3','h6','Bh4','b6','cxd5','Nxd5'];
  const h=harness(moves,[14]);h.game.reset();for(const san of moves.slice(0,14))h.game.move(san);
  h.context.idx=14;h.comments.waiting=true;assert.equal(h.game.get('d5').color,'b');
  assert.equal(h.context.processMove('f6','d5'),true);assert.equal(h.game.get('d5').type,'n');assert.equal(h.context.idx,16);
  assert.deepEqual(h.chips,['cxd5','Nxd5']);assert.equal(h.context.lineaCompletata,true);
});
