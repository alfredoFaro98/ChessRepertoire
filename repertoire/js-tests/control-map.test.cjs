const test=require('node:test'),assert=require('node:assert/strict');
const {calculate}=require('../static/repertoire/js/control-map.js');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess||mod;
const initial=new Chess().fen();
const sources=(map,square)=>map.cells[square].map(piece=>piece.square).sort();

test('pawns control diagonals, not forward moves; friendly pieces count as defended',()=>{
  const white=calculate(initial,'w'),black=calculate(initial,'b');
  assert.deepEqual(sources(white,'e3'),['d2','f2']);
  assert.deepEqual(sources(black,'e6'),['d7','f7']);
  assert.deepEqual(sources(white,'e2'),['d1','e1','f1','g1']);
  assert.equal(white.cells.e4.length,0);assert.equal(black.cells.e5.length,0);
  assert.equal(Object.keys(white.cells).length,64);
});

test('sliders stop at the first blocker, count the blocked square, and never see through it',()=>{
  const map=calculate({a1:'wK',d4:'wR',d6:'wP',f4:'bP',d8:'bK'},'w');
  assert.ok(sources(map,'d6').includes('d4'));assert.ok(!sources(map,'d7').includes('d4'));
  assert.ok(sources(map,'f4').includes('d4'));assert.ok(!sources(map,'g4').includes('d4'));
  assert.ok(sources(map,'d1').includes('d4'));assert.ok(sources(map,'a4').includes('d4'));
});

test('knights jump over blockers, kings control adjacent squares and attacks do not wrap at the edges',()=>{
  const map=calculate({a1:'wN',a2:'wP',b1:'wR',h1:'wK',h8:'bK'},'w');
  assert.deepEqual(Object.keys(map.cells).filter(sq=>sources(map,sq).includes('a1')).sort(),['b3','c2']);
  assert.ok(sources(map,'g2').includes('h1'));assert.ok(!sources(map,'a2').includes('h1'));
});

test('absolute pins are flagged but still contribute geometric attacks; intervening pieces break the pin',()=>{
  const pinned=calculate({e1:'wK',e2:'wN',e8:'bR',a8:'bK'},'w');
  const source=pinned.cells.f4.find(piece=>piece.square==='e2');assert.equal(source.pinned,true);
  assert.equal(calculate({e1:'wK',e2:'wN',e4:'wP',e8:'bR',a8:'bK'},'w').cells.f4.find(p=>p.square==='e2').pinned,false);
  const diagonal=calculate({a1:'wK',b2:'wB',h8:'bQ',a8:'bK'},'w');
  assert.equal(diagonal.cells.c3.find(piece=>piece.square==='b2').pinned,true);
  const black=calculate({e8:'bK',e7:'bN',e1:'wR',a1:'wK'},'b');
  assert.equal(black.cells.f5.find(piece=>piece.square==='e7').pinned,true);
});

test('castling, en passant, promotion and replay snapshots use their current occupancy without mutating the game',()=>{
  const game=new Chess(),frames=[];
  for(const san of ['e4','a6','e5','d5','exd6','exd6','Nf3','Nf6','Be2','Be7','O-O','O-O']) {
    game.move(san);frames.push(game.fen());
  }
  const live=game.fen(),history=game.history();
  const ep=calculate(frames[4],'w');assert.equal(ep.position.d6,'wP');assert.equal(ep.position.d5,undefined);
  const castle=calculate(live,'w');assert.equal(castle.position.g1,'wK');assert.equal(castle.position.f1,'wR');
  assert.equal(calculate(frames[0],'w').position.e4,'wP');assert.equal(game.fen(),live);assert.deepEqual(game.history(),history);
  const promotion=new Chess('k7/6P1/8/8/8/8/8/7K w - - 0 1');promotion.move('g8=N');
  assert.ok(sources(calculate(promotion.fen(),'w'),'e7').includes('g8'));
});

test('position objects are copied and malformed FEN, coordinates, pieces and colors are rejected',()=>{
  const position={e1:'wK',e2:'wP',e8:'bK'},before=JSON.stringify(position);
  const map=calculate(position,'w');assert.equal(JSON.stringify(position),before);
  map.position.e2='bQ';assert.equal(position.e2,'wP');
  for(const position of ['8/8/8/8/8/8/8/9','8/8/8/8/8/8/8/7X',{z9:'wQ'},{e4:'wX'}])assert.throws(()=>calculate(position,'w'));
  assert.throws(()=>calculate(initial,'x'));
});
