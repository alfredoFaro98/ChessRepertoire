const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess||mod;
const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/tattica_allena.html'),'utf8');
const source=template.slice(template.indexOf('  function returnRejectedMove('),template.indexOf('  function sendResult('));
const moveEnd=template.slice(template.indexOf('    onMoveEnd: () => {')+'    onMoveEnd: () => '.length,template.indexOf('\n  });',template.indexOf('    onMoveEnd: () => {'))).trim().replace(/,$/,'');
function harness(fen) {
  const game=new Chess(fen),moves=[],positions=[],results=[],timers=[];
  const context={game,puzzle:{moves:['e2e4','e7e5'],player_color:'w'},idx:0,wrongPosition:null,busy:false,returningPiece:false,failed:false,
    board:{move:(...args)=>moves.push(args),position:(...args)=>positions.push(args)},
    canMove:()=>!context.busy,clearClass(){},markLastMove(){},restoreBoardMarks(){},flashWrong(){},setFeedback(){},
    sendResult:(...args)=>results.push(args),sanOf:()=> 'e4',setTimeout:(fn,delay)=>timers.push({fn,delay}),finishPuzzle(){},
    ChessPromotion:{...require('../static/repertoire/js/promotion.js'),choose:async()=> 'q'}};
  vm.createContext(context);vm.runInContext(source+'\nfunction completeReturn() '+moveEnd,context);
  return {context,game,moves,positions,results,timers};
}
test('a wrong click move returns in an animation without changing the game or counting twice',()=>{
  const h=harness(),before=h.game.fen();
  assert.equal(h.context.tryUserMove('d2','d4',undefined,true),false);
  assert.equal(h.game.fen(),before);assert.deepEqual(h.moves,[['d2-d4',false]]);assert.deepEqual(h.positions,[[before,true]]);
  assert.equal(h.context.busy,true);assert.equal(h.results.length,1);
  h.context.tryUserMove('d2','d4',undefined,true);assert.equal(h.results.length,1);assert.equal(h.moves.length,1);
  h.context.completeReturn();assert.equal(h.context.busy,false);assert.equal(h.context.returningPiece,false);
  h.context.tryUserMove('d2','d4',undefined,true);assert.equal(h.results.length,1);assert.equal(h.moves.length,2);
});
test('an illegal click destination animates back without recording a puzzle error',()=>{
  const h=harness(),before=h.game.fen();h.context.tryUserMove('d2','d5',undefined,true);
  assert.equal(h.game.fen(),before);assert.deepEqual(h.moves,[['d2-d5',false]]);assert.deepEqual(h.positions,[[before,true]]);assert.equal(h.results.length,0);
});
test('drag rejection keeps the existing native snapback animation',()=>{
  const h=harness(),before=h.game.fen();assert.equal(h.context.tryUserMove('d2','d4'),false);
  assert.equal(h.game.fen(),before);assert.equal(h.moves.length,0);assert.equal(h.positions.length,0);assert.equal(h.context.busy,false);
});
test('a correct click move continues training without a return animation',()=>{
  const h=harness();assert.equal(h.context.tryUserMove('e2','e4',undefined,true),true);
  assert.equal(h.game.get('e4').type,'p');assert.equal(h.moves.length,0);assert.equal(h.context.returningPiece,false);assert.equal(h.results.length,0);
});
test('a rejected capture restores the captured piece in the original position',()=>{
  const h=harness('rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2');
  const before=h.game.fen();h.context.tryUserMove('e4','d5',undefined,true);
  assert.equal(h.game.fen(),before);assert.equal(h.game.get('d5').color,'b');assert.deepEqual(h.positions,[[before,true]]);
});
