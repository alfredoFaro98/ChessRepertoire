(function () {
  'use strict';
  const data = JSON.parse(document.getElementById('game-data').textContent);
  const urls = JSON.parse(document.getElementById('game-urls').textContent);
  const $ = id => document.getElementById(id);
  const analyses = new Map(data.analyses.map(item => [item.ply, item]));
  const isCurrent = item => !data.engine_name || item.engine===data.engine_name || item.engine==='Posizione conclusa';
  const updatedCount = () => Array.from(analyses.values()).filter(isCurrent).length;
  const outdatedCount = () => analyses.size-updatedCount();
  const csrf = (document.cookie.match(/(?:^|;\s*)csrftoken=([^;]*)/) || [,''])[1];
  let index = 0, analysisError = '';
  async function post(url, payload) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 20000);
    try {
      const response = await fetch(url, { method:'POST', headers:{'Content-Type':'application/json','X-CSRFToken':csrf}, body:JSON.stringify(payload), signal:controller.signal });
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error(result.error || 'Richiesta non riuscita.');
      return result;
    } catch (error) {
      if (error.name === 'AbortError') throw new Error('Il server non ha risposto. Riprova: i risultati già salvati sono conservati.');
      throw error;
    } finally { clearTimeout(timer); }
  }
  const board = Chessboard('reviewBoard', { position:data.frames[0].fen, orientation:data.side === 'b' ? 'black' : 'white', draggable:false, pieceTheme:'/static/vendor/chessboardjs/img/{piece}.svg' });
  const controlMap = new ChessControlMap.Controller({boardElement:$('reviewBoard'),toggle:$('controlMapToggle'),
    inspector:$('controlMapSquare'),sideSelect:$('controlMapSide'),side:data.side==='b'?'b':'w',position:data.frames[0].fen});
  const qualitySymbols = {best:'★',good:'✓',inaccuracy:'?!',mistake:'?',blunder:'??'};
  window.addEventListener('resize', () => { board.resize(); renderBoard(); chart(); });
  function bestMoveContext() {
    const ply=index && !data.is_position ? index-1 : index;
    const analysis=analyses.get(ply), fen=data.frames[ply].fen;
    const uci=analysis && analysis.pv[0];
    if(!uci) return null;
    const chess=new Chess(fen);
    const move=chess.move({from:uci.slice(0,2),to:uci.slice(2,4),promotion:uci.slice(4) || undefined});
    if(!move) return null;
    const parts=fen.split(' ');
    return {fen,uci,label:parts[5]+(parts[1]==='w'?'.':'...')+' '+move.san};
  }
  function renderBoard() {
    if(data.players && !data.is_position) {
      const bottom=board.orientation()==='black'?'b':'w';
      for(const [id,side] of [['reviewPlayerTop',bottom==='w'?'b':'w'],['reviewPlayerBottom',bottom]]) {
        const row=$(id), player=data.players[side];
        row.hidden=false; row.setAttribute('data-turn',String(data.frames[index].fen.split(' ')[1]===side));
        row.replaceChildren();
        const color=document.createElement('img');color.className='player-color';color.src='/static/vendor/chessboardjs/img/'+(side==='w'?'wK':'bK')+'.svg';color.alt=side==='w'?'Bianco':'Nero';color.width=24;color.height=24;color.title='Gioca con il '+color.alt;
        const name=document.createElement('span');name.className='player-name';name.textContent=player.name;
        const rating=document.createElement('span');rating.className='player-rating';rating.textContent=player.rating===null?'':player.rating;
        const accuracy=document.createElement('span');accuracy.className='player-accuracy';
        const moves=data.moves.filter(move=>move.side===side);
        const reviewed=moves.filter(move=>move.category!=='pending' && Number.isFinite(move.loss));
        // Local estimate: average per-move accuracy, with 300 cp as the loss scale.
        // Use the server's comparable, validated move losses, including best moves.
        const value=reviewed.length ? reviewed.reduce((total,move)=>total+100*Math.exp(-Math.max(0,move.loss)/300),0)/reviewed.length : null;
        const label=document.createElement('span');label.textContent='Precisione';
        const result=document.createElement('strong');result.textContent=value===null ? '—/100' : value.toFixed(1).replace('.',',')+'/100';
        const coverage=document.createElement('small');coverage.textContent=reviewed.length+'/'+moves.length+' mosse'+(reviewed.length<moves.length ? ' · parziale' : '');
        accuracy.title='Stima locale basata sulla perdita di valutazione rispetto alle mosse migliori di Stockfish: più le mosse sono precise, più il punteggio si avvicina a 100. '+coverage.textContent+'.';
        accuracy.setAttribute('aria-label','Precisione del '+(side==='w'?'Bianco':'Nero')+': '+(value===null ? 'da calcolare' : result.textContent)+'. '+coverage.textContent);
        accuracy.append(label,result,coverage);
        row.append(color,name,rating,accuracy);
      }
    }
    const move=index ? data.moves[index-1] : null;
    const best=bestMoveContext(), showing=Boolean(best);
    // Navigation always shows the actual position AFTER the selected move.
    // The arrow is a comparison with the engine's suggestion before that move;
    // enabling it must never move pieces back or change the displayed score.
    $('reviewBoard').querySelectorAll('.review-played-square').forEach(square=>{
      square.classList.remove('review-played-square',...Object.keys(qualitySymbols).map(key=>'review-quality-'+key));
      square.removeAttribute('data-review-symbol'); square.removeAttribute('title');
    });
    const fen=data.frames[index].fen;
    board.position(fen,false);
    controlMap.update(fen);
    const analysis=analyses.get(index);
    $('positionScore').textContent=analysis ? ChessEngine.label(analysis) : '—';
    renderEvalBar(analysis);
    // Keep the verdict on the played piece's real destination, independently
    // of the comparison arrow and of board orientation.
    if(move && qualitySymbols[move.category]) {
      const square=$('reviewBoard').querySelector('[data-square="'+move.uci.slice(2,4)+'"]');
      if(square) {
        square.classList.add('review-played-square','review-quality-'+move.category);
        square.setAttribute('data-review-symbol',qualitySymbols[move.category]);
        square.setAttribute('title','Mossa giocata: '+move.label+' · '+move.quality);
      }
    }
    // SVG elements do not reflect the HTMLElement.hidden property.
    if(showing) $('bestMoveArrow').removeAttribute('hidden');
    else $('bestMoveArrow').setAttribute('hidden','');
    if(showing) {
      const black=board.orientation()==='black';
      function point(square) {
        const file=square.charCodeAt(0)-97, rank=Number(square[1])-1;
        return [(black?7-file:file)+.5,(black?rank:7-rank)+.5];
      }
      const from=point(best.uci.slice(0,2)), to=point(best.uci.slice(2,4));
      const arrowPath='M '+from.join(' ')+' L '+to.join(' ');
      $('bestMoveArrowPath').setAttribute('d',arrowPath);
      $('bestMoveArrowOutline').setAttribute('d',arrowPath);
      for(const [id,coordinates] of [['bestMoveArrowOrigin',from],['bestMoveArrowTarget',to]]) {
        $(id).setAttribute('cx',coordinates[0]); $(id).setAttribute('cy',coordinates[1]);
      }
    }
  }
  const moveButtons = data.moves.map((move, i) => {
    const button = document.createElement('button'); button.className='game-move'; button.type='button';
    const san = document.createElement('span'); san.textContent=move.label;
    const quality = document.createElement('span'); quality.className='quality-mark';
    button.append(san,quality); button.addEventListener('click',()=>show(i+1));
    $('gameMoveList').appendChild(button); return button;
  });
  function score(item, ply) {
    if (!item) return null;
    if (item.mate !== null) return item.mate === 0 ? (new Chess(data.frames[ply].fen).turn()==='w' ? -10000 : 10000) : item.mate>0 ? 10000 : -10000;
    return item.cp;
  }
  function renderEvalBar(analysis) {
    const bar=$('reviewEvalBar'), white=$('reviewEvalWhite'), label=$('reviewEvalScore');
    const value=score(analysis,index), available=Number.isFinite(value);
    const black=board.orientation()==='black';
    const whiteShare=!available ? 50 : analysis.mate!==null ? (value>0 ? 100 : 0) : 50+50*Math.tanh(value/400);
    bar.setAttribute('data-orientation',black ? 'black' : 'white');
    bar.setAttribute('data-state',available ? 'ready' : 'pending');
    white.style.height=whiteShare+'%';
    label.textContent=available ? ChessEngine.label(analysis) : '—';
    bar.setAttribute('data-label-side',!available ? 'center' : ((value>=0)!==black ? 'bottom' : 'top'));
    bar.setAttribute('data-advantage',value>=0 ? 'white' : 'black');
    const description=!available ? 'Valutazione non disponibile: posizione da analizzare.' : value===0 ? 'Posizione equilibrata · '+label.textContent : 'Vantaggio del '+(value>0 ? 'Bianco' : 'Nero')+' · '+label.textContent;
    bar.setAttribute('aria-label',description);
    bar.title=description+' Valori positivi a favore del Bianco; negativi a favore del Nero.';
  }
  function chart() {
    const svg = $('evalChart'), ns = 'http://www.w3.org/2000/svg'; svg.replaceChildren();
    const whiteAtTop = board.orientation()==='black';
    $('evalChartContainer').setAttribute('data-orientation',whiteAtTop ? 'black' : 'white');
    svg.setAttribute('aria-label',`Valutazione della partita: sopra lo zero vantaggio del ${whiteAtTop ? 'Bianco' : 'Nero'}, sotto lo zero vantaggio del ${whiteAtTop ? 'Nero' : 'Bianco'}; zero indica equilibrio. Orientamento come la scacchiera.`);
    if (data.is_position || analyses.size === 0) return;
    const span = Math.max(1, data.frames.length-1);
    // Match SVG units to CSS pixels so markers remain round on every screen.
    const width=svg.clientWidth || 600, height=svg.clientHeight || 130;
    const middle=height/2, range=middle-5;
    svg.setAttribute('viewBox',`0 0 ${width} ${height}`);
    function path(d, cls) { const el=document.createElementNS(ns,'path'); el.setAttribute('d',d); el.setAttribute('class',cls); svg.appendChild(el); }
    // Each side's advantage follows its physical side of the board.
    // Stored scores and the numeric score still use White's perspective.
    for(const [y, cls] of [[0,whiteAtTop ? 'chart-white-area' : 'chart-black-area'],[middle,whiteAtTop ? 'chart-black-area' : 'chart-white-area']]) {
      const area=document.createElementNS(ns,'rect');
      area.setAttribute('x','0'); area.setAttribute('y',y);
      area.setAttribute('width',width); area.setAttribute('height',middle);
      area.setAttribute('class',cls); svg.appendChild(area);
    }
    path(`M 0 ${middle} H ${width}`,'chart-zero');
    let d='', connected=false, previousEngine=null;
    const points=[];
    data.frames.forEach((frame, i) => {
      const value=score(analyses.get(i),i);
      if (value===null) { connected=false; return; }
      const engine=analyses.get(i).engine;
      if(previousEngine && engine!==previousEngine && engine!=='Posizione conclusa' && previousEngine!=='Posizione conclusa') connected=false;
      previousEngine=engine;
      const x=i*width/span, y=middle+(whiteAtTop ? -1 : 1)*range*Math.max(-600,Math.min(600,value))/600;
      d+=(connected?' L ':' M ')+x+' '+y; connected=true;
      const move=i ? data.moves[i-1] : null;
      const category=move && qualitySymbols[move.category] ? move.category : 'pending';
      const critical=['inaccuracy','mistake','blunder'].includes(category);
      const dot=document.createElementNS(ns,'circle');
      dot.setAttribute('cx',x); dot.setAttribute('cy',y);
      dot.setAttribute('r',i===index ? '5' : critical ? '4.5' : category==='pending' ? '2.5' : '3.2');
      dot.setAttribute('class','chart-point review-quality-'+category+(i===index ? ' is-current' : ''));
      dot.setAttribute('data-ply',i); dot.setAttribute('data-quality',category);
      const title=document.createElementNS(ns,'title');
      title.textContent=(move ? move.label+' · '+move.quality : 'Posizione iniziale')+' · Valutazione: '+ChessEngine.label(analyses.get(i));
      dot.appendChild(title);
      dot.addEventListener('click',event=>{event.stopPropagation();show(i);});
      points.push(dot);
    });
    path(d,'chart-line'); const x=index*width/span; path(`M ${x} 0 V ${height}`,'chart-current');
    // Keep colored markers above the curve and the position cursor.
    points.forEach(dot=>svg.appendChild(dot));
  }
  function chartStatus() {
    const empty=analyses.size===0, outdated=outdatedCount(), missing=updatedCount()<data.frames.length;
    $('chartEmptyState').hidden=!empty;
    $('evalChart').hidden=data.is_position || empty;
    $('evalChartContainer').hidden=data.is_position || empty;
    $('chartEmptyTitle').textContent=analysisError ? 'Analisi interrotta' : runner.running ? 'Stockfish sta calcolando…' : 'Analisi da calcolare';
    $('chartEmptyMessage').textContent=analysisError || (runner.running ? 'La prima valutazione apparirà fra pochi secondi. Lascia aperta questa pagina.' : data.is_position ? 'Avvia Stockfish per valutare questa posizione.' : 'Servono le valutazioni delle mosse per disegnare l’andamento.');
    $('engineUpgradeNotice').hidden=!outdated;
    $('engineUpgradeNotice').textContent=outdated ? `Stockfish 19 completo è pronto. ${outdated} posizioni hanno ancora valutazioni del motore precedente. Avvia la revisione per aggiornarle; le analisi già salvate restano visibili durante il ricalcolo.` : '';
    const startLabel=outdated ? 'Aggiorna analisi a Stockfish 19' : 'Avvia / riprendi revisione';
    $('startReview').setAttribute('aria-label',startLabel);
    $('startReview').setAttribute('title',startLabel);
    $('startChartReview').hidden=!missing;
    $('startChartReview').disabled=runner.running;
    $('startChartReview').textContent=outdated ? 'Aggiorna con Stockfish 19' : data.is_position ? 'Analizza posizione' : analyses.size ? 'Completa l’andamento' : 'Calcola l’andamento';
  }
  function updateMoves() {
    data.moves.forEach((move,i) => {
      const el=moveButtons[i], mark=el.lastElementChild;
      el.classList.toggle('active',i===index-1);
      el.title=move.quality;
      mark.className='quality-mark quality-'+move.category;
      mark.textContent=qualitySymbols[move.category] || '';
    });
    const myMoves=data.moves.filter(m=>!data.side || m.side===data.side);
    const reviewed=myMoves.filter(m=>m.category!=='pending');
    const counts={blunder:0,mistake:0,inaccuracy:0}; reviewed.forEach(m=>{ if(m.category in counts) counts[m.category]++; });
    $('reviewSummary').textContent=`${reviewed.length}/${myMoves.length} ${data.side ? 'tue mosse' : 'mosse'} valutate · ${counts.blunder} errori gravi · ${counts.mistake} errori · ${counts.inaccuracy} imprecisioni.`;
    if(!reviewed.length) $('reviewSummary').textContent=data.is_position ? 'Valutazione della singola posizione, senza storico delle mosse.' : 'Le mosse sono ancora da valutare; il conteggio degli errori comparirà durante l’analisi.';
    $('criticalMoves').replaceChildren();
    myMoves.filter(m=>m.loss>=100).sort((a,b)=>b.loss-a.loss).slice(0,6).forEach(move=>{
      const button=document.createElement('button'); button.className='games-btn quality-'+move.category; button.type='button';
      button.textContent=move.label+' · '+move.quality; button.addEventListener('click',()=>show(move.ply)); $('criticalMoves').appendChild(button);
    });
  }
  function show(next) {
    index=Math.max(0,Math.min(data.frames.length-1,next));
    renderBoard();
    $('gameFirst').disabled=$('gamePrev').disabled=index===0;
    $('gameLast').disabled=$('gameNext').disabled=index===data.frames.length-1;
    if(data.is_position) {
      const analysis=analyses.get(index);
      const available=analysis && analysis.pv.length>0;
      $('moveVerdict').textContent=analysis ? 'Posizione valutata da Stockfish' : 'Posizione da analizzare';
      $('moveExplanation').textContent=available ? '' : analysis ? 'La posizione è conclusa: non ci sono varianti da mostrare.' : 'Stockfish calcola la valutazione e una variante dalla posizione che hai importato.';
      $('bestLine').textContent=available ? ChessEngine.line(Object.assign({},analysis,{fen:data.frames[0].fen,pv:analysis.pv.join(' ')})) : 'Variante non disponibile.';
      $('analysisDepth').textContent=analysis ? `${analysis.engine} · profondità ${analysis.depth} · budget ${(analysis.movetime/1000).toFixed(1)} s per posizione. Le etichette dipendono dalla qualità dell'analisi.` : '';
      $('bestLineDetails').open=Boolean(available);
    }
    updateMoves(); chartStatus(); chart();
  }
  const runner=new ChessReviewRunner({
    frames:data.frames, analyses,
    engineFactory:options=>new ChessEngine(Object.assign({workerUrl:urls.worker},options)),
    save:payload=>post(urls.analysis,payload),
    onSaved(result) {
      for(const move of result.reviews) data.moves[move.ply-1]=move;
      $('reviewProgress').value=100*updatedCount()/data.frames.length;
      $('reviewStatus').textContent=`${updatedCount()}/${data.frames.length} posizioni aggiornate. Calcolo in corso…`;
      show(index);
    },
  });
  async function run(here) {
    if(runner.running) return;
    const deep=$('reviewMode').value==='deep';
    analysisError='';
    $('startReview').disabled=$('reviewHere').disabled=$('reviewMode').disabled=true; $('pauseReview').disabled=false;
    $('reviewStatus').hidden=false;
    $('reviewStatus').textContent='Avvio di Stockfish…';
    const indices=here ? data.is_position ? [0] : Array.from(new Set([Math.max(0,index-1),Math.min(data.frames.length-1,index===0?1:index)])) : data.frames.map((_,i)=>i);
    try {
      const pending=runner.run({depth:deep?22:14,movetime:deep?5000:500,indices,engineName:data.engine_name});
      chartStatus();
      const result=await pending;
      $('reviewStatus').hidden=!result.paused;
      $('reviewStatus').textContent=result.paused ? `Revisione in pausa · ${updatedCount()}/${data.frames.length} posizioni aggiornate.` : '';
    } catch(error) { analysisError=error.message; $('reviewStatus').textContent='Revisione interrotta: '+error.message; }
    finally { $('startReview').disabled=$('reviewHere').disabled=$('reviewMode').disabled=false; $('pauseReview').disabled=true; chartStatus(); }
  }
  $('startReview').addEventListener('click',()=>run(false)); $('reviewHere').addEventListener('click',()=>run(true));
  $('startChartReview').addEventListener('click',()=>run(false));
  $('pauseReview').addEventListener('click',()=>{runner.pause(); $('reviewStatus').textContent='Pausa richiesta: salvo la posizione corrente…'; $('pauseReview').disabled=true;});
  $('gameFirst').addEventListener('click',()=>show(0)); $('gamePrev').addEventListener('click',()=>show(index-1)); $('gameNext').addEventListener('click',()=>show(index+1)); $('gameLast').addEventListener('click',()=>show(data.frames.length-1)); $('gameFlip').addEventListener('click',()=>{board.flip();renderBoard();chart();});
  $('evalChart').addEventListener('click',event=>{const rect=event.currentTarget.getBoundingClientRect(); show(Math.round((event.clientX-rect.left)/rect.width*(data.frames.length-1)));});
  document.addEventListener('keydown',event=>{if(/INPUT|TEXTAREA|SELECT/.test(event.target.tagName)) return; if(event.key==='ArrowLeft') {event.preventDefault();show(index-1);} if(event.key==='ArrowRight') {event.preventDefault();show(index+1);}});
  $('reviewProgress').value=100*updatedCount()/data.frames.length;
  show(0);
  // Keep the square board and the review panel inside the available viewport.
  if (typeof ResizeObserver !== 'undefined') {
    const workspace=document.querySelector('#gameReview .game-workspace');
    const column=workspace.querySelector('.game-board-column');
    let lastGeometry='';
    function fitWorkspace() {
      const desktop=window.matchMedia('(min-width:1001px) and (min-height:561px)').matches;
      const width=workspace.parentElement.clientWidth;
      const top=workspace.getBoundingClientRect().top+window.scrollY;
      const players=[$('reviewPlayerTop'),$('reviewPlayerBottom')].filter(row=>!row.hidden);
      const chrome=players.reduce((height,row)=>height+row.getBoundingClientRect().height,0)+players.length*8;
      const geometry=[desktop,width,window.innerHeight,top,chrome].join(':');
      if(geometry===lastGeometry) return;
      lastGeometry=geometry;
      if(desktop) {
        const size=Math.floor(Math.max(240,Math.min((width-20)*4/7,window.innerHeight-top-chrome-16)));
        workspace.parentElement.style.setProperty('--review-board-limit',size+'px');
      } else {
        workspace.parentElement.style.removeProperty('--review-board-limit');
        workspace.style.removeProperty('--review-workspace-height');
      }
      board.resize();
      if(desktop) workspace.style.setProperty('--review-workspace-height',column.getBoundingClientRect().height+'px');
      renderBoard(); chart();
    }
    const observer=new ResizeObserver(fitWorkspace);
    observer.observe(workspace.parentElement);
    observer.observe(document.querySelector('#gameReview .games-head'));
    window.addEventListener('resize',fitWorkspace);
    fitWorkspace();
  }
  // Start a first review automatically; a partially completed review stays paused.
  if(analyses.size===0) run(false);
})();
