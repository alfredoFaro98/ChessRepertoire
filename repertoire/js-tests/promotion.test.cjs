const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const Promotion=require('../static/repertoire/js/promotion.js');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess||mod;
const whiteFen='k7/6P1/8/8/8/8/8/7K w - - 0 1';

test('only legal promotion moves ask for a piece, for both colours and captures',()=>{
  for(const [fen,from,to] of [[whiteFen,'g7','g8'],['7k/8/8/8/8/8/1p6/7K b - - 0 1','b2','b1'],
    ['k6r/6P1/8/8/8/8/8/6K1 w - - 0 1','g7','h8']]) {
    const game=new Chess(fen),before=game.fen();assert.equal(Promotion.requiresPromotion(game,from,to),true);assert.equal(game.fen(),before);
  }
});
test('long pawn jumps, own back rank, off-board drops, empty captures and blocked or pinned pawns do not prompt',()=>{
  const start=new Chess();start.move('d4');
  assert.equal(Promotion.requiresPromotion(start,'d7','d1'),false);
  assert.equal(Promotion.requiresPromotion(start,'d7','d8'),false);
  assert.equal(Promotion.requiresPromotion(start,'d8','d1'),false);
  assert.equal(Promotion.requiresPromotion(start,'d7','offboard'),false);
  assert.equal(Promotion.requiresPromotion(start,'d7','d7'),false);
  assert.equal(Promotion.requiresPromotion(new Chess(whiteFen),'g7','f8'),false);
  assert.equal(Promotion.requiresPromotion(new Chess('k5r1/6P1/8/8/8/8/8/7K w - - 0 1'),'g7','g8'),false);
  assert.equal(Promotion.requiresPromotion(new Chess('k3br2/5P2/8/8/8/8/8/5K2 w - - 0 1'),'f7','e8'),false);
});

function controller(kind,game) {
  let choices=0,resolveChoice;
  const context={game,trainingInputGame:()=>game,replay:{reviewing:false},puzzle:{moves:[]},idx:0,canMove:()=>true,lineaCompletata:false,sideToTrain:game.turn(),openingComments:{waiting:false},practice:true,finished:false,clearSelection(){},
    ChessPromotion:{...Promotion,choose(){choices++;return new Promise(resolve=>{resolveChoice=resolve;});}}};
  let source,name;
  if(kind==='puzzles') {
    const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/tattica_allena.html'),'utf8');
    source=template.slice(template.indexOf('  function tryUserMove('),template.indexOf('  function sendResult('));name='tryUserMove';
  } else if(kind==='mates') {
    const script=fs.readFileSync(path.join(__dirname,'../static/repertoire/js/mate-lesson.js'),'utf8');
    source=script.slice(script.indexOf('  function tryMove('),script.indexOf('  function show('));name='tryMove';
  } else {
    const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/'+kind+'_line_training.html').replace('opening_line_training','line_training'),'utf8');
    source=template.slice(template.indexOf('  function processMove('),template.indexOf('  function onDragStart('));name='processMove';
  }
  vm.createContext(context);vm.runInContext(source,context);
  return {move:context[name],choices:()=>choices,resolve:value=>resolveChoice(value)};
}
for(const kind of ['puzzles','opening','finale','mates']) {
  test(kind+': dropping a pawn on a distant back rank never opens the chooser',()=>{
    const game=new Chess();game.move('d4');const before=game.fen(),h=controller(kind,game);
    assert.equal(h.move('d7','d1'),false);assert.equal(h.choices(),0);assert.equal(game.fen(),before);
  });
  test(kind+': a real promotion still asks, and a changed position cancels its pending move',async()=>{
    const game=new Chess(whiteFen),h=controller(kind,game);assert.equal(h.move('g7','g8'),false);assert.equal(h.choices(),1);
    const changed='k7/6P1/8/8/8/8/8/6K1 w - - 0 1';game.load(changed);h.resolve('n');
    await new Promise(setImmediate);assert.equal(game.fen(),changed);
  });
}
test('repeated input opens one dialog and cancellation does not choose a queen',async()=>{
  const dialogs=[];
  const document={body:{appendChild(){}},createElement(tag){const element={append(){},appendChild(){},setAttribute(){},addEventListener(key,fn){this[key]=fn;},showModal(){},remove(){}};
    if(tag==='dialog')dialogs.push(element);return element;}};
  const context={window:{},document};vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../static/repertoire/js/promotion.js'),'utf8'),context);
  const first=context.window.ChessPromotion.choose();const duplicate=context.window.ChessPromotion.choose();assert.equal(dialogs.length,1);assert.equal(await duplicate,null);
  dialogs[0].returnValue='n';dialogs[0].close();assert.equal(await first,'n');
  const next=context.window.ChessPromotion.choose();dialogs[1].returnValue='';dialogs[1].close();assert.equal(await next,null);
});
