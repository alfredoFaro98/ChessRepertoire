const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const mod=require('../static/vendor/chessjs/chess.min.js'),Chess=mod.Chess || mod;
const source=fs.readFileSync(path.join(__dirname,'../static/repertoire/js/game-review.js'),'utf8');
const template=fs.readFileSync(path.join(__dirname,'../templates/repertoire/game_detail.html'),'utf8');
function harness(position=false,existing=[],scenario={}) {
  const nodes=new Map(),runs=[],requests=[],controlMaps=[];let runner;
  class Element {
    constructor(){this.textContent='';this.hidden=false;this.disabled=false;this.checked=false;this.children=[];this.listeners={};this.attrs={};this.style={};this.value='quick';this.classes=new Set();this.classList={toggle(){},add:(...keys)=>keys.forEach(key=>this.classes.add(key)),remove:(...keys)=>keys.forEach(key=>this.classes.delete(key))};}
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
  const data={frames,moves,analyses:existing,is_position:position,engine_name:scenario.engineName,side:scenario.side || '',players:scenario.players};
  $('game-data').textContent=JSON.stringify(data);$('game-urls').textContent=JSON.stringify({analysis:'/analysis/',settings:'/settings/'});
  $('evalChart').clientWidth=scenario.chartWidth || 600;
  $('reviewStatus').hidden=/<p\b[^>]*id="reviewStatus"[^>]*\bhidden\b/.test(template);
  class Runner {
    constructor(options){this.options=options;this.running=false;runner=this;}
    run(config){runs.push(config);this.running=true;return new Promise(resolve=>{this.resolve=resolve;});}
    pause(){this.paused=true;}
    finish(ply){const analysis={ply,cp:30,mate:null,depth:14,movetime:500,engine:'Test',pv:[ply?'e7e5':'e2e4']};this.options.analyses.set(ply,analysis);this.options.onSaved({analysis,reviews:[]});this.running=false;this.resolve({paused:false});}
  }
  const boardState={fen:frames[0].fen,orientation:scenario.side==='b'?'black':'white'};
  const context={Chess,ChessReviewRunner:Runner,ChessEngine:{label:item=>String(item.cp),line:()=> 'e4'},
    ChessControlMap:{Controller:class {constructor(options){this.side=options.side;this.frames=[options.position];controlMaps.push(this);}update(fen){this.frames.push(fen);}}},
    document:{cookie:'csrftoken=csrf',getElementById:$,createElement:tag=>Object.assign(new Element(),{tag}),createElementNS:()=>new Element(),createTextNode:text=>text,addEventListener(){}},
    window:{addEventListener(){}},Chessboard:()=>({position(fen){boardState.fen=fen;},orientation(side){if(side)boardState.orientation=side;return boardState.orientation;},flip(){boardState.orientation=boardState.orientation==='white'?'black':'white';}}),AbortController,setTimeout:()=>1,clearTimeout(){},
    fetch:async(url,options)=>{requests.push(JSON.parse(options.body));return {ok:true,json:async()=>({ok:true,created:true,url:'/train/'})};},
  };
  vm.runInNewContext(source,context);
  return {nodes,runs,requests,runner,squares,boardState,frames,controlMaps};
}

test('square control follows the selected actual position and keeps the player color when the board is flipped',()=>{
  const h=harness(false,[{ply:0,cp:20,mate:null,pv:[],depth:14,movetime:500}],{side:'b'});
  const map=h.controlMaps[0];assert.equal(map.side,'b');assert.equal(map.frames.at(-1),h.frames[0].fen);
  h.nodes.get('gameNext').listeners.click();assert.equal(map.frames.at(-1),h.frames[1].fen);
  h.nodes.get('gameFlip').listeners.click();assert.equal(map.side,'b');assert.equal(map.frames.at(-1),h.frames[1].fen);
  h.nodes.get('gameFirst').listeners.click();assert.equal(map.frames.at(-1),h.frames[0].fen);
  const position=harness(true,[{ply:0,cp:20,mate:null,pv:[],depth:14,movetime:500}]);
  assert.equal(position.controlMaps[0].frames.at(-1),position.frames[0].fen);
});
test('an unanalysed game starts automatically and never displays an empty chart as a completed result',async()=>{
  const h=harness();assert.equal(h.runs.length,1);assert.deepEqual(Array.from(h.runs[0].indices),[0,1,2]);
  assert.equal(h.nodes.has('showBestMove'),false);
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
  assert.equal(h.nodes.get('reviewStatus').hidden,true);
});

test('a complete legacy review exposes an engine upgrade instead of claiming it is current',()=>{
  const h=harness(false,[0,1,2].map(ply=>({ply,cp:20,mate:null,pv:[],depth:30,movetime:10000,engine:'Stockfish 2018'})),{engineName:'Stockfish 19 WASM'});
  assert.equal(h.runs.length,0);
  assert.equal(h.nodes.get('engineUpgradeNotice').hidden,false);
  assert.equal(h.nodes.get('startChartReview').hidden,false);
  assert.equal(h.nodes.get('startChartReview').textContent,'Aggiorna con Stockfish 19');
  assert.equal(h.nodes.get('reviewProgress').value,0);
  h.nodes.get('startReview').listeners.click();
  assert.equal(h.runs[0].engineName,'Stockfish 19 WASM');
});
test('a single FEN analyses only position zero and shows its variation without exercise controls',async()=>{
  const h=harness(true);assert.deepEqual(Array.from(h.runs[0].indices),[0]);h.runner.finish(0);await new Promise(setImmediate);
  assert.equal(h.nodes.get('evalChart').hidden,true);assert.equal(h.nodes.get('bestLineDetails').open,true);
  assert.equal(h.nodes.has('savePosition'),false);assert.equal(h.nodes.has('retryPosition'),false);assert.equal(h.nodes.has('exerciseStatus'),false);assert.equal(h.requests.length,0);
});

const analysis=(ply,pv)=>({ply,cp:20,mate:null,pv,depth:14,movetime:500});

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
  assert.equal(h.nodes.get('positionScore').textContent,'42');
  assert.equal(h.boardState.fen,h.frames[3].fen);
  h.nodes.get('gameFlip').listeners.click();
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
    assert.equal(h.nodes.has('showBestMove'),false);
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

test('the best-move arrow stays visible during navigation without changing the played position or verdict',()=>{
  const h=harness(false,[analysis(0,['d2d4'])],{review:{category:'inaccuracy',quality:'Imprecisione'}});
  h.nodes.get('gameNext').listeners.click();
  assert.equal(h.boardState.fen,h.frames[1].fen);
  assert.equal(h.squares.get('e4').attrs['data-review-symbol'],'?!');
  assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,undefined);
  assert.equal(h.nodes.get('bestMoveArrowPath').attrs.d,'M 3.5 6.5 L 3.5 4.5');
  h.nodes.get('gameFirst').listeners.click();
  h.nodes.get('gameNext').listeners.click();
  assert.equal(h.boardState.fen,h.frames[1].fen);
  assert.equal(h.squares.get('e4').attrs['data-review-symbol'],'?!');
  assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,undefined);
});

test('arrow follows board rotation; navigation clears stale badges and unavailable alternatives',()=>{
  const h=harness(false,[analysis(0,['d2d4'])],{review:{category:'blunder',quality:'Errore grave'}});
  h.nodes.get('gameNext').listeners.click();
  h.nodes.get('gameFlip').listeners.click();
  assert.equal(h.nodes.get('bestMoveArrowPath').attrs.d,'M 4.5 1.5 L 4.5 3.5');
  assert.equal(h.nodes.get('bestMoveArrowTarget').attrs.cx,'4.5');
  assert.equal(h.nodes.get('bestMoveArrowTarget').attrs.cy,'3.5');
  assert.equal(h.squares.get('e4').attrs['data-review-symbol'],'??');
  assert.equal(h.squares.get('e4').classes.has('review-quality-blunder'),true);
  h.nodes.get('gameNext').listeners.click();
  assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,'');
  assert.equal(h.boardState.fen,h.frames[2].fen);
  assert.equal(h.squares.get('e4').attrs['data-review-symbol'],undefined);
  assert.equal(h.squares.get('e5').attrs['data-review-symbol'],'??');
});

test('FEN suggestions work without a previous move for promotions',()=>{
  const h=harness(true,[analysis(0,['a7a8n'])],{fen:'8/P6k/8/8/8/8/8/7K w - - 0 32'});

  assert.equal(h.boardState.fen,h.frames[0].fen);
  assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,undefined);
  assert.equal(h.nodes.get('bestMoveArrowPath').attrs.d,'M 0.5 1.5 L 0.5 0.5');
});

test('captures remain on the captured square while castling suggestions use the original king squares',()=>{
  const h=harness(false,[analysis(0,['e1g1'])],{
    fen:'4k3/8/8/8/8/8/1n6/1R2K2R w K - 0 1',sans:['Rxb2'],review:{category:'good',quality:'Buona'},
  });

  h.nodes.get('gameNext').listeners.click();
  assert.equal(new Chess(h.boardState.fen).get('b2').color,'w');
  assert.equal(new Chess(h.boardState.fen).get('b2').type,'r');
  assert.equal(h.squares.get('b2').attrs['data-review-symbol'],'✓');
  assert.equal(h.nodes.get('bestMoveArrowPath').attrs.d,'M 4.5 7.5 L 6.5 7.5');
});

test('the arrow appears automatically when analysis arrives',()=>{
  const h=harness(false,[analysis(0,['e2e4'])],{review:{category:'best',quality:'Migliore'}});
  h.nodes.get('gameNext').listeners.click();
  h.nodes.get('gameNext').listeners.click();
  assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,'');
  h.runner.options.analyses.set(1,analysis(1,['e7e5']));
  h.runner.options.onSaved({reviews:[]});
  assert.equal(h.nodes.get('bestMoveArrow').attrs.hidden,undefined);
  assert.equal(h.boardState.fen,h.frames[2].fen);
});


test('player names and optional ratings follow board orientation without profile links',()=>{
  const h=harness(false,[],{players:{w:{name:'Alice <test>',rating:1200},b:{name:'Bob',rating:null}}});
  const top=h.nodes.get('reviewPlayerTop'),bottom=h.nodes.get('reviewPlayerBottom');
  assert.equal(top.children[1].tag,'span');assert.equal(bottom.children[1].tag,'span');
  assert.equal(top.children[1].href,undefined);assert.equal(bottom.children[1].href,undefined);
  assert.equal(top.children[1].textContent,'Bob');assert.equal(top.children[2].textContent,'');
  assert.equal(bottom.children[1].textContent,'Alice <test>');assert.equal(bottom.children[2].textContent,1200);
  assert.equal(top.children[0].src,'/static/vendor/chessboardjs/img/bK.svg');assert.equal(top.children[0].alt,'Nero');
  assert.equal(bottom.children[0].src,'/static/vendor/chessboardjs/img/wK.svg');assert.equal(bottom.children[0].alt,'Bianco');
  h.nodes.get('gameFlip').listeners.click();
  assert.equal(top.children[1].textContent,'Alice <test>');assert.equal(bottom.children[1].textContent,'Bob');
  assert.equal(top.children[0].src,'/static/vendor/chessboardjs/img/wK.svg');assert.equal(top.children[0].alt,'Bianco');
  assert.equal(bottom.children[0].src,'/static/vendor/chessboardjs/img/bK.svg');assert.equal(bottom.children[0].alt,'Nero');
  assert.equal(top.attrs['data-turn'],'true');
});

const chartAnalyses=[200,0,-200].map((cp,ply)=>({ply,cp,mate:null,depth:16,engine:'Test',pv:[]}));
const chartDots=h=>h.nodes.get('evalChart').children.filter(node=>'cy' in node.attrs).map(node=>[Number(node.attrs.cx),Number(node.attrs.cy)]);
const chartAreas=h=>h.nodes.get('evalChart').children.filter(node=>'height' in node.attrs).map(node=>[node.attrs.class,Number(node.attrs.y)]);

test('with White at the bottom, White advantages are below zero and Black advantages above it',()=>{
  const h=harness(false,chartAnalyses);
  assert.deepEqual(chartDots(h),[[0,85],[300,65],[600,45]]);
  assert.deepEqual(chartAreas(h),[['chart-black-area',0],['chart-white-area',65]]);
  assert.equal(h.nodes.get('evalChartContainer').attrs['data-orientation'],'white');
  assert.match(h.nodes.get('evalChart').attrs['aria-label'],/sopra lo zero vantaggio del Nero, sotto lo zero vantaggio del Bianco/);
  assert.equal(h.nodes.get('positionScore').textContent,'200');
});

test('saved Black orientation and repeated board flips mirror the chart without changing scores or time order',()=>{
  const h=harness(false,chartAnalyses,{side:'b'});
  assert.deepEqual(chartDots(h),[[0,45],[300,65],[600,85]]);
  assert.deepEqual(chartAreas(h),[['chart-white-area',0],['chart-black-area',65]]);
  assert.equal(h.nodes.get('evalChartContainer').attrs['data-orientation'],'black');
  h.nodes.get('gameFlip').listeners.click();
  assert.deepEqual(chartDots(h),[[0,85],[300,65],[600,45]]);
  assert.equal(h.nodes.get('evalChartContainer').attrs['data-orientation'],'white');
  assert.equal(h.nodes.get('positionScore').textContent,'200');
  assert.equal(h.requests.length,0);
  h.nodes.get('gameFlip').listeners.click();
  assert.deepEqual(chartDots(h),[[0,45],[300,65],[600,85]]);
  assert.match(h.nodes.get('evalChart').attrs['aria-label'],/sopra lo zero vantaggio del Bianco, sotto lo zero vantaggio del Nero/);
});

test('chart coordinates match the available width so colored markers are not stretched',()=>{
  const h=harness(false,chartAnalyses,{chartWidth:420});
  assert.equal(h.nodes.get('evalChart').attrs.viewBox,'0 0 420 130');
  assert.deepEqual(chartDots(h),[[0,85],[210,65],[420,45]]);
  h.nodes.get('evalChart').clientWidth=900;
  h.nodes.get('evalChart').clientHeight=88;
  h.nodes.get('gameFlip').listeners.click();
  assert.equal(h.nodes.get('evalChart').attrs.viewBox,'0 0 900 88');
  assert.deepEqual(chartDots(h),[[0,31],[450,44],[900,57]]);
});

test('mate advantages and final checkmate follow the matching board side too',()=>{
  const analyses=[{...chartAnalyses[0],mate:3,cp:null},{...chartAnalyses[1],mate:-2,cp:null}];
  const h=harness(false,analyses);
  assert.deepEqual(chartDots(h),[[0,125],[300,5]]);
  h.nodes.get('gameFlip').listeners.click();
  assert.deepEqual(chartDots(h),[[0,5],[300,125]]);
  const terminal=harness(false,[{...chartAnalyses[0],ply:4,mate:0,cp:null}],{sans:['f3','e5','g4','Qh4#']});
  assert.deepEqual(chartDots(terminal),[[600,5]]);
});

const qualityPoints=h=>h.nodes.get('evalChart').children.filter(node=>'data-quality' in node.attrs);

test('markers use the quality of the move reaching each position, including both players',()=>{
  const categories=['best','good','inaccuracy','mistake','blunder'];
  const existing=Array.from({length:6},(_,ply)=>({...chartAnalyses[0],ply}));
  const h=harness(false,existing,{sans:['e4','e5','Nf3','Nc6','Bb5']});
  h.runner.options.onSaved({reviews:categories.map((category,i)=>({ply:i+1,label:(i+1)+'. test',side:i%2?'b':'w',category,quality:category,loss:category==='blunder'?450:0}))});
  const points=qualityPoints(h);
  assert.deepEqual(points.map(point=>point.attrs['data-quality']),['pending',...categories]);
  assert.deepEqual(points.map(point=>point.attrs['data-ply']),['0','1','2','3','4','5']);
  assert.match(points[4].children[0].textContent,/4\. test · mistake · Valutazione: 200/);
  assert.ok(Number(points[5].attrs.r)>Number(points[2].attrs.r));
  assert.match(points[0].children[0].textContent,/Posizione iniziale/);
});

test('clicking a colored marker selects its exact position and updates the cursor without saving anything',()=>{
  const h=harness(false,chartAnalyses);
  let stopped=false;
  qualityPoints(h)[2].listeners.click({stopPropagation(){stopped=true;}});
  assert.equal(stopped,true);
  assert.equal(h.boardState.fen,h.frames[2].fen);
  assert.equal(h.nodes.get('positionScore').textContent,'-200');
  assert.match(qualityPoints(h)[2].attrs.class,/is-current/);
  assert.doesNotMatch(qualityPoints(h)[0].attrs.class,/is-current/);
  assert.equal(h.requests.length,0);
});

test('markers retain their move quality after board flips and are absent from missing evaluations',()=>{
  const h=harness(false,[chartAnalyses[0],chartAnalyses[2]],{review:{category:'mistake',quality:'Errore',loss:220}});
  const before=qualityPoints(h).map(point=>({ply:point.attrs['data-ply'],quality:point.attrs['data-quality'],y:Number(point.attrs.cy)}));
  assert.deepEqual(before.map(point=>point.ply),['0','2']);
  h.nodes.get('gameFlip').listeners.click();
  const after=qualityPoints(h);
  after.forEach((point,i)=>{
    assert.equal(point.attrs['data-ply'],before[i].ply);
    assert.equal(point.attrs['data-quality'],before[i].quality);
    assert.equal(Number(point.attrs.cy)+before[i].y,130);
  });
});

test('the evaluation bar follows the selected position, orientation and missing scores',()=>{
  const h=harness(false,chartAnalyses.slice(0,2));
  const bar=h.nodes.get('reviewEvalBar'),white=h.nodes.get('reviewEvalWhite'),label=h.nodes.get('reviewEvalScore');
  assert.ok(parseFloat(white.style.height)>50);
  assert.equal(bar.attrs['data-label-side'],'bottom');
  assert.match(bar.attrs['aria-label'],/Vantaggio del Bianco/);
  h.nodes.get('gameFlip').listeners.click();
  assert.equal(bar.attrs['data-orientation'],'black');
  assert.equal(bar.attrs['data-label-side'],'top');
  assert.equal(label.textContent,'200');
  h.nodes.get('gameNext').listeners.click();
  assert.equal(white.style.height,'50%');
  assert.match(bar.attrs['aria-label'],/equilibrata/);
  h.nodes.get('gameNext').listeners.click();
  assert.equal(bar.attrs['data-state'],'pending');
  assert.equal(label.textContent,'—');
  assert.match(bar.attrs['aria-label'],/non disponibile/);
  h.runner.options.analyses.set(2,chartAnalyses[2]);
  h.runner.options.onSaved({reviews:[]});
  assert.equal(bar.attrs['data-state'],'ready');
  assert.equal(bar.attrs['data-label-side'],'bottom');
  assert.ok(parseFloat(white.style.height)<50);
  assert.match(bar.attrs['aria-label'],/Vantaggio del Nero/);
});

test('the bar handles forced mates and terminal mate zero for either winner',()=>{
  for(const [mate,share] of [[3,'100%'],[-2,'0%']]) {
    const h=harness(true,[{...chartAnalyses[0],mate,cp:null}]);
    assert.equal(h.nodes.get('reviewEvalWhite').style.height,share);
  }
  for(const [sans,share] of [[['f3','e5','g4','Qh4#'],'0%'],[['e4','f6','d4','g5','Qh5#'],'100%']]) {
    const h=harness(false,[{...chartAnalyses[0],ply:sans.length,mate:0,cp:null}],{sans});
    h.nodes.get('gameLast').listeners.click();
    assert.equal(h.nodes.get('reviewEvalWhite').style.height,share);
  }
});

test('accuracy averages only evaluated moves per player and updates after saving and flipping',()=>{
  const players={w:{name:'Alice',rating:1200},b:{name:'Bob',rating:1300}};
  const h=harness(false,chartAnalyses,{players,sans:['e4','e5','Nf3']});
  const row=side=>h.nodes.get(side==='w'?'reviewPlayerBottom':'reviewPlayerTop').children[3];
  assert.equal(row('w').children[1].textContent,'—/100');
  assert.equal(row('b').children[1].textContent,'—/100');
  const reviews=[{ply:1,side:'w',category:'best',loss:0},{ply:2,side:'b',category:'blunder',loss:600}];
  h.runner.options.onSaved({reviews});
  assert.equal(row('w').children[1].textContent,'100,0/100');
  assert.equal(row('w').children[2].textContent,'1/2 mosse · parziale');
  assert.equal(row('b').children[1].textContent,'13,5/100');
  assert.equal(row('b').children[2].textContent,'1/1 mosse');
  // An incomparable engine pair remains pending and must not inflate accuracy.
  h.runner.options.onSaved({reviews:[{ply:3,side:'w',category:'pending',loss:null}]});
  assert.equal(row('w').children[1].textContent,'100,0/100');
  h.runner.options.onSaved({reviews:[{ply:3,side:'w',category:'mistake',loss:300}]});
  assert.equal(row('w').children[1].textContent,'68,4/100');
  assert.equal(row('w').children[2].textContent,'2/2 mosse');
  h.nodes.get('gameFlip').listeners.click();
  const top=h.nodes.get('reviewPlayerTop').children[3];
  assert.equal(top.children[1].textContent,'68,4/100');
  assert.match(top.attrs['aria-label'],/Bianco/);
  const fen=harness(true,chartAnalyses,{players});
  assert.equal(fen.nodes.has('reviewPlayerTop'),false);
});
