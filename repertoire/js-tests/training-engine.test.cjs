const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess||mod;
const read=name=>fs.readFileSync(path.join(__dirname,'../static/repertoire/js/'+name),'utf8');
function harness(){
  let worker;
  class Worker{constructor(){worker=this;this.commands=[];}postMessage(x){this.commands.push(x);}terminate(){}reply(x){this.onmessage({data:x});}}
  const nodes=Object.fromEntries(['evalBar','evalScore','evalFill','engineStatus','engineLine'].map(id=>[id,{style:{},textContent:'',setAttribute(k,v){this[k]=v;}}]));
  const window={addEventListener(){}},context={window,Chess,Worker,setTimeout:()=>1,clearTimeout(){},document:{getElementById:id=>nodes[id]}};
  vm.createContext(context);vm.runInContext(read('engine.js'),context);context.ChessEngine=window.ChessEngine;
  vm.runInContext(read('training-engine.js'),context);
  const engine=window.createTrainingEngine('stockfish.js');
  worker.reply('uciok');worker.reply('readyok');
  return {engine,worker,nodes};
}
function mate(sans){const game=new Chess();for(const san of sans)game.move(san);assert.ok(game.in_checkmate());return game.fen();}
const blackMate=mate(['f3','e5','g4','Qh4#']);
const whiteMate=mate(['e4','e5','Qh5','Nc6','Bc4','Nf6','Qxf7#']);
test('completed checkmates display # and the full winning color without waiting for Stockfish',()=>{
  for(const [fen,height,winner] of [[whiteMate,'100%','Bianco'],[blackMate,'0%','Nero']]){
    const h=harness();h.engine.analyse(fen);
    assert.equal(h.nodes.evalScore.textContent,'#');assert.equal(h.nodes.evalFill.style.height,height);
    assert.match(h.nodes.evalBar.title,new RegExp(winner));
    assert.equal(h.worker.commands.filter(c=>c.startsWith('go ')).length,0);
    h.engine.setOrientation('black');assert.equal(h.nodes.evalBar.style.justifyContent,'flex-start');
    assert.equal(h.nodes.evalFill.style.height,height);
  }
});
test('stalemate, insufficient material and fifty move draws display a neutral bar and the reason',()=>{
  for(const [fen,reason] of [
    ['7k/5Q2/6K1/8/8/8/8/8 b - - 0 1','Stallo'],
    ['k7/8/8/8/8/8/8/7K w - - 0 1','materiale insufficiente'],
    ['7k/8/8/8/8/8/R7/7K w - - 100 60','50 mosse']]){
    const h=harness();h.engine.analyse(fen);
    assert.equal(h.nodes.evalScore.textContent,'½');assert.equal(h.nodes.evalFill.style.height,'50%');
    assert.match(h.nodes.evalBar.title,new RegExp(reason));
  }
});
test('late search output cannot replace a completed mate and revisiting an earlier position restarts analysis',()=>{
  const h=harness(),initial=new Chess().fen();h.engine.analyse(initial);
  h.engine.analyse(blackMate);assert.equal(h.worker.commands.at(-1),'stop');
  h.worker.reply('info depth 14 score cp 20 pv e2e4');h.worker.reply('bestmove e2e4');
  assert.equal(h.nodes.evalScore.textContent,'#');assert.equal(h.nodes.evalFill.style.height,'0%');
  h.engine.analyse(initial);h.worker.reply('info depth 14 score cp 35 pv e2e4');
  assert.equal(h.nodes.evalScore.textContent,'+0.3');assert.notEqual(h.nodes.evalFill.style.height,'0%');
});
test('forced mates retain the distance to mate and a fully winning bar',()=>{
  for(const value of [3,-2]){
    const h=harness();h.engine.analyse(new Chess().fen());
    h.worker.reply('info depth 14 score mate '+value+' pv e2e4');
    assert.equal(h.nodes.evalScore.textContent,value>0?'M3':'−M2');
    assert.equal(h.nodes.evalFill.style.height,value>0?'100%':'0%');
  }
});
