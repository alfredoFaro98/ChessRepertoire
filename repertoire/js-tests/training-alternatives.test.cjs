const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const Alternatives=require('../static/repertoire/js/training-alternatives.js');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess||mod;
test('known alternatives name the matching line and retain the current expected reply',()=>{
  const game=new Chess();game.move('d4');
  const helper=new Alternatives({[Alternatives.positionKey(game)]:{g8f6:{number:2,title:'Indiana'}}});
  const move=game.move('Nf6');game.undo();const feedback=helper.describe(game,move,'d5');
  assert.equal(feedback.kind,'alternative');assert.match(feedback.text,/1… Nf6/);assert.match(feedback.text,/Indiana/);assert.match(feedback.text,/alleniamo 1… d5/);
});
test('a merely legal move is described as outside the line without judging its chess quality',()=>{
  const game=new Chess();game.move('d4');const move=game.move('a6');game.undo();const feedback=new Alternatives().describe(game,move,'d5');
  assert.equal(feedback.kind,'off-line');assert.match(feedback.text,/Fuori dalla linea/);assert.doesNotMatch(feedback.text,/alternativa|Sbagliato/);
});
test('position keys match transpositions but preserve castling and legal en passant',()=>{
  const a=new Chess(),b=new Chess();for(const m of ['Nf3','a6','a4'])a.move(m);for(const m of ['a4','a6','Nf3'])b.move(m);
  assert.equal(Alternatives.positionKey(a),Alternatives.positionKey(b));
  const ep=new Chess('7k/8/8/3pP3/8/8/8/7K w - d6 0 2'),plain=new Chess('7k/8/8/3pP3/8/8/8/7K w - - 0 2');
  assert.notEqual(Alternatives.positionKey(ep),Alternatives.positionKey(plain));
});
test('promotion choices remain different moves in the repertoire index',()=>{
  const game=new Chess('k7/6P1/8/8/8/8/8/7K w - - 0 1'),key=Alternatives.positionKey(game);
  const helper=new Alternatives({[key]:{g7g8n:{number:2,title:'Sottopromozione'}}});
  const queen=game.move({from:'g7',to:'g8',promotion:'q'});game.undo();assert.equal(helper.describe(game,queen,'g8=R').kind,'off-line');
  const knight=game.move({from:'g7',to:'g8',promotion:'n'});game.undo();assert.equal(helper.describe(game,knight,'g8=R').kind,'alternative');
});
for(const name of ['line_training','finale_line_training']) {
  test(name+': an alternative rolls back and remains an off-line training attempt',()=>{
    const game=new Chess();game.move('d4');const before=game.fen(),events=[],feedback=[];
    const context={game,replay:{reviewing:false},lineaCompletata:false,openingComments:{waiting:false},sideToTrain:'b',
      ChessPromotion:require('../static/repertoire/js/promotion.js'),idx:1,movesSAN:['d4','d5','c4','e6'],sessionWrongAttempts:0,sessionCorrectMoves:0,
      alternatives:new Alternatives({[Alternatives.positionKey(game)]:{g8f6:{number:2,title:'Indiana'}}}),updateProgress(){},saveCurrentSession(){},
      postTrainingEvent:data=>events.push(data),setFeedback:(text,kind)=>feedback.push({text,kind}),board:{position(){}},showHintArrow(){},Chess};
    const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/'+name+'.html'),'utf8');
    vm.createContext(context);vm.runInContext(template.slice(template.indexOf(name==='line_training'?'  function trainingInputGame(':'  function processMove('),template.indexOf('  function onDragStart(')),context);
    assert.equal(context.processMove('g8','f6'),false);assert.equal(context.idx,1);assert.equal(game.fen(),before);
    assert.equal(feedback[0].kind,'alternative');assert.equal(events[0].event,'mistake');assert.equal(events[0].expected_move,'d5');assert.equal(context.sessionCorrectMoves,0);
  });
}
