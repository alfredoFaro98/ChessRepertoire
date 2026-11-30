const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess || mod;
const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/finale_line_detail.html'),'utf8');
const renderer=template.slice(template.indexOf('function findSource('),template.indexOf("document.getElementById('nextMove').onclick"));
const lessons=JSON.parse(fs.readFileSync(path.join(__dirname,'../data/endgames-lessons.json'),'utf8'));
function pieces(chess){
  const result={};for(const file of 'abcdefgh')for(const rank of '12345678'){
    const piece=chess.get(file+rank);if(piece)result[file+rank]=piece.color+piece.type.toUpperCase();
  }return result;
}
function mirrorFen(fen){
  const fields=fen.split(' ');
  fields[0]=fields[0].split('/').reverse().join('/').replace(/[a-z]/gi,c=>c===c.toLowerCase()?c.toUpperCase():c.toLowerCase());
  fields[1]=fields[1]==='w'?'b':'w';return fields.join(' ');
}
for(const mirrored of [false,true])test(`endgame study viewer reproduces every ${mirrored?'colour-mirrored':'original'} verified line`,()=>{
  for(const chapter of lessons.chapters)for(const topic of chapter.topics){
    const game=new Chess(mirrored?mirrorFen(topic.fen):topic.fen);
    const context={board:pieces(game),enPassantSquare:null,draw(){},highlightCells(){}};
    vm.runInNewContext(renderer,context);
    for(const uci of topic.uci){
      const square=value=>mirrored?value[0]+String(9-Number(value[1])):value;
      const colour=game.turn();
      const move=game.move({from:square(uci.slice(0,2)),to:square(uci.slice(2,4)),promotion:uci[4]});
      assert.ok(move,topic.key+' '+uci);
      context.applySAN(move.san.replace(/[+#!?]/g,''),colour);
      assert.deepEqual(JSON.parse(JSON.stringify(context.board)),pieces(game),topic.key+' '+move.san);
    }
  }
});
