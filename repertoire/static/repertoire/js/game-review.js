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
  const exercisePly = () => data.is_position ? 0 : index ? index-1 : null;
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
  const qualitySymbols = {best:'★',good:'✓',inaccuracy:'?!',mistake:'?',blunder:'??'};
  window.addEventListener('resize', () => { board.resize(); renderBoard(); });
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
    const move=index ? data.moves[index-1] : null;
    const best=bestMoveContext(), showing=$('showBestMove').checked && best;
    // Navigation always shows the actual position AFTER the selected move.
    // The arrow is a comparison with the engine's suggestion before that move;
    // enabling it must never move pieces back or change the displayed score.
    $('reviewBoard').querySelectorAll('.review-played-square').forEach(square=>{
      square.classList.remove('review-played-square',...Object.keys(qualitySymbols).map(key=>'review-quality-'+key));
      square.removeAttribute('data-review-symbol'); square.removeAttribute('title');
    });
    const fen=data.frames[index].fen;
    board.position(fen,false);
    const analysis=analyses.get(index);
    $('positionScore').textContent=analysis ? ChessEngine.label(analysis) : '—';
    const turn=new Chess(fen).turn()==='w'?'Bianco':'Nero';
    $('positionLabel').textContent=(index ? 'Dopo '+move.label : data.is_position ? 'Posizione FEN · mossa '+fen.split(' ')[5] : 'Posizione iniziale')+' · muove il '+turn;
    $('showBestMove').disabled=!best;
    $('bestMoveStatus').textContent=!best ? 'Mossa migliore non disponibile: analizza questo momento.' : !showing ? 'Attiva per vedere la proposta del motore.' : move ? (move.uci===best.uci ? 'Hai giocato la migliore: '+best.label : 'Era meglio: '+best.label+' · la freccia confronta la proposta con la mossa giocata.') : 'Mossa migliore: '+best.label;
    $('boardMoveQuality').textContent=move ? (qualitySymbols[move.category] || '…')+' '+move.label+' · '+move.quality : '';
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
  function chart() {
    const svg = $('evalChart'), ns = 'http://www.w3.org/2000/svg'; svg.replaceChildren();
    if (data.is_position || analyses.size === 0) return;
    const span = Math.max(1, data.frames.length-1);
    function path(d, cls) { const el=document.createElementNS(ns,'path'); el.setAttribute('d',d); el.setAttribute('class',cls); svg.appendChild(el); }
    // Both halves use the same fixed perspective, regardless of board orientation.
    for(const [y, cls] of [[0,'chart-white-area'],[65,'chart-black-area']]) {
      const area=document.createElementNS(ns,'rect');
      area.setAttribute('x','0'); area.setAttribute('y',y);
      area.setAttribute('width','600'); area.setAttribute('height','65');
      area.setAttribute('class',cls); svg.appendChild(area);
    }
    path('M 0 65 H 600','chart-zero');
    let d='', connected=false, previousEngine=null;
    data.frames.forEach((frame, i) => {
      const value=score(analyses.get(i),i);
      if (value===null) { connected=false; return; }
      const engine=analyses.get(i).engine;
      if(previousEngine && engine!==previousEngine && engine!=='Posizione conclusa' && previousEngine!=='Posizione conclusa') connected=false;
      previousEngine=engine;
      const x=i*600/span, y=65-60*Math.max(-600,Math.min(600,value))/600;
      d+=(connected?' L ':' M ')+x+' '+y; connected=true;
      const dot=document.createElementNS(ns,'circle'); dot.setAttribute('cx',x); dot.setAttribute('cy',y); dot.setAttribute('r','2'); dot.setAttribute('fill','var(--accent)'); svg.appendChild(dot);
    });
    path(d,'chart-line'); const x=index*600/span; path(`M ${x} 0 V 130`,'chart-current');
  }
  function chartStatus() {
    const empty=analyses.size===0, outdated=outdatedCount(), missing=updatedCount()<data.frames.length;
    $('chartEmptyState').hidden=!empty;
    $('evalChart').hidden=data.is_position || empty;
    $('evalChartContainer').hidden=data.is_position || empty;
    $('chartEmptyTitle').textContent=analysisError ? 'Analisi interrotta' : runner.running ? 'Stockfish sta calcolando…' : 'Analisi da calcolare';
    $('chartEmptyMessage').textContent=analysisError || (runner.running ? 'La prima valutazione apparirà fra pochi secondi. Lascia aperta questa pagina.' : data.is_position ? 'Avvia Stockfish per valutare questa posizione.' : 'Servono le valutazioni delle mosse per disegnare l’andamento.');
    $('chartAnalysisStatus').textContent=`${analyses.size}/${data.frames.length} posizioni analizzate${outdated ? ' · '+updatedCount()+'/'+data.frames.length+' aggiornate a Stockfish 19' : ''}${runner.running ? ' · calcolo in corso' : ''}`;
    $('engineUpgradeNotice').hidden=!outdated;
    $('engineUpgradeNotice').textContent=outdated ? `Stockfish 19 completo è pronto. ${outdated} posizioni hanno ancora valutazioni del motore precedente. Avvia la revisione per aggiornarle; le analisi già salvate restano visibili durante il ricalcolo.` : '';
    $('startReview').textContent=outdated ? 'Aggiorna analisi a Stockfish 19' : 'Avvia / riprendi revisione';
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
    const analysis=analyses.get(index);
    $('exerciseStatus').textContent=''; $('bestLineDetails').open=false;
    const move=index ? data.moves[index-1] : null;
    $('moveVerdict').textContent=move ? move.label+' · '+move.quality : 'Osserva le mosse della partita';
    $('moveExplanation').textContent=!move ? 'Avvia la revisione per individuare i momenti da approfondire.' : move.loss===null ? 'Servono le valutazioni prima e dopo la mossa. Avvia la revisione oppure analizza questo momento.' : move.loss===0 ? 'La mossa mantiene la valutazione stimata dal motore.' : `Per il ${move.side==='w'?'Bianco':'Nero'}, la valutazione stimata peggiora di circa ${(move.loss/100).toFixed(1)} pedoni${move.loss>=10000 ? ' (cambio di esito nel matto forzato)' : ''}. Confronta la variante proposta.`;
    if(move && move.loss>0 && ((analyses.get(index-1) || {}).mate != null || (analyses.get(index) || {}).mate != null)) $('moveExplanation').textContent='La mossa peggiora la valutazione di una sequenza di matto secondo il motore. Confronta la variante proposta.';
    $('bestLine').textContent=move && move.pv.length ? 'Prima della mossa: '+move.pv.join(' ') : 'Alternativa non ancora disponibile.';
    const before=data.is_position ? analysis : index ? analyses.get(index-1) : null;
    $('analysisDepth').textContent=before ? `${before.engine} · profondità ${before.depth} · budget ${(before.movetime/1000).toFixed(1)} s per posizione. Le etichette dipendono dalla qualità dell'analisi.` : '';
    $('retryPosition').disabled=$('savePosition').disabled=!move || !move.best;
    if(data.is_position) {
      const available=analysis && analysis.pv.length>0;
      $('moveVerdict').textContent=analysis ? 'Posizione valutata da Stockfish' : 'Posizione da analizzare';
      $('moveExplanation').textContent=available ? 'Apri la variante per vedere il piano proposto, oppure salva la posizione come esercizio personale.' : analysis ? 'La posizione è conclusa: non ci sono mosse da allenare.' : 'Stockfish calcola la valutazione e una variante dalla posizione che hai importato.';
      $('bestLine').textContent=available ? ChessEngine.line(Object.assign({},analysis,{fen:data.frames[0].fen,pv:analysis.pv.join(' ')})) : 'Variante non disponibile.';
      $('bestLineDetails').open=Boolean(available);
      $('retryPosition').disabled=$('savePosition').disabled=!available;
    }
    $('savePosition').textContent=data.exercises.includes(exercisePly()) ? 'Già nel ripasso · aggiorna' : 'Salva per il ripasso';
    updateMoves(); chart(); chartStatus();
  }
  const runner=new ChessReviewRunner({
    frames:data.frames, analyses,
    engineFactory:options=>new ChessEngine(Object.assign({workerUrl:urls.worker},options)),
    save:payload=>post(urls.analysis,payload),
    onSaved(result) {
      for(const move of result.reviews) data.moves[move.ply-1]=move;
      $('reviewProgress').value=100*updatedCount()/data.frames.length;
      $('reviewStatus').textContent=`${updatedCount()}/${data.frames.length} posizioni aggiornate. Calcolo in corso…`;
      // Preserve an open explanation while results arrive for unrelated positions.
      const wasOpen=$('bestLineDetails').open; show(index); if(!data.is_position) $('bestLineDetails').open=wasOpen;
    },
  });
  async function run(here) {
    if(runner.running) return;
    const deep=$('reviewMode').value==='deep';
    analysisError='';
    $('startReview').disabled=$('reviewHere').disabled=$('reviewMode').disabled=true; $('pauseReview').disabled=false;
    $('reviewStatus').textContent='Avvio di Stockfish…';
    const indices=here ? data.is_position ? [0] : Array.from(new Set([Math.max(0,index-1),Math.min(data.frames.length-1,index===0?1:index)])) : data.frames.map((_,i)=>i);
    try {
      const pending=runner.run({depth:deep?22:14,movetime:deep?5000:500,indices,engineName:data.engine_name});
      chartStatus();
      const result=await pending;
      $('reviewStatus').textContent=result.paused ? `Revisione in pausa · ${updatedCount()}/${data.frames.length} posizioni aggiornate.` : here ? 'Momento analizzato e salvato.' : `Revisione completata · ${updatedCount()}/${data.frames.length} posizioni aggiornate.`;
    } catch(error) { analysisError=error.message; $('reviewStatus').textContent='Revisione interrotta: '+error.message; }
    finally { $('startReview').disabled=$('reviewHere').disabled=$('reviewMode').disabled=false; $('pauseReview').disabled=true; chartStatus(); }
  }
  async function saveExercise(open) {
    const ply=exercisePly(); if(ply===null) return;
    $('retryPosition').disabled=$('savePosition').disabled=true;
    $('exerciseStatus').textContent='Salvataggio della posizione…';
    try {
      const result=await post(urls.exercise,{ply});
      if(!data.exercises.includes(ply)) data.exercises.push(ply);
      if(open) { window.location.href=result.url; return; }
      $('exerciseStatus').replaceChildren(document.createTextNode('Posizione salvata. '));
      const link=document.createElement('a'); link.href=result.url; link.textContent='Allena ora →'; $('exerciseStatus').appendChild(link);
      $('savePosition').textContent='Già nel ripasso · aggiorna';
    } catch(error) { $('exerciseStatus').textContent='Non salvato: '+error.message; }
    finally { $('retryPosition').disabled=$('savePosition').disabled=false; }
  }
  const match=data.repertoire, container=$('repertoireComparison');
  const message=document.createElement('p'); message.textContent=match.message; container.appendChild(message);
  if(match.matched) {
    const link=document.createElement('a'); link.href=match.line_url || match.url; link.className='games-btn'; link.textContent=match.opening+' →'; container.appendChild(link);
    if(match.expected && match.expected.length) { const p=document.createElement('p'); p.className='games-muted'; p.textContent='Nel repertorio: '+match.expected.join(' oppure ')+'.'; container.appendChild(p); }
    if(match.deviation_ply) { const button=document.createElement('button'); button.className='games-btn'; button.type='button'; button.textContent='Vai alla deviazione'; button.addEventListener('click',()=>show(match.deviation_ply)); container.appendChild(button); }
  }
  $('startReview').addEventListener('click',()=>run(false)); $('reviewHere').addEventListener('click',()=>run(true));
  $('startChartReview').addEventListener('click',()=>run(false));
  $('pauseReview').addEventListener('click',()=>{runner.pause(); $('reviewStatus').textContent='Pausa richiesta: salvo la posizione corrente…'; $('pauseReview').disabled=true;});
  $('gameFirst').addEventListener('click',()=>show(0)); $('gamePrev').addEventListener('click',()=>show(index-1)); $('gameNext').addEventListener('click',()=>show(index+1)); $('gameLast').addEventListener('click',()=>show(data.frames.length-1)); $('gameFlip').addEventListener('click',()=>{board.flip();renderBoard();});
  $('showBestMove').addEventListener('change',renderBoard);
  $('evalChart').addEventListener('click',event=>{const rect=event.currentTarget.getBoundingClientRect(); show(Math.round((event.clientX-rect.left)/rect.width*(data.frames.length-1)));});
  $('savePosition').addEventListener('click',()=>saveExercise(false)); $('retryPosition').addEventListener('click',()=>saveExercise(true));
  $('saveGameSettings').addEventListener('click',async()=>{
    $('saveGameSettings').disabled=true;
    try { await post(urls.settings,{side:$('playerSide').value,notes:$('gameNotes').value}); data.side=$('playerSide').value; if(data.side) board.orientation(data.side==='b'?'black':'white'); renderBoard(); updateMoves(); $('settingsStatus').textContent='Colore e note salvati.'; }
    catch(error) { $('settingsStatus').textContent='Non salvato: '+error.message; }
    finally { $('saveGameSettings').disabled=false; }
  });
  document.addEventListener('keydown',event=>{if(/INPUT|TEXTAREA|SELECT/.test(event.target.tagName)) return; if(event.key==='ArrowLeft') {event.preventDefault();show(index-1);} if(event.key==='ArrowRight') {event.preventDefault();show(index+1);}});
  $('reviewProgress').value=100*updatedCount()/data.frames.length;
  $('reviewStatus').textContent=`${analyses.size}/${data.frames.length} posizioni già salvate. Scegli la qualità e avvia o riprendi la revisione.`;
  show(0);
  // Start a first review automatically; a partially completed review stays paused.
  if(analyses.size===0) run(false);
})();
