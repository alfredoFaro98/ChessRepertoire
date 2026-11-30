const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess || mod;
const source=fs.readFileSync(path.join(__dirname,'../static/repertoire/js/game-review.js'),'utf8');
const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/game_detail.html'),'utf8');
function harness(position=false,existing=[],scenario={}) {
  const nodes=new Map(),runs=[],requests=[];let runner;
  class Element {
    constructor(){this.textContent='';this.hidden=false;this.disabled=false;this.checked=false;this.children=[];this.listeners={};this.attrs={};this.value='quick';this.classes=new Set();this.classList={toggle(){},add:(...keys)=>keys.forEach(key=>this.classes.add(key)),remove:(...keys)=>keys.forEach(key=>this.classes.delete(key))};}
    append(...items){this.children.push(...items);this.lastElementChild=this.children.at(-1);}
    appendChild(item){this.append(item);}
    replaceChildren(...items){this.children=[];this.append(...items);}
    addEventListener(name,fn){this.listeners[name]=fn;}
    setAttribute(key,value){this.attrs[key]=String(value);}
    removeAttribute(key){delete this.attrs[key];}
    querySelector(selector){return squares.get((selector.match(/data-square="([a-h][1-8])"/) || [])[1]) || null;}
    querySelectorAll(){return Array.from(squares.values()).filter(square=>square.classes.has('review-played-square'));}
  }
  const squares=new Map(); for(const file of 'abcdefgh') for(const rank of '12345678') squares.set(file+rank,new Element());
  const $=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
  const board=new Chess(scenario.fen),frames=[{fen:board.fen()}],moves=[];
  if(!position) for(const san of scenario.sans || ['e4','e5']) {const m=board.move(san);moves.push(Object.assign({ply:moves.length+1,label:san,side:m.color,uci:m.from+m.to+(m.promotion || ''),category:'pending',quality:'Da analizzare',loss:null,best:'',pv:[]},scenario.review));frames.push({fen:board.fen()});}
  const data={frames,moves,analyses:existing,is_position:position,engine_name:scenario.engineName,exercises:[],side:'',repertoire:{matched:false,message:'Confronto'}};
  $('game-data').textContent=JSON.stringify(data);$('game-urls').textContent=JSON.stringify({analysis:'/analysis/',exercise:'/exercise/',settings:'/settings/'});
  $('showBestMove').checked=/<input\b[^>]*id="showBestMove"[^>]*\bchecked\b/.test(template);
  class Runner {
    constructor(options){this.options=options;this.running=false;runner=this;}
    run(config){runs.push(config);this.running=true;return new Promise(resolve=>{this.resolve=resolve;});}
    pause(){this.paused=true;}
    finish(ply){const analysis={ply,cp:30,mate:null,depth:14,movetime:500,engine:'Test',pv:[ply?'e7e5':'e2e4']};this.options.analyses.set(ply,analysis);this.options.onSaved({analysis,reviews:[]});this.running=false;this.resolve({paused:false});}
  }
  const boardState={fen:frames[0].fen,orientation:'white'};
  const context={Chess,ChessReviewRunner:Runner,ChessEngine:{label:item=>String(item.cp),line:()=> 'e4'},
    document:{cookie:'csrftoken=csrf',getElementById:$,createElement:()=>new Element(),createElementNS:()=>new Element(),createTextNode:text=>text,addEventListener(){}},
    window:{addEventListener(){}},Chessboard:()=>({position(fen){boardState.fen=fen;},orientation(side){if(side)boardState.orientation=side;return boardState.orientation;},flip(){boardState.orientation=boardState.orientation==='white'?'black':'white';}}),AbortController,setTimeout:()=>1,clearTimeout(){},
    fetch:async(url,options)=>{requests.push(JSON.parse(options.body));return {ok:true,json:async()=>({ok:true,created:true,url:'/train/'})};},
  };
  vm.runInNewContext(source,context);
  return {nodes,runs,requests,runner,squares,boardState,frames};
}
test('an unanalysed game starts automatically and never displays an empty chart as a completed result',async()=>{
  const h=harness();assert.equal(h.runs.length,1);assert.deepEqual(Array.from(h.runs[0].indices),[0,1,2]);
  assert.equal(h.nodes.get('showBestMove').checked,true);
  assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,'');
  assert.equal(h.nodes.get('evalChart').hidden,true);assert.match(h.nodes.get('chartEmptyTitle').textContent,/calcolando/);
  h.runner.finish(0);await new Promise(setImmediate);
  assert.equal(h.nodes.get('evalChart').hidden,false);assert.equal(h.nodes.get('chartEmptyState').hidden,true);
  assert.equal(h.nodes.get('startChartReview').textContent,'Completa l’andamento');
  assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,undefined);
});
test('a partial review remains paused on reopening and exposes a resume button next to the chart',()=>{
  const h=harness(false,[{ply:0,cp:20,mate:null,pv:['e2e4'],depth:14,movetime:500}]);
  assert.equal(h.runs.length,0);assert.equal(h.nodes.get('startChartReview').hidden,false);
  assert.equal(h.nodes.get('chartAnalysisStatus').textContent,'1/3 posizioni analizzate');
});

test('a complete legacy review exposes an engine upgrade instead of claiming it is current',()=>{
  const h=harness(false,[0,1,2].map(ply=>({ply,cp:20,mate:null,pv:[],depth:30,movetime:10000,engine:'Stockfish 2018'})),{engineName:'Stockfish 19 WASM'});
  assert.equal(h.runs.length,0);
  assert.equal(h.nodes.get('engineUpgradeNotice').hidden,false);
  assert.equal(h.nodes.get('startChartReview').hidden,false);
  assert.match(h.nodes.get('chartAnalysisStatus').textContent,/0\/3 aggiornate a Stockfish 19/);
  assert.equal(h.nodes.get('reviewProgress').value,0);
  h.nodes.get('startReview').listeners.click();
  assert.equal(h.runs[0].engineName,'Stockfish 19 WASM');
});
test('a single FEN analyses only position zero and can save that position as an exercise',async()=>{
  const h=harness(true);assert.deepEqual(Array.from(h.runs[0].indices),[0]);h.runner.finish(0);await new Promise(setImmediate);
  assert.equal(h.nodes.get('evalChart').hidden,true);assert.equal(h.nodes.get('savePosition').disabled,false);
  await h.nodes.get('savePosition').listeners.click();assert.equal(h.requests[0].ply,0);
});

const analysis=(ply,pv)=>({ply,cp:20,mate:null,pv,depth:14,movetime:500});
function toggleBest(h,checked){h.nodes.get('showBestMove').checked=checked;h.nodes.get('showBestMove').listeners.change();}

test('Nf3 displays the knight on f3, Black to move and the score after Nf3 with comparison enabled',()=>{
  const h=harness(false,[analysis(2,['g1f3']),{...analysis(3,['b8c6']),cp:42}],{
    sans:['e4','e5','Nf3'],review:{category:'best',quality:'Migliore'},
  });
  for(let i=0;i<3;i++) h.nodes.get('gameNext').listeners.click();
  const board=new Chess(h.boardState.fen);
  assert.equal(board.get('g1'),null);
  assert.equal(board.get('f3').type,'n');
  assert.equal(board.get('f3').color,'w');
  assert.equal(board.turn(),'b');
  assert.equal(h.squares.get('f3').attrs['data-review-symbol'],'★');
  assert.equal(h.nodes.get('positionLabel').textContent,'Dopo Nf3 · muove il Nero');
  assert.equal(h.nodes.get('positionScore').textContent,'42');
  toggleBest(h,false);
  assert.equal(h.boardState.fen,h.frames[3].fen);
  assert.equal(h.nodes.get('positionScore').textContent,'42');
  h.nodes.get('gameFlip').listeners.click();toggleBest(h,true);
  assert.equal(h.boardState.fen,h.frames[3].fen);
  assert.equal(h.squares.get('f3').attrs['data-review-symbol'],'★');
});

test('castling, en passant and promotion display their complete result with comparison enabled',()=>{
  for(const scenario of [
    {fen:'4k3/8/8/8/8/8/8/4K2R w K - 0 1',sans:['O-O'],uci:'e1g1',square:'g1',piece:'k',empty:'e1',extra:['f1','r']},
    {fen:'7k/8/8/3pP3/8/8/8/K7 w - d6 0 1',sans:['exd6'],uci:'e5d6',square:'d6',piece:'p',empty:'d5'},
    {fen:'8/P6k/8/8/8/8/8/7K w - - 0 1',sans:['a8=Q'],uci:'a7a8q',square:'a8',piece:'q',empty:'a7'},
  ]) {
    const h=harness(false,[analysis(0,[scenario.uci])],{...scenario,review:{category:'best',quality:'Migliore'}});
    h.nodes.get('gameNext').listeners.click();
    const board=new Chess(h.boardState.fen);
    assert.equal(board.get(scenario.square).type,scenario.piece,scenario.sans[0]);
    assert.equal(board.get(scenario.empty),null,scenario.sans[0]);
    if(scenario.extra) assert.equal(board.get(scenario.extra[0]).type,scenario.extra[1]);
    assert.equal(h.squares.get(scenario.square).attrs['data-review-symbol'],'★');
    assert.equal(h.boardState.fen,h.frames[1].fen);
  }
});

test('default comparison keeps the played piece and every verdict on its destination',()=>{
  for(const [category,symbol] of Object.entries({best:'★',good:'✓',inaccuracy:'?!',mistake:'?',blunder:'??'})) {
    const h=harness(false,[analysis(0,['d2d4'])],{review:{category,quality:category}});
    h.nodes.get('gameNext').listeners.click();
    assert.equal(h.nodes.get('showBestMove').checked,true);
    assert.equal(h.boardState.fen,h.frames[1].fen);
    assert.equal(new Chess(h.boardState.fen).get('e4').type,'p');
    assert.equal(new Chess(h.boardState.fen).get('e2'),null);
    assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,undefined);
    assert.equal(h.squares.get('e4').attrs['data-review-symbol'],symbol);
    assert.equal(h.squares.get('e4').classes.has('review-quality-'+category),true);
    assert.match(h.squares.get('e4').attrs.title,/Mossa giocata/);
    h.nodes.get('gameFirst').listeners.click();
    assert.equal(h.squares.get('e4').attrs['data-review-symbol'],undefined);
  }
});

test('toggling the best-move comparison never changes the played position or its verdict',()=>{
  const h=harness(false,[analysis(0,['d2d4'])],{review:{category:'inaccuracy',quality:'Imprecisione'}});
  toggleBest(h,false);
  h.nodes.get('gameNext').listeners.click();
  assert.equal(h.boardState.fen,h.frames[1].fen);
  assert.equal(h.squares.get('e4').attrs['data-review-symbol'],'?!');
  toggleBest(h,true);
  assert.equal(h.boardState.fen,h.frames[1].fen);
  assert.match(h.nodes.get('positionLabel').textContent,/Dopo e4 · muove il Nero/);
  assert.match(h.nodes.get('bestMoveStatus').textContent,/Era meglio: 1\. d4/);
  assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,undefined);
  assert.equal(h.nodes.get('bestMoveArrowPath').attrs.d,'M 3.5 6.5 L 3.5 4.5');
  assert.equal(h.squares.get('e4').classes.has('review-played-square'),true);
  assert.equal(h.squares.get('e4').attrs['data-review-symbol'],'?!');
  toggleBest(h,false);
  assert.equal(h.boardState.fen,h.frames[1].fen);
  assert.equal(h.squares.get('e4').attrs['data-review-symbol'],'?!');
  assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,'');
});

test('arrow follows board rotation; navigation clears stale badges and unavailable alternatives',()=>{
  const h=harness(false,[analysis(0,['d2d4'])],{review:{category:'blunder',quality:'Errore grave'}});
  h.nodes.get('gameNext').listeners.click();toggleBest(h,true);
  h.nodes.get('gameFlip').listeners.click();
  assert.equal(h.nodes.get('bestMoveArrowPath').attrs.d,'M 4.5 1.5 L 4.5 3.5');
  assert.equal(h.nodes.get('bestMoveArrowTarget').attrs.cx,'4.5');
  assert.equal(h.nodes.get('bestMoveArrowTarget').attrs.cy,'3.5');
  assert.equal(h.squares.get('e4').attrs['data-review-symbol'],'??');
  assert.equal(h.squares.get('e4').classes.has('review-quality-blunder'),true);
  h.nodes.get('gameNext').listeners.click();
  assert.equal(h.nodes.get('showBestMove').disabled,true);
  assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,'');
  assert.equal(h.boardState.fen,h.frames[2].fen);
  assert.equal(h.squares.get('e4').attrs['data-review-symbol'],undefined);
  assert.equal(h.squares.get('e5').attrs['data-review-symbol'],'??');
});

test('FEN suggestions work without a previous move and display promotion notation',()=>{
  const h=harness(true,[analysis(0,['a7a8n'])],{fen:'8/P6k/8/8/8/8/8/7K w - - 0 32'});
  toggleBest(h,true);
  assert.match(h.nodes.get('bestMoveStatus').textContent,/Mossa migliore: 32\. a8=N/);
  assert.equal(h.boardState.fen,h.frames[0].fen);
  assert.equal(h.nodes.get('boardMoveQuality').textContent,'');
});

test('captures remain on the captured square while castling suggestions use the original king squares',()=>{
  const h=harness(false,[analysis(0,['e1g1'])],{
    fen:'4k3/8/8/8/8/8/1n6/1R2K2R w K - 0 1',sans:['Rxb2'],review:{category:'good',quality:'Buona'},
  });
  toggleBest(h,false);
  h.nodes.get('gameNext').listeners.click();
  assert.equal(new Chess(h.boardState.fen).get('b2').color,'w');
  assert.equal(h.squares.get('b2').attrs['data-review-symbol'],'✓');
  toggleBest(h,true);
  assert.equal(new Chess(h.boardState.fen).get('b2').color,'w');
  assert.equal(new Chess(h.boardState.fen).get('b2').type,'r');
  assert.equal(h.squares.get('b2').attrs['data-review-symbol'],'✓');
  assert.match(h.nodes.get('bestMoveStatus').textContent,/1\. O-O/);
  assert.equal(h.nodes.get('bestMoveArrowPath').attrs.d,'M 4.5 7.5 L 6.5 7.5');
});

test('a checked toggle updates when analysis arrives and recognizes a played best move',()=>{
  const h=harness(false,[analysis(0,['e2e4'])],{review:{category:'best',quality:'Migliore'}});
  h.nodes.get('gameNext').listeners.click();toggleBest(h,true);
  assert.match(h.nodes.get('bestMoveStatus').textContent,/Hai giocato la migliore: 1\. e4/);
  h.nodes.get('gameNext').listeners.click();
  assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,'');
  h.runner.options.analyses.set(1,analysis(1,['e7e5']));
  h.runner.options.onSaved({reviews:[]});
  assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,undefined);
  assert.equal(h.boardState.fen,h.frames[2].fen);
  assert.match(h.nodes.get('bestMoveStatus').textContent,/Hai giocato la migliore: 1\.\.\. e5/);
});
