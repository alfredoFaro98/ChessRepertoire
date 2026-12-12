const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const Comments=require('../static/repertoire/js/opening-comments.js');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess||mod;
function panel(positions,options={}){
  const nodes=new Map();const element={hidden:true,querySelector(selector){if(!nodes.has(selector))nodes.set(selector,{hidden:true,textContent:'',addEventListener(key,fn){this[key]=fn;}});return nodes.get(selector);}};
  return {nodes,element,comments:new Comments({element,positions,...options})};
}
const positions=[
  {ply:0,label:'Posizione iniziale',comment:'',symbols:[]},
  {ply:1,label:'1. d4',comment:'Quale centro?',symbols:[]},
  {ply:2,label:'1… d5',comment:'Controlla e4.',symbols:['!']},
  {ply:3,label:'2. c4',comment:'',symbols:['??']},
  {ply:4,label:'2… e6',comment:'Sostieni d5.',symbols:[]}
];
test('comments are shown only at their own position without revealing future explanations',()=>{
  const h=panel(positions);h.comments.show(0);assert.equal(h.element.hidden,true);
  h.comments.show(1);assert.equal(h.nodes.get('[data-comment-text]').textContent,'Quale centro?');
  assert.equal(h.comments.show(2,{pause:true}),true);assert.equal(h.nodes.get('[data-comment-label]').textContent,'1… d5 !');
  h.comments.show(3);assert.equal(h.nodes.get('[data-comment-label]').textContent,'2. c4 ??');assert.equal(h.nodes.get('[data-comment-text]').textContent,'');
});
test('Continue advances once and resetting the position clears a pending pause',()=>{
  let count=0;const h=panel(positions,{onContinue:()=>count++});h.comments.show(2,{pause:true});
  const button=h.nodes.get('[data-comment-continue]');button.click();button.click();assert.equal(count,1);assert.equal(h.comments.waiting,false);
  h.comments.show(2,{pause:true});h.comments.show(0);button.click();assert.equal(count,1);assert.equal(button.hidden,true);
});
test('reader navigation jumps between annotated positions and renders notes as plain text',()=>{
  const jumps=[];const h=panel([{ply:0,label:'Inizio',comment:'<img src=x onerror=alert(1)>',symbols:[]},...positions.slice(1)],{onJump:ply=>jumps.push(ply)});
  h.comments.show(0);assert.equal(h.nodes.get('[data-comment-text]').textContent,'<img src=x onerror=alert(1)>');
  assert.equal(h.nodes.get('[data-comment-prev]').disabled,true);h.nodes.get('[data-comment-next]').click();assert.deepEqual(jumps,[1]);
  h.comments.show(4);assert.equal(h.nodes.get('[data-comment-next]').disabled,true);h.nodes.get('[data-comment-prev]').click();assert.deepEqual(jumps,[1,3]);
});
test('Black training waits on the annotated Black position before playing White, then saves completion',()=>{
  const game=new Chess();game.move('d4');const events=[];
  const context={game,Chess,replay:{reviewing:false},ChessPromotion:require('../static/repertoire/js/promotion.js'),sideToTrain:'b',lineaCompletata:false,idx:1,movesSAN:['d4','d5','c4','e6'],sessionCorrectMoves:0,sessionWrongAttempts:0,completionSent:false,
    board:{position(){}},addMoveChip(){},hideHintArrow(){},setFeedback(){},updateProgress(){},saveCurrentSession(){},evaluateCurrentPosition(){},
    restartBtn:{style:{}},nextLineBtn:null,postTrainingEvent:event=>{events.push(event);return Promise.resolve(null);},compCountInline:null,lineAccuracyEl:null,lineMistakesEl:null};
  const h=panel(positions,{onContinue:()=>context.continueLine()});context.openingComments=h.comments;
  const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/line_training.html'),'utf8');
  vm.createContext(context);vm.runInContext(template.slice(template.indexOf('  function trainingInputGame('),template.indexOf('  function onDragStart(')),context);
  assert.equal(context.processMove('d7','d5'),true);assert.equal(context.idx,2);assert.equal(game.turn(),'w');assert.equal(h.comments.waiting,true);
  assert.equal(h.nodes.get('[data-comment-text]').textContent,'Controlla e4.');assert.equal(events.length,0);
  h.nodes.get('[data-comment-continue]').click();assert.equal(context.idx,3);assert.equal(game.turn(),'b');assert.equal(h.nodes.get('[data-comment-label]').textContent,'2. c4 ??');
  assert.equal(context.processMove('e7','e6'),true);assert.equal(context.lineaCompletata,true);assert.equal(events.length,1);assert.equal(events[0].event,'completed');
  assert.equal(h.nodes.get('[data-comment-text]').textContent,'Sostieni d5.');assert.equal(h.comments.waiting,false);
});
